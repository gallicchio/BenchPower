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
    ("the monitors are set up anew at every start", "monitor.c", "return c == config_of(m) || put(m, R_CONFIG, config_of(m));", "return put(m, R_CONFIG, config_of(m));", "test_restart_after_a_trip"),
    ("a board that starts trips its port", "monitor.c", "m < SUP1 ? PATIENT : QUICK", "QUICK", "test_a_board_may_charge"),
    ("a monitor averages, which delays no alarm", "monitor.c", "#define PATIENT 0x402f", "#define PATIENT 0x4217", "test_a_board_may_charge"),
    ("a port is more patient than it must be", "monitor.c", "#define PATIENT 0x402f", "#define PATIENT 0x4037", "test_an_overload_lasts"),
    ("a short lasts as long as a slower monitor lets it", "monitor.c", "#define PATIENT 0x402f", "#define PATIENT 0x403f", "test_a_dead_short"),
    ("a silent converter is called a fuse", "outlet.c", "alarm ? WHY_LIMIT : o >= SUP1 ? WHY_LOST : WHY_FUSE", "alarm ? WHY_LIMIT : WHY_FUSE", "test_a_silent_converter_is_lost"),
    ("the 5 V rail's monitor is as patient as a port's", "monitor.c", "m < SUP1 ? PATIENT : QUICK", "PATIENT", "test_what_the_whole_unit_shares"),
    ("what the button switched off is blamed", "outlet.c", "    if (held_off())                                     /* the stop came down between", "    if (0)                                     /* the stop came down between", "test_button_at_any_moment"),
    ("the wire's rise is counted from the last look that found it low", "outlet.c", "if (high && (edge || !wire_up))", "if (!high || edge)", "test_button_at_any_moment"),
    ("a port that has gone off is not noticed", "outlet.c", "    if (u->low >= 2)", "    if (0)", "test_limit_trips"),
    ("on without a monitor", "outlet.c", "if (!monitor_start(o) || !guard(o, outlets[o].limit))", "if (monitor_start(o), guard(o, outlets[o].limit), 0)", "test_no_monitor_no_power",
     "if (!monitor_armed(o))", "if (monitor_armed(o), 0)"),
    ("a monitor that dies is not noticed", "outlet.c", 'gone(m, WHY_LOST, "its monitor stopped answering");', ";", "test_monitor_dies",
     "if (outlets[m].on && !monitor_holds(m, a)", "if (0 && !monitor_holds(m, a)"),
    ("an offer that did not arrive leaves the port on", "outlet.c", '            return gone((unsigned)p, WHY_LOST, "its new offer on CC did not reach it");', "            return bad_line((unsigned)p);", "test_an_offer_that_does_not_arrive"),
    ("an offer is taken for made before it is", "outlet.c", "    if (outlets[p].on) {\n        if (!cc_drive(p, amps, side)) ", "    ports[p].cc = amps;\n    ports[p].seen = false;\n    if (outlets[p].on) {\n        if (!cc_drive(p, amps, side)) ", "test_an_offer_that_does_not_arrive",
     '            return gone((unsigned)p, WHY_LOST, "its new offer on CC did not reach it");', "            return bad_line((unsigned)p);"),
    ("a chip that the all-off wire missed is kept quiet", "outlet.c", "if (missed >> x & 1) ", "if (0) ", "test_an_expander_that_the_wire"),
    ("a contact that did not open is only reported", "board.c", "    if (!on && !held_off())", "    if (0)", "test_what_must_open"),
    ("two ports exchanged in the tables", "board_tables.c", "L_EN_USB2, L_EN_USB3", "L_EN_USB3, L_EN_USB2", "test_every_outlet_is_its_own"),
    ("two monitors exchanged in the tables", "board_tables.c", "{0, 0x41, 2000},    /* USB2 */\n    {0, 0x42, 2000},", "{0, 0x42, 2000},    /* USB2 */\n    {0, 0x41, 2000},", "test_every_outlet_is_its_own"),
    ("data connected before the power", "outlet.c", "    if (!fits(o, outlets[o].limit) || !begin(o))", "    if (is_usb(o) && ports[o].data)\n        line_drive(data_line[o], false);\n    board_pause();\n    if (!fits(o, outlets[o].limit) || !begin(o))",
     "test_port_on_and_off", "static void dependents_off(unsigned o);\n", "static void dependents_off(unsigned o);\nstatic void board_pause(void) { hal_delay_us(5000); }\n"),
    ("power off before the data", "outlet.c", "bool data = !is_usb(o) || line_drive(data_line[o], true);", "bool data = true;", "test_port_on_and_off"),
    ("a CC pull-up driven low", "outlet.c", "pull ? line_drive(line, true) : line_float(line)", "line_drive(line, pull)", "test_attached"),
    ("a converter's torn answer is believed while the stop comes down", "outlet.c", "            if (held_off())                             /* the stop came down while it answered", "            if (0)                                      /* the stop came down while it answered", "test_a_press_while_a_converter_answers"),
    ("a hub wakes with a board on its data lines", "board.c", "if (!ports_data_held(first, true))", "if (0)", "test_a_hub_wakes_with_its_ports_apart"),
    ("a hub's ports stay apart after its reset", "board.c", "return ports_data_held(first, false) && ok;", "return ok;", "test_a_hub_wakes_with_its_ports_apart"),
    ("the interlock is not asked", "outlet.c", "if (fmaxf(s->volts, s->at) > LOCKED_VOLTS + 1e-3f && !ports[o].unlocked)", "if (0)", "test_supply_to_a_port",
     "if (!ports[o].unlocked && !falls_to(", "if (0 && !falls_to("),
    ("the interlock stays open", "outlet.c", "&& line_drive(unlock_line[o - 4], false);\n            ports[o].unlocked = false;", ";", "test_supply_to_a_port"),
    ("a supply may rise under a locked port", "outlet.c", "volts > LOCKED_VOLTS + 1e-3f && !ports[p].unlocked)", "0)", "test_supply_to_a_port"),
    ("no ceiling", "outlet.c", "if (volts > sup[s].ceiling + 1e-3f)", "if (0)", "test_ceiling"),
    ("the feedback ratios exchanged", "supply.c", "{0.2256f, 0.1128f,", "{0.1128f, 0.2256f,", "test_supply_voltage"),
    ("the voltage's bytes exchanged", "supply.c", "(uint8_t)c, (uint8_t)(c >> 8)}, 3)", "(uint8_t)(c >> 8), (uint8_t)c}, 3)", "test_supply_voltage"),
    ("the over-current flag unmasked at the start", "supply.c", "#define CDC_QUIET 0xa0", "#define CDC_QUIET 0xe0", "test_supply_voltage"),
    ("a supply's monitor comes down before its converter", "outlet.c", "const bool sup_lower = o >= SUP1 && amps < outlets[o].limit;", "const bool sup_lower = false;", "test_supply_told_to_hold_less"),
    ("no ramp", "outlet.c", "float move = u->ramp > 0 ? u->ramp * dt : 100;", "float move = 100;", "test_ramp"),
    ("no budget", "outlet.c", "    if (w > budget_most)", "    if (0)", "test_budget"),
    ("the 5 V rail's total is not kept", "outlet.c", "    if (rail > RAIL_AMPS + 1e-3f)", "    if (0)", "test_budget"),
    ("a supply over 60 W", "outlet.c", "    if (high * amps > SUPPLY_WATTS * 1.001f)", "    if (0)", "test_budget"),
    ("the button is not noticed", "outlet.c", "        if (!was_low || fell)\n            line_was_low();\n", "", "test_button"),
    ("the input's own limit is not set", "outlet.c", "m == MON_IN ? INPUT_TRIP : RAIL_TRIP", "m == MON_IN ? 90.0f : RAIL_TRIP", "test_input_over"),
    ("a USB-C port may take a supply's 5 A", "outlet.c", "is_c(o) ? MOST_USBC", "is_c(o) ? 5.0f", "test_supply_to_a_port_and_its_interlock"),
    ("nothing is too hot", "outlet.c", "        if (any) {\n            char x[24];", "        if (0) {\n            char x[24];", "test_hot"),
    ("the supplies' thermistor has the converter's limit", "outlet.c", "[T_SUPPLIES] = 85.0f", "[T_SUPPLIES] = 90.0f", "test_hot"),
    ("the outputs drop with the PC, asked or not", "board.c", "&& kept.drop_with_host &&", "&&", "test_host_goes_away"),
    ("they never do", "board.c", "!dropped && kept.drop_with_host", "0 && kept.drop_with_host", "test_host_goes_away"),
    ("a restart forgets what is on", "outlet.c", "    if (running)\n        adopt();\n", "", "test_restart_changes_nothing"),
    ("a restart switches all off", "outlet.c", "    if (running)\n        adopt();\n", "    if (running)\n        everything_off(WHY_NONE);\n", "test_restart_changes_nothing"),
    ("an expander that forgets is not noticed", "outlet.c", "} else if (!held_off() && (is == LINES_CHANGED", "} else if (0 && (is == LINES_CHANGED", "test_expander_forgets"),
    ("an off that the expander does not take is left at that", "outlet.c", "        everything_off(WHY_LOST);\n        return false;\n    }\n    *ok = data;", "        return false;\n    }\n    *ok = data;", "test_off_means_off",
     "} else if (!held_off() && (is == LINES_CHANGED", "} else if (0 && (is == LINES_CHANGED"),
    ("a monitor without its limit is not noticed", "outlet.c", "if (outlets[m].on && !monitor_holds(m, a)", "if (0 && !monitor_holds(m, a)", "test_a_monitor_forgets_its_limit"),
    ("the input's lost limit is not set again", "outlet.c", "if (shared_holds(m) || shared_holds(m)) {", "if (1) {", "test_a_monitor_forgets_its_limit"),
    ("a port goes on without the rail's limit", "outlet.c", "!shared_holds(MON_5V) && !shared_set(MON_5V)", "0", "test_the_shared_monitors_must_answer"),
    ("an output goes on without the input's limit", "outlet.c", "!shared_holds(MON_IN) && !shared_set(MON_IN)", "0", "test_the_shared_monitors_must_answer"),
    ("a port whose data line fails stays powered", "outlet.c", "if (outlets[o].on && !line_drive(data_line[o], false)) {", "if (outlets[o].on && !line_drive(data_line[o], false)) { return bad_line(o);", "test_a_failed_on_leaves_nothing_on"),
    ("a silent expander is reported for ever", "outlet.c", "silent |= (unsigned)(is == LINES_SILENT) << x;", ";", "test_off_means_off"),
    ("the ADC's sign is lost", "inputs.c", "(uint32_t)p[2] << 8) >> 8;", "(uint32_t)p[2] << 8 >> 8);", "test_inputs", "(int32_t)((uint32_t)p[0]", "(int32_t)(((uint32_t)p[0]", "(uint32_t)p[2] << 8 >> 8);", "(uint32_t)p[2] << 8) >> 8);"),
    ("an input over its range is given out", "inputs.c", "inputs_over |= 1u", "inputs_over |= 0u", "test_inputs"),
    ("a supply on its way down is budgeted as if it were there", "outlet.c", "outlets[SUP1 + s].on ? fmaxf(volts, present(s)) : volts;", "volts;", "test_a_supply_on_its_way_down"),
    ("a ramp set to 0 stands still", "outlet.c", "u->ramp * dt : 100;", "u->ramp * dt : 0;", "test_a_supply_on_its_way_down"),
    ("an old unlock survives a restart", "outlet.c", "ok &= line_drive(unlock_line[o - 4], false);", ";", "test_an_unlocked_port_that_was_off"),
    ("the lock looks at where a supply is going, not at where it is", "outlet.c", "if (fmaxf(s->volts, s->at) > LOCKED_VOLTS + 1e-3f && !ports[o].unlocked)", "if (s->volts > LOCKED_VOLTS && !ports[o].unlocked)", "test_an_unlocked_port_that_was_off",
     "if (!ports[o].unlocked && !falls_to(", "if (0 && !falls_to("),
    ("a port does not wait for its supply to come down", "outlet.c", "if (!ports[o].unlocked && !falls_to(", "if (0 && !falls_to(", "test_a_port_waits"),
    ("a silent converter is taken for one that is off", "outlet.c", 'doubt[o] = "its converter did not answer after a restart, or not twice the same";', "outlets[o].on = false;", "test_a_converter_that_is_silent"),
    ("the ceiling after a restart is the range's end", "outlet.c", "sup[s].ceiling = sup[s].at = sup[s].volts;", "sup[s].at = sup[s].volts, sup[s].ceiling = sup[s].range;", "test_the_ceiling_after_a_restart"),
    ("a lost limit becomes the default", "outlet.c", 'doubt[o] = "its limit was lost before a restart";', ";", "test_a_limit_lost_before_a_restart"),
    ("what waits switches on after a stop", "outlet.c", "    if (stop_why != WHY_NONE)\n        return err(", "    if (0)\n        return err(", "test_what_waits"),
    ("a line sent before a stop switches on after it", "outlet.c", "    if (stop_why != WHY_NONE)\n        return err(", "    if (0)\n        return err(", "test_a_stop_holds"),
    ("*RST ends a stop", "outlet.c", "    everything_off(WHY_NONE);\n    defaults();", "    everything_off(WHY_NONE);\n    defaults();\n    stop_why = WHY_NONE;", "test_a_stop_holds"),
    ("any number ends a stop", "outlet.c", "if (which != stops)", "if (0)", "test_a_stop_holds"),
    ("a button that bounces is many stops", "outlet.c", "stop_why != WHY_NONE && hal_us() - last < 100000;", "false;", "test_button"),
    ("a press too short to see is no stop", "outlet.c", "    wire_was_low |= edge || !high;", "    wire_was_low |= !high;", "test_a_press_while_the_flash", "    wire_fell |= edge;", "    (void)edge;"),
    ("off drives a line low", "lines.c", "if (!level && rests(line))", "if (0)", "test_an_expander_reset_between"),
    ("a contact closes after a stop", "board.c", 'if (closed && !may_switch("a contact"))', "if (0)", "test_a_stop_holds"),
    ("a write that was not answered counts as not done", "supply.c", "    put(s, (const uint8_t[]){R_REF, (uint8_t)c, (uint8_t)(c >> 8)}, 3);             /* the high byte, written last, loads both */\n    return holds(", "    if (!put(s, (const uint8_t[]){R_REF, (uint8_t)c, (uint8_t)(c >> 8)}, 3))\n        return false;\n    return holds(", "test_a_converter_is_known"),
    ("a voltage that cannot be read back is left at that", "outlet.c", 'return gone(o, WHY_LOST, "its new voltage cannot be read back");', 'return err(E_HARDWARE, "not taken");', "test_a_converter_is_known"),
    ("one reading is enough after a restart", "supply.c", "|| !get(s, R_REF, r, 7) || !same(s, r, R_REF, R_MODE))", ")", "test_a_wrong_bit"),
    ("what a converter says is not held against the voltage", "outlet.c", "readings[o].v > 1.03f * sup[s].volts + 0.2f", "0", "test_a_wrong_bit"),
    ("a supply goes on where nobody can say what stands", "outlet.c", "if (set && !falls_to(o, start + 0.5f, EMPTY_US)) {", "if (set && monitor_read(o) && !falls_to(o, start + 0.5f, EMPTY_US)) {", "test_a_supply_whose_monitor"),
    ("off is said to be safe while something stands there", "outlet.c", "    return !still_live(o);", "    return true;", "test_a_supply_whose_monitor"),
    ("a live jack that is off is dark", "panel.c", "readings[o].v > 1 ? AMBER : 0;", "0 ? AMBER : 0;", "test_a_supply_whose_monitor"),
    ("a locked port goes on over a charged jack", "outlet.c", "if (is_c(o) && !ports[o].unlocked && !falls_to(o, LOCKED_READS, JACK_US))", "if (0)", "test_a_jack_is_safe"),
    ("an unlocked port stays on when its board is pulled out", "outlet.c", "if (ports[o].missing >= 5)", "if (0)", "test_a_board_pulled_out"),
    ("a port's supply may fall under what its fuse needs", "outlet.c", "volts < PORT_LEAST)", "0)", "test_a_port_on_a_supply"),
    ("the offer after a restart is the default", "outlet.c", "if (is_c(o) && !cc_adopt((int)o))", "if (0)", "test_what_a_port_offers"),
    ("heat leaves the contacts closed", "outlet.c", "any = !blind[t] && lines_any_on();", "any = false;", "test_heat_opens"),
    ("what was hot may be switched on beside", "outlet.c", "hot_limit[t] - (hot[t] ? COOLER : 0))", "900)", "test_hot_stays_off"),
    ("a lock that does not work passes its test", "outlet.c", "else if (*volts <= 0)", "else if (0)", "test_the_lock_tests_itself", "else if (*volts < LOCK_FROM + 0.1f)", "else if (0)"),
    ("the lock's test does not look who is there", "outlet.c", "if (!ok || port_attached(p)) {", "if (!ok) {", "test_the_lock_tests_itself"),
    ("the converters' old readings are taken for new ones", "inputs.c", "            frame(c, 0, 0, 0, 0);\n", "            ;\n", "test_a_voltage_that_changed_is_read_at_once"),
    ("the all-off wire counts as up as soon as it reads so", "outlet.c", "#define WIRE_RISES_US 3000", "#define WIRE_RISES_US 0", "test_button_at_any_moment"),
    ("an ADC that stands still is not noticed", "inputs.c", "else if ((status & STATUS_NEW) != new_in_first)", "else if (0)", "test_an_adc_that_dies"),
    ("an expander that was reset gets its old lines back", "lines.c", "if (get16(x, R_CONFIG, &i) && get16(x, R_OUT, &o) && i == in[x] && o == out[x])", "if (i = o = 0, true)", "test_an_expander_that_was_reset"),
    ("one wrong bit from a converter switches it off", "supply.c", "for (int k = 0; k < 3; k++)\n        if (get(s, (uint8_t)from", "for (int k = 0; k < 1; k++)\n        if (get(s, (uint8_t)from", "test_a_glitch"),
    ("one wrong bit on a bus switches everything off", "lines.c", "for (int k = 0; k < 2; k++) ", "for (int k = 0; k < 1; k++) ", "test_a_glitch"),
    ("the wire is trusted to have reached every expander", "lines.c", "if (ok && i != 0xffff)", "if (0)", "test_an_expander_that_the_wire"),
    ("a broken thermistor is cold", "outlet.c", "blind[t] = isnan(c) ? blind[t] + 1 : 0;", "blind[t] = 0;", "test_a_broken_thermistor"),
    ("on, though a thermistor is broken", "outlet.c", "(hot[t] || !(c < hot_limit[t]))", "0", "test_a_broken_thermistor"),
    ("cool as soon as it is under the limit", "outlet.c", "#define COOLER 10.0f", "#define COOLER 0.0f", "test_hot_stays_off"),
    ("a PC that was gone before a restart is not missed", "board.c", "ever = outlets_start();", "outlets_start(), ever = false;", "test_the_pc_gone_before"),
    ("a supply's current is rounded up", "outlet.c", "floorf(amps * 20 + 1e-4f) / 20", "ceilf(amps * 20) / 20", "test_a_supplys_current_goes"),
    ("off leaves a supply full", "outlet.c", "supply_output((int)(o - SUP1), false))\n        falls_to", "0)\n        falls_to", "test_off_empties"),
    ("the button leaves a supply full", "outlet.c", "        if (was_low)\n            empty_supplies();\n", "", "test_off_empties"),
    ("a supply goes onto a live wire", "outlet.c", "if (set && !falls_to(o, start + 0.5f", "if (0 && !falls_to(o, start + 0.5f", "test_not_onto_a_live_wire"),
    ("a cable's marker is taken for a board", "outlet.c", "v > least && v < most", "v < most", "test_a_markers_resistor"),
    ("what hangs on a silent shared monitor stays on", "outlet.c", 'gone(o, WHY_LOST, "a shared limit is gone");', ";", "test_the_shared_monitors_must_answer"),
    ("an ADC's frame is not checked", "inputs.c", "if (!frame(c, 0, 0, v, &status) || (status & STATUS_MASK) != STATUS_GOOD)", "if (frame(c, 0, 0, v, &status), 0)", "test_an_adc_that_dies"),
    ("an ADC that started again is not noticed", "inputs.c", "#define STATUS_MASK 0x0700", "#define STATUS_MASK 0x0300", "test_an_adc_that_dies"),
    ("two commands with one short form", "commands.c", '":OUTPUTS?"', '":OUTPuts?"', "test_every_short_form"),
    ("the calibration is not kept", "settings.c", "if (!hal_keep(&kept, sizeof kept))", "if (0)", "test_calibration"),
    ("a calibration that was not written is said to be", "settings.c", "return !memcmp(&back, &kept, sizeof kept);", "return true;", "test_calibration_that_is_not_kept"),
    ("two contacts exchanged", "board_tables.c", "{L_CONT1, L_CONT2,", "{L_CONT2, L_CONT1,", "test_contacts"),
    ("a probe goes to its bootloader at every restart", "board.c", "    if (to_bootloader)\n        hal_pull_low(PIN_PRB_BOOT_N, true);", "    hal_pull_low(PIN_PRB_BOOT_N, true);", "test_probes"),
    ("the watch never runs out", "board.c", "if (kept.watch_s && !busy && !silent", "if (0 && !busy && !silent", "test_a_pc_that_hangs"),
    ("the watch counts while a command runs", "board.c", "kept.watch_s && !busy &&", "kept.watch_s &&", "test_the_watch_waits"),
    ("a line does not hold the watch off", "commands.c", "    if (!empty)\n        board_heard(true);\n", "", "test_a_pc_that_hangs", "    if (!empty)\n        board_heard(false);\n", ""),
    ("the watch stops a unit with nothing on", "board.c", "        if (anything_on()) {", "        if (1) {", "test_a_pc_that_hangs"),
    ("a closed contact does not count as something on", "board.c", "        if (line_state(contact_line[n]) != 0) ", "        if (0) ", "test_a_contact_alone"),
    ("the watch is forgotten when the calibration is cleared", "commands.c", "    kept.watch_s = watch;\n", "", "test_the_watch_is_kept"),
    ("the watch is written to the flash though it is the same", "commands.c", "    if (kept.watch_s == s) ", "    if (0) ", "test_the_watch_is_kept"),
    ("a watch of more than an hour is taken", "commands.c", "parse_int(a->v[0], 0, 3600, &s)", "parse_int(a->v[0], 0, 65535, &s)", "test_the_watch_is_kept"),
    ("an answer goes to the PC, whoever asked", "commands.c", "    if (to == FROM_DEBUG)", "    if (0)", "test_the_debug_uart_takes"),
    ("the debug UART's characters go into the PC's line", "commands.c", "            in[from].line[in[from].n++] = c;", "            in[0].line[in[0].n++] = c;", "test_an_answer_goes_to_who_asked"),
    ("a damaged line is done", "commands.c", "    if (in[from].spoilt)\n        spoilt(from);\n    else if", "    if (0)\n        spoilt(from);\n    else if", "test_a_damaged_line"),
    ("damage with no line behind it spoils the next one", "commands.c", "        if (in[from].spoilt && hal_us() - in[from].at > SPOILT_US)", "        if (0)", "test_a_damaged_line"),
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
