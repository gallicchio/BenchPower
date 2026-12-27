"""Can the bench's steps fail? Each is run on a simulated board with one fault, and the step that is there for it must find it.

    pytest bringup/                 after python3 firmware/build.py --host
"""
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "firmware"), os.path.join(ROOT, "firmware", "test")]
sys.dont_write_bytecode = True
import build                                                            # noqa: E402
import run                                                              # noqa: E402
import steps                                                            # noqa: E402
from simboard import Board                                              # noqa: E402

# a fault that the simulator's side channel can make, and the step that must find it
FAULTS = [
    ("a USB port's monitor is not soldered", ["dead A 0x44"], "itself"),
    ("an expander does not answer", ["dead B 0x21"], "itself"),
    ("the first ADC does not answer", ["dead ADC 1"], "itself"),
    ("the input is low", ["supply 10.9"], "itself"),
    ("something leaks into OUT6", ["back OUT6 1.5"], "all_off"),
    ("a bridge from OUT3 to ground, 40 ohm", ["load OUT3 40"], "each_alone"),
    ("USB6's lock does not open", ["nolock 6"], "lock"),
    ("USB7's lock never closes again after a high supply", ["stucklock 7"], "supply_to_port"),
    ("inputs 5 and 6 are joined by solder", ["bridge 5 6"], "inputs"),
    *[("the red button's wire does not reach X%d" % n, ["noreset %d" % n], "button") for n in range(1, 6)],
]


def failed(board, names=()):
    out = run.run(board, run.Simulated(board), names, sim=True)
    assert out, "no step ran"
    return {n for n, r in out.items() if r.bad}


@pytest.mark.parametrize("name", [s["name"] for s in steps.STEPS if not s["meter"]])
def test_a_good_board_passes(name):
    with Board() as b:
        assert failed(b, [name]) == set()
        assert not b.breaches()


def test_a_lock_that_remembers_is_good_too():
    """What the fuse's data sheet leaves open: the emulated board's comparators remember a high supply while the port is off, the simulated board's only when told."""
    with Board() as b:
        b.side("keeplock 7")
        assert failed(b, ["supply_to_port"]) == set()


@pytest.mark.parametrize("what, side, who", FAULTS, ids=[f[0].replace(" ", "_") for f in FAULTS])
def test_a_fault_is_found(what, side, who):
    with Board() as b:
        for line in side:
            b.side(line)
        b.side("skip 50")
        assert failed(b, [who]) == {who}


# the firmware's tables and drivers broken as test_mutants.py does it: what a crossed track would look like from outside
MUTANTS = [
    ("two enables crossed", "board_tables.c", "L_EN_USB2, L_EN_USB3", "L_EN_USB3, L_EN_USB2", "each_alone"),
    ("a limit ten times too high", "monitor.c", "amps * ohms(m) / SHUNT_LSB", "10 * amps * ohms(m) / SHUNT_LSB", "each_loaded"),
    ("the lock is not asked", "outlet.c", "if (fmaxf(s->volts, s->at) > LOCKED_VOLTS + 1e-3f && !ports[o].unlocked)", "if (0)", "supply_to_port"),
    ("the watch never runs out", "board.c", "if (kept.watch_s && !busy && !silent", "if (0 && !busy && !silent", "hangs"),
    ("the button goes unnoticed", "outlet.c", "        if (!was_low || fell)\n            line_was_low();\n", "", "button"),
    ("an offer of 3 A is 1.5 A", "outlet.c", "amps < 2 ? 2 : 3;", "2;", "usb_c"),
    ("a board that was pulled out is not missed", "outlet.c", "ports[o].missing = there || !ports[o].seen ? 0 : ports[o].missing + 1;", "ports[o].missing = 0;", "pulled_out"),
    ("two inputs crossed", "inputs.c", "sum[8 * c + i] += v[i];", "sum[8 * c + (i == 2 || i == 3 ? 5 - i : i)] += v[i];", "inputs"),
]


@pytest.mark.parametrize("what, file, old, new, who", MUTANTS, ids=[m[0].replace(" ", "_") for m in MUTANTS])
def test_a_crossed_wire_is_found(tmp_path, what, file, old, new, who):
    src = str(tmp_path / "src")
    shutil.copytree(os.path.join(ROOT, "firmware", "src"), src)
    path = os.path.join(src, file)
    text = open(path).read()
    assert old in text, "the firmware has changed: this line has to follow"
    open(path, "w").write(text.replace(old, new))
    with Board(sim=build.host(str(tmp_path / "out"), src, quick=True)) as b:
        assert failed(b, [who]) == {who}


@pytest.mark.parametrize("what, side, who", FAULTS[:6], ids=[f[0].replace(" ", "_") for f in FAULTS[:6]])
def test_nothing_comes_after_a_step_that_failed(what, side, who, capsys):
    """From Kimi's review: a board that had failed "everything off" went on to the loads and the shorts."""
    names = [s["name"] for s in steps.STEPS if not s["meter"]]
    with Board() as b:
        for line in side:
            b.side(line)
        b.side("skip 50")
        out = run.run(b, run.Simulated(b), sim=True)
        assert list(out) == names[:names.index(list(out)[-1]) + 1] and names.index(list(out)[-1]) <= names.index(who)
        assert [n for n, r in out.items() if r.bad] == [list(out)[-1]]
        assert not any(b.state()["fed"].values()) and "STOPPED" in capsys.readouterr().out


def test_a_step_with_a_load_stops_at_once():
    with Board() as b:
        b.side("back USB3 1.5")                                         # this one first: with it USB3 does not read what it should
        b.side("dead A 0x42")
        out = run.run(b, run.Simulated(b), ["each_loaded"], sim=True)["each_loaded"]
        assert out.bad == 1 and "FAIL" in out.lines[-1] or "stopped" in out.lines[-1]


def test_the_meters_steps_need_no_board(monkeypatch, capsys):
    monkeypatch.setattr("builtins.input", lambda *_: "0")               # 0 ohm: a short
    out = run.run(None, run.Hands(None), ["cold", "first_power"])
    assert list(out) == ["cold"] and out["cold"].bad and "DOES NOT ANSWER" not in capsys.readouterr().out
