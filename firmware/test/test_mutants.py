"""Can the tests fail? Each line below breaks the firmware in one place, builds it, and runs the test that is there to notice.
A test that passes on the broken firmware is no test. (The method and the runner are BenchRF's.)"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.dont_write_bytecode = True
import build                                                            # noqa: E402

MUTANTS = [     # what is broken, the file, what stands there, what stands there instead, who must notice
    ("no limit is set", "monitor.c", "put(m, R_MASK, MASK)", "true", "test_limit_trips"),
    ("the limit is ten times what was asked", "monitor.c", "amps * ohms(m) / SHUNT_LSB", "10 * amps * ohms(m) / SHUNT_LSB", "test_limit_trips"),
    ("an alarm is cleared while the line is high", "monitor.c", "    r->good = get(m, R_SHUNT, &s)", "    get(m, R_MASK, &s);\n    r->good = get(m, R_SHUNT, &s)", "test_limit_trips"),
    ("the monitors are set up anew at every start", "monitor.c", "return c == CONFIG || put(m, R_CONFIG, CONFIG);", "return put(m, R_CONFIG, CONFIG);", "test_restart_after_a_trip"),
    ("a port that has gone off is not noticed", "outlet.c", "    if (u->low >= 2)", "    if (0)", "test_limit_trips"),
    ("on without a monitor", "outlet.c", "if (!monitor_start(o) || !guard(o, outlets[o].limit))", "if (monitor_start(o), guard(o, outlets[o].limit), 0)", "test_no_monitor_no_power"),
    ("a monitor that dies is not noticed", "outlet.c", 'gone(m, WHY_LOST, "its monitor stopped answering");', ";", "test_monitor_dies",
     "if (outlets[m].on && !monitor_holds(m, a)", "if (0 && !monitor_holds(m, a)"),
    ("two ports exchanged in the tables", "board_tables.c", "L_EN_USB2, L_EN_USB3", "L_EN_USB3, L_EN_USB2", "test_every_outlet_is_its_own"),
    ("two monitors exchanged in the tables", "board_tables.c", "{0, 0x41, 2000},    /* USB2 */\n    {0, 0x42, 2000},", "{0, 0x42, 2000},    /* USB2 */\n    {0, 0x41, 2000},", "test_every_outlet_is_its_own"),
    ("data connected before the power", "outlet.c", "    if (!fits(o, outlets[o].limit) || !begin(o))", "    if (is_usb(o) && ports[o].data)\n        line_drive(data_line[o], false);\n    board_pause();\n    if (!fits(o, outlets[o].limit) || !begin(o))",
     "test_port_on_and_off", "static void dependents_off(unsigned o);\n", "static void dependents_off(unsigned o);\nstatic void board_pause(void) { hal_delay_us(5000); }\n"),
    ("power off before the data", "outlet.c", "bool data = !is_usb(o) || line_drive(data_line[o], true);", "bool data = true;", "test_port_on_and_off"),
    ("a CC pull-up driven low", "outlet.c", "pull ? line_drive(line, true) : line_float(line)", "line_drive(line, pull)", "test_attached"),
    ("the interlock is not asked", "outlet.c", "if (s->volts > 5.5f && !ports[o].unlocked)", "if (0)", "test_supply_to_a_port"),
    ("the interlock stays open", "outlet.c", "&& line_drive(unlock_line[o - 4], false);\n            ports[o].unlocked = false;", ";", "test_supply_to_a_port"),
    ("a supply may rise under a locked port", "outlet.c", "volts > 5.5f && !ports[p].unlocked)", "0)", "test_supply_to_a_port"),
    ("no ceiling", "outlet.c", "if (volts > sup[s].ceiling + 1e-3f)", "if (0)", "test_ceiling"),
    ("the feedback ratios exchanged", "supply.c", "{0.2256f, 0.1128f,", "{0.1128f, 0.2256f,", "test_supply_voltage"),
    ("the voltage's bytes exchanged", "supply.c", "(uint8_t)c, (uint8_t)(c >> 8)}, 3)", "(uint8_t)(c >> 8), (uint8_t)c}, 3)", "test_supply_voltage"),
    ("the over-current flag unmasked at the start", "supply.c", "#define CDC_QUIET 0xa0", "#define CDC_QUIET 0xe0", "test_supply_voltage"),
    ("a supply's monitor comes down before its converter", "outlet.c", "const bool sup_lower = o >= SUP1 && amps < outlets[o].limit;", "const bool sup_lower = false;", "test_supply_told_to_hold_less"),
    ("no ramp", "outlet.c", "float move = u->ramp * dt;", "float move = 100;", "test_ramp"),
    ("no budget", "outlet.c", "    if (w > budget_most)", "    if (0)", "test_budget"),
    ("the 5 V rail's total is not kept", "outlet.c", "    if (rail > RAIL_AMPS + 1e-3f)", "    if (0)", "test_budget"),
    ("a supply over 60 W", "outlet.c", "    if (volts * amps > SUPPLY_WATTS * 1.001f)", "    if (0)", "test_budget"),
    ("the button is not noticed", "outlet.c", "        if (!was_low)\n            line_was_low();\n", "", "test_button"),
    ("the input's own limit is not set", "outlet.c", "m == MON_IN ? INPUT_TRIP : RAIL_TRIP", "m == MON_IN ? 90.0f : RAIL_TRIP", "test_input_over"),
    ("a USB-C port may take a supply's 5 A", "outlet.c", "is_c(o) ? 3.3f", "is_c(o) ? 5.0f", "test_supply_to_a_port_and_its_interlock"),
    ("nothing is too hot", "outlet.c", "if (any && c > hot_limit[t])", "if (0)", "test_hot"),
    ("the supplies' thermistor has the converter's limit", "outlet.c", "[T_SUPPLIES] = 65.0f", "[T_SUPPLIES] = 95.0f", "test_hot"),
    ("the outputs drop with the PC, asked or not", "board.c", "&& kept.drop_with_host &&", "&&", "test_host_goes_away"),
    ("they never do", "board.c", "!dropped && kept.drop_with_host", "0 && kept.drop_with_host", "test_host_goes_away"),
    ("a restart forgets what is on", "outlet.c", "    if (running)\n        adopt();\n", "", "test_restart_changes_nothing"),
    ("a restart switches all off", "outlet.c", "    if (running)\n        adopt();\n", "    if (running)\n        everything_off(WHY_NONE);\n", "test_restart_changes_nothing"),
    ("an expander that forgets is not noticed", "outlet.c", "} else if (!held_off() && (is == LINES_CHANGED", "} else if (0 && (is == LINES_CHANGED", "test_expander_forgets"),
    ("an off that the expander does not take is left at that", "outlet.c", "        everything_off(WHY_LOST);\n        return false;\n    }\n    *ok = data;", "        return false;\n    }\n    *ok = data;", "test_off_means_off"),
    ("a monitor without its limit is not noticed", "outlet.c", "if (outlets[m].on && !monitor_holds(m, a)", "if (0 && !monitor_holds(m, a)", "test_a_monitor_forgets_its_limit"),
    ("the input's lost limit is not set again", "outlet.c", "if (shared_holds(m) || shared_holds(m)) {", "if (1) {", "test_a_monitor_forgets_its_limit"),
    ("a port goes on without the rail's limit", "outlet.c", "!shared_holds(MON_5V) && !shared_set(MON_5V)", "0", "test_the_shared_monitors_must_answer"),
    ("an output goes on without the input's limit", "outlet.c", "!shared_holds(MON_IN) && !shared_set(MON_IN)", "0", "test_the_shared_monitors_must_answer"),
    ("a port whose data line fails stays powered", "outlet.c", "if (outlets[o].on && !line_drive(data_line[o], false)) {", "if (outlets[o].on && !line_drive(data_line[o], false)) { return bad_line(o);", "test_a_failed_on_leaves_nothing_on"),
    ("a silent expander is reported for ever", "outlet.c", "silent |= (unsigned)(is == LINES_SILENT) << x;", ";", "test_off_means_off"),
    ("the ADC's sign is lost", "inputs.c", "(uint32_t)p[2] << 8) >> 8;", "(uint32_t)p[2] << 8 >> 8);", "test_inputs", "(int32_t)((uint32_t)p[0]", "(int32_t)(((uint32_t)p[0]", "(uint32_t)p[2] << 8 >> 8);", "(uint32_t)p[2] << 8) >> 8);"),
    ("an input over its range is given out", "inputs.c", "inputs_over |= 1u", "inputs_over |= 0u", "test_inputs"),
    ("the calibration is not kept", "settings.c", "if (!hal_keep(&kept, sizeof kept))", "if (0)", "test_calibration"),
    ("a calibration that was not written is said to be", "settings.c", "return !memcmp(&back, &kept, sizeof kept);", "return true;", "test_calibration_that_is_not_kept"),
    ("two contacts exchanged", "board_tables.c", "{L_CONT1, L_CONT2,", "{L_CONT2, L_CONT1,", "test_contacts"),
    ("a probe goes to its bootloader at every restart", "board.c", "    if (to_bootloader)\n        hal_pull_low(PIN_PRB_BOOT_N, true);", "    hal_pull_low(PIN_PRB_BOOT_N, true);", "test_probes"),
]


@pytest.mark.parametrize("mutant", MUTANTS, ids=[m[0].replace(" ", "_") for m in MUTANTS])
def test_it_is_noticed(ahead, mutant):
    code, said = ahead[mutant[0]].result()
    assert code == 1, said                          # 1: tests ran and one failed; 5 would be: no such test


@pytest.fixture(scope="module")
def ahead(request, tmp_path_factory):
    """Each has its own copy of the source and its own simulator, so six at a time; only those that were asked for."""
    chosen = [i.callspec.params["mutant"] for i in request.session.items if "mutant" in getattr(getattr(i, "callspec", None), "params", {})]
    with ThreadPoolExecutor(6) as pool:
        yield {m[0]: pool.submit(run, tmp_path_factory.mktemp("mutant"), m) for m in chosen}


def run(tmp_path, mutant):
    _, file, old, new, who, *more = mutant
    src = str(tmp_path / "src")
    shutil.copytree(os.path.join(os.path.dirname(HERE), "src"), src)
    path = os.path.join(src, file)
    text = open(path).read()
    for a, b in [(old, new)] + list(zip(more[::2], more[1::2])):
        assert a in text, "the firmware has changed: this line has to follow"
        text = text.replace(a, b)
    open(path, "w").write(text)
    sim = build.host(str(tmp_path / "out"), src, quick=True)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-k", who, HERE, "--ignore", os.path.abspath(__file__)],
                       env=dict(os.environ, BENCHPOWER_SIM=sim), stdout=subprocess.PIPE, text=True, timeout=300)
    return r.returncode, r.stdout[-3000:]
