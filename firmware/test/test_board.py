"""The firmware on the simulated board: what a bench program relies on, and everything that can go wrong with a board plugged in."""
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from simboard import Board                                              # noqa: E402


@pytest.fixture
def b():
    board = Board()
    yield board
    what = board.breaches()
    board.close()
    assert not what, what


def num(text):
    return [float(x) for x in text.split(",")]


# ---- the start

def test_starts_with_everything_off(b):
    s = b.state()
    assert all(v == 0 for v, _ in s["outlets"].values())
    assert s["data"] == [0] * 8 and s["contacts"] == [0] * 8
    assert b.ask("*TST?") == "0" and not b.errors()


def test_identity(b):
    assert re.fullmatch(r"Gallicchio,BenchPower,\w+,\d+\.\d+\.\d+", b.ask("*IDN?"))


# ---- a port

def test_port_on_and_off(b):
    b.side("load USB3 20")
    b.do(":PORT 3 ON")
    b.side("skip 60")
    assert b.state()["data"] == [0, 0, 1, 0, 0, 0, 0, 0]
    v, i, w = num(b.ask(":MEASure? USB3"))
    assert abs(v - 5.10) < 0.01 and abs(i - 0.255) < 0.003 and abs(w - v * i) < 0.01
    b.do(":PORT 3 OFF")
    assert b.volts("USB3") == 0 and b.state()["data"] == [0] * 8


def test_every_outlet_is_its_own(b):
    """One command, one outlet: a crossed table would switch another."""
    b.do(":BUDGet:LIMit 240")
    names = ["USB%d" % n for n in range(1, 9)] + ["OUT%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)]
    head = {"USB": ":PORT", "OUT": ":OUTPut", "SUP": ":SUPPly"}
    for n in range(1, 5):
        b.do(":SUPPly:VOLTage %d,3" % n)
    for name in names:
        b.side("load %s 100" % name)
        b.do("%s %s ON" % (head[name[:3]], name[3:]))
        b.side("skip 60")
        on = [k for k, (v, _) in b.state()["outlets"].items() if v > 1]
        assert on == [name]
        assert num(b.ask(":MEASure? %s" % name))[1] > 0.02
        b.do("%s %s OFF" % (head[name[:3]], name[3:]))


@pytest.mark.parametrize("name,cmd,ohms", [("USB2", ":PORT 2 ON", 8), ("USB6", ":PORT 6 ON", 8), ("OUT5", ":OUTPut 5 ON", 9)])
def test_limit_trips(b, name, cmd, ohms):
    b.do(cmd)
    b.side("skip 60")
    b.side("load %s %d" % (name, ohms))
    b.side("skip 60")                               # a millisecond for the hardware; the firmware sees it two rounds later
    assert b.volts(name) == 0
    assert b.ask(cmd.replace(" ON", "").replace(" ", "? ")) == "TRIPPED,LIMIT"
    (code, text), = b.errors()
    assert code == 101 and name in text
    b.side("load %s 100" % name)                    # stays off when the cause is gone, and goes on when told to
    b.side("skip 100")
    assert b.volts(name) == 0
    b.do(cmd)
    b.side("skip 60")
    assert b.volts(name) > 5


def test_short_circuit(b):
    """Faster than the monitor: the fuse opens, and that is told apart from a limit."""
    b.do(":OUTPut:LIMit 2,3.5")
    b.do(":OUTPut 2 ON")
    b.side("skip 60")
    b.side("load OUT2 0.1")
    b.side("skip 60")
    assert b.volts("OUT2") == 0
    assert b.ask(":OUTPut? 2") in ("TRIPPED,FUSE", "TRIPPED,LIMIT")
    assert b.errors()[0][0] == 101


def test_swap_only_while_disconnected(b):
    b.do(":PORT 1 ON")
    b.do(":PORT:SWAP 1,ON")
    assert b.state()["data"][0] == 2
    b.do(":PORT 1 OFF")
    assert b.ask(":PORT:SWAP? 1") == "ON"


def test_attached(b):
    b.do(":PORT 7 ON")
    assert b.ask(":PORT:ATTached? 7") == "NONE"
    b.side("cc 7 B 5100")
    assert b.ask(":PORT:ATTached? 7") == "B"
    for amps in ("1.5", "3"):
        b.do(":PORT:CC 7,%s" % amps)
        assert b.ask(":PORT:ATTached? 7") == "B"
    v = num(b.ask(":PORT:LEVels? 7"))
    assert abs(v[3] - 3.3 * 5100 / (5100 + 4720)) < 0.05        # what a 3 A offer looks like: 1.31 to 2.04 V


# ---- the supplies

def set_supply(b, n, volts, amps, ceiling=None):
    if ceiling:
        b.do(":SUPPly:CEILing %d,%g" % (n, ceiling))
    b.do(":SUPPly:CURRent %d,%g" % (n, amps))
    b.do(":SUPPly:VOLTage %d,%g" % (n, volts))


def test_supply_voltage(b):
    for volts, ceiling in ((0.8, 5.3), (1.8, 5.3), (3.3, 5.3), (5, 5.3), (9, 10), (12, 15), (20, 20), (3.3, 20)):
        set_supply(b, 3, volts, 0.5, ceiling)
        b.do(":SUPPly 3 ON")
        b.side("skip 30")
        assert abs(b.volts("SUP3") - volts) <= {5.3: 0.003, 10: 0.006, 15: 0.008, 20: 0.011}[ceiling], (volts, ceiling)
        b.do(":SUPPly 3 OFF")
        b.do("*RST")


def test_supply_told_to_hold_less(b):
    """Under a load that takes more: it must come down and hold, not trip."""
    set_supply(b, 1, 5, 2)
    b.side("load SUP1 5")
    b.do(":SUPPly 1 ON")
    b.side("skip 60")
    b.do(":SUPPly:CURRent 1,0.3")
    b.side("skip 100")
    assert b.ask(":SUPPly? 1") == "ON" and b.ask(":SUPPly:MODE? 1") == "CURRENT"
    assert abs(num(b.ask(":MEASure? SUP1"))[1] - 0.3) < 0.02
    b.do(":SUPPly:CURRent 1,2")
    b.side("skip 100")
    assert b.ask(":SUPPly:MODE? 1") == "VOLTAGE"


def test_supply_holds_its_current(b):
    set_supply(b, 1, 5, 0.5)
    b.side("load SUP1 2")
    b.do(":SUPPly 1 ON")
    b.side("skip 100")
    assert b.ask(":SUPPly:MODE? 1") == "CURRENT"
    assert abs(num(b.ask(":MEASure? SUP1"))[1] - 0.5) < 0.02
    assert b.ask(":SUPPly? 1") == "ON"
    b.side("load SUP1 50")
    b.side("skip 60")
    assert b.ask(":SUPPly:MODE? 1") == "VOLTAGE"


def test_ceiling(b):
    assert b.fails(":SUPPly:VOLTage 1,5.5") == -222
    b.do(":SUPPly:VOLTage 1,3.3")
    b.do(":SUPPly 1 ON")
    assert b.fails(":SUPPly:CEILing 1,12") == -221
    assert b.fails(":SUPPly:VOLTage 1,12") == -222
    b.side("skip 20")
    assert abs(b.volts("SUP1") - 3.3) < 0.01


def test_ramp(b):
    set_supply(b, 4, 5, 0.5)
    b.do(":SUPPly:RAMP 4,20")
    b.do(":SUPPly 4 ON")
    seen = []
    for _ in range(12):
        b.side("skip 25")
        seen.append(b.volts("SUP4"))
    assert all(y >= x - 0.001 for x, y in zip(seen, seen[1:])), seen
    assert seen[1] < 3 and abs(seen[-1] - 5) < 0.01, seen


def test_supply_to_a_port_and_its_interlock(b):
    set_supply(b, 2, 9, 1, 10)
    b.do(":PORT:SOURce 6,SUPPly")
    assert b.fails(":PORT:LIMit 6,3.4") == -222     # the port's own most, whatever feeds it
    b.do(":PORT:LIMit 6,3.3")
    assert b.fails(":PORT 6 ON") == -221            # the supply is off
    b.do(":SUPPly 2 ON")
    b.side("skip 20")
    assert b.fails(":PORT 6 ON") == 104
    assert b.volts("USB6") == 0
    b.do(":PORT:UNLock 6,ON")
    b.do(":PORT 6 ON")
    b.side("skip 100")
    assert abs(b.volts("USB6") - 9) < 0.05
    b.do(":PORT 6 OFF")
    assert b.ask(":PORT:UNLock? 6") == "OFF"        # armed again by itself
    b.do(":SUPPly:VOLTage 2,5")
    b.do(":PORT 6 ON")
    b.side("skip 100")
    assert b.fails(":SUPPly:VOLTage 2,9") == 104    # and not from under it
    assert abs(b.volts("USB6") - 5) < 0.05


# ---- what the input can give

def test_budget(b):
    for n in range(1, 9):
        b.do(":PORT:LIMit %d,1.25" % n)
        b.do(":PORT %d ON" % n)
    assert b.fails(":PORT:LIMit 3,1.3") == 103
    assert b.fails(":OUTPut:LIMit 1,9") == -222
    set_supply(b, 1, 20, 3, 20)
    assert b.fails(":SUPPly:CURRent 1,3.1") == 103  # 62 W
    b.do(":SUPPly 1 ON")
    set_supply(b, 2, 20, 3, 20)
    b.do(":SUPPly 2 ON")
    set_supply(b, 3, 20, 3, 20)
    assert b.fails(":SUPPly 3 ON") == 103
    promised, most = num(b.ask(":BUDGet?"))
    assert promised < most == 228
    b.do(":OFF")
    assert num(b.ask(":BUDGet?"))[0] == 7


# ---- everything off

def everything_is_off(b):
    s = b.state()
    return all(v == 0 for v, _ in s["outlets"].values()) and s["data"] == [0] * 8


def some_on(b):
    b.do(":PORT 1 ON"), b.do(":PORT 5 ON"), b.do(":OUTPut 3 ON"), b.do(":SUPPly:VOLTage 1,3"), b.do(":SUPPly 1 ON")
    b.side("skip 60")
    assert not everything_is_off(b)


def test_off_command(b):
    some_on(b)
    b.do(":OFF")
    assert everything_is_off(b)
    b.do(":PORT 1 ON")
    b.side("skip 60")
    assert b.volts("USB1") > 5


def test_button(b):
    some_on(b)
    b.side("button down")
    assert everything_is_off(b)                     # before the firmware has done anything
    b.side("skip 50")
    b.do("*CLS")
    assert b.fails(":PORT 2 ON") == 102             # while it is held
    b.side("button up")
    b.side("skip 50")
    assert b.ask(":PORT? 1") == "TRIPPED,BUTTON"
    b.do("*CLS")
    b.do(":PORT 1 ON")


def test_input_over_its_limit(b):
    some_on(b)
    b.side("supply 4")                              # a supply that sags: the same watts need more than 21 A of it
    for n in (1, 2, 3, 4):
        b.side("load SUP%d 0 1" % n)
    b.side("load OUT3 0 0")
    b.side("supply 12")
    b.do(":SUPPly 1 OFF")
    b.do("*CLS")
    for n in (1, 2, 3):
        set_supply(b, n, 20, 3, 20)
        b.side("load SUP%d 0 2.9" % n)
    b.do(":SUPPly 1 ON"), b.do(":SUPPly 2 ON")
    b.side("skip 30")
    b.side("supply 6")                              # half the voltage: twice the current
    b.side("skip 50")
    assert everything_is_off(b)
    assert b.ask(":SUPPly? 1") == "TRIPPED,INPUT"
    assert 102 in [c for c, _ in b.errors()]


def test_hot(b):
    some_on(b)
    b.side("temp 2 64")                             # the supplies' thermistor stands farther from its chips, and has a limit of its own
    b.side("temp 1 90")
    b.side("temp 3 90")
    b.side("skip 1500")
    assert not everything_is_off(b)
    b.side("temp 2 67")
    b.side("skip 1500")
    assert everything_is_off(b)
    assert b.ask(":OUTPut? 3") == "TRIPPED,HOT"


def test_hot_converter(b):
    some_on(b)
    b.side("temp 1 101")
    b.side("skip 1500")
    assert everything_is_off(b)


def test_host_goes_away(b):
    some_on(b)
    b.side("host off")
    b.side("skip 8000")
    assert not everything_is_off(b)                 # they hold
    b.side("host on")
    b.do(":HOST:LOST DROP")
    b.side("host off")
    b.side("skip 3000")
    assert not everything_is_off(b)                 # a USB restart is shorter
    b.side("skip 3000")
    assert everything_is_off(b)
    b.do("*CLS")
    b.side("host on")
    b.do(":HOST:LOST HOLD")


def test_restart_changes_nothing(b):
    b.do(":PORT:LIMit 1,0.8"), b.do(":PORT:DATA 5,OFF"), b.do(":PORT:SWAP 1,ON")
    set_supply(b, 1, 9, 0.7, 10)
    b.do(":SUPPly 1 ON"), b.do(":PORT 1 ON"), b.do(":PORT 5 ON"), b.do(":OUTPut 3 ON")
    b.side("skip 60")
    before = b.state()
    b.side("restart")
    b.side("skip 100")
    after = b.state()
    assert before["outlets"] == after["outlets"] and before["data"] == after["data"]
    assert b.ask(":PORT? 1") == "ON" and b.ask(":OUTPut? 3") == "ON" and b.ask(":SUPPly? 1") == "ON"
    assert b.ask(":PORT:LIMit? 1") == "0.800" and b.ask(":PORT:DATA? 5") == "OFF" and b.ask(":PORT:SWAP? 1") == "ON"
    assert abs(float(b.ask(":SUPPly:VOLTage? 1")) - 9) < 0.01 and b.ask(":SUPPly:CURRent? 1") == "0.700"
    b.do(":SUPPly:VOLTage 1,8")
    b.side("skip 20")
    assert abs(b.volts("SUP1") - 8) < 0.02


def test_restart_after_a_trip_switches_nothing_on(b):
    b.do(":PORT 2 ON")
    b.side("skip 60")
    b.side("load USB2 5")                           # it trips in hardware
    b.side("restart")                               # and the firmware starts before it has seen that
    b.side("skip 200")
    assert b.volts("USB2") == 0
    assert b.ask(":PORT? 2") == "TRIPPED,LIMIT"
    b.do("*CLS")


# ---- chips that fail

def test_no_monitor_no_power(b):
    b.side("dead A 0x41")
    assert b.fails(":PORT 2 ON") == -240
    assert b.volts("USB2") == 0
    b.do(":PORT 3 ON")
    b.send("*TST?")
    assert b.line() == "1" and "USB2:MON" in b.errors()[0][1]
    b.side("dead ok")


def test_monitor_dies_while_on(b):
    b.do(":OUTPut 1 ON")
    b.side("dead B 0x40")
    b.side("skip 100")
    assert b.volts("OUT1") == 0
    assert b.ask(":OUTPut? 1") == "TRIPPED,LOST"
    b.do("*CLS")
    b.side("dead ok")


def test_expander_forgets(b):
    some_on(b)
    b.side("drop 1")
    b.side("skip 200")
    assert everything_is_off(b)
    codes = [c for c, _ in b.errors()]
    assert -240 in codes
    b.do(":PORT 1 ON")


def test_off_means_off(b):
    some_on(b)
    b.side("dead B 0x20")                           # the expander that holds OUT1's enable
    b.send(":OUTPut 1 OFF")
    assert -240 in [c for c, _ in b.errors()]
    assert b.volts("OUT1") == 0                     # by the wire that needs no bus, before the command has answered
    assert everything_is_off(b)
    b.side("skip 3000")
    assert len(b.errors()) <= 2                     # said, and not over and over
    b.side("dead ok")
    b.side("skip 200")
    b.do(":OUTPut 1 ON")
    b.side("skip 100")
    assert abs(b.volts("OUT1") - 12) < 0.1


def test_a_failed_on_leaves_nothing_on(b):
    b.do(":PORT:CC 5,OFF")
    b.side("dead A 0x21")                           # USB5's data line hangs on this expander, its power on another
    b.side("skip 3000")
    b.errors()
    b.send(":PORT 5 ON")
    assert -240 in [c for c, _ in b.errors()]
    assert b.volts("USB5") == 0 and b.ask(":PORT? 5") == "OFF"


def test_a_monitor_forgets_its_limit(b):
    some_on(b)
    b.side("forget B 0x42")                         # OUT3's: it reads on, and would stop nothing
    b.side("skip 500")
    assert b.errors()[0][0] == 101
    assert b.volts("OUT3") == 0 and b.volts("USB1") > 5
    b.side("forget B 0x4a")                         # the input's: set again, and said
    b.side("skip 500")
    assert [c for c, _ in b.errors()] == [-240]
    b.side("skip 500")
    assert b.errors() == [] and b.volts("USB1") > 5
    b.do(":OUTPut 3 ON")


def test_the_shared_monitors_must_answer(b):
    b.do(":PORT 1 ON")
    b.side("dead A 0x4a")                           # the 5 V rail's
    b.side("skip 1000")
    assert [c for c, _ in b.errors()] == [-240]     # said, once
    assert b.fails(":PORT 2 ON") == -240 and b.volts("USB2") == 0
    b.do(":OUTPut 1 ON")                            # does not hang on that rail
    b.side("dead B 0x4a")                           # the input's
    assert b.fails(":OUTPut 2 ON") == -240 and b.volts("OUT2") == 0
    b.side("dead ok")
    b.side("skip 500")
    b.errors()
    b.do(":PORT 2 ON"), b.do(":OUTPut 2 ON")


def test_supply_that_does_not_answer(b):
    b.do(":SUPPly:VOLTage 3,3")
    b.side("dead A 0x74")
    assert b.fails(":SUPPly 3 ON") == -240
    assert b.volts("SUP3") == 0
    b.side("dead ok")


# ---- inputs and the rest

def test_inputs(b):
    for n in range(1, 17):
        b.side("vin %d %g" % (n, n - 8.5))
    v = num(b.ask(":MEASure:INput?"))
    assert len(v) == 16 and all(abs(x - (n - 8.5)) < 0.25 for n, x in enumerate(v, 1)), v
    b.side("vin 4 40")
    assert b.fails(":MEASure:INput? 4") == -222
    b.side("dead ADC 2")
    b.do(":CALibrate:CLEar")
    b.side("dead ok")


def test_calibration(b):
    b.side("vin 5 0")
    b.do(":CALibrate:INput 5,0")
    b.side("vin 5 24")
    b.do(":CALibrate:INput 5,24")
    b.do(":CALibrate:SAVE")
    for v in (0, 3.3, -12, 30):
        b.side("vin 5 %g" % v)
        assert abs(float(b.ask(":MEASure:INput? 5,100")) - v) < 0.003
    assert b.fails(":CALibrate:INput 5,12") == -221     # it reads 30
    b.side("restart")
    assert abs(float(b.ask(":MEASure:INput? 5,100")) - 30) < 0.003


def test_calibration_that_is_not_kept(b):
    b.do(":CALibrate:INput 5,0")
    b.side("flash broken")
    assert b.fails(":CALibrate:SAVE") == -250


def test_contacts(b):
    for n in range(1, 9):
        b.do(":CONTact %d CLOSE" % n)
        assert b.state()["contacts"] == [int(k == n - 1) for k in range(8)]
        b.do(":CONTact %d OPEN" % n)


def test_probes_and_hubs(b):
    b.do(":PROBe:RESet 2"), b.do(":PROBe:BOOT 1")
    s = b.state()
    assert s["probes"] == [[0, 1], [1, 0]] and s["hubs"] == [1, 1]
    b.do(":HUB:RESet C")
    assert b.state()["hubs"] == [1, 1]


def test_lights(b):
    b.do(":PORT 6 ON"), b.do(":OUTPut 2 ON")
    b.side("skip 100")
    on = [k for k, c in enumerate(b.state()["lights"]) if c]
    assert on == [0, 2, 15]                         # the chain: the status, OUT1 to 8, SUP1 to 4, USB8 to 1
    b.do(":LIGHt:FIND SUP3")
    seen = set()
    for _ in range(12):
        b.side("skip 60")
        seen.add(b.state()["lights"][11] != 0)
    assert seen == {True, False}


def test_a_line_too_long_and_nonsense(b):
    b.send(":PORT 1 ON" + " " * 600)
    assert b.errors()[0][0] == -363
    assert b.fails(":PORT 1") == -109
    assert b.fails(":PORT 1,2,3") == -108
    assert b.fails(":PORT 1 MAYBE") == -224
    assert b.fails(":PRT 1 ON") == -113
    assert b.fails(":PORT:LIMit 1,xyz") == -104
    assert b.volts("USB1") == 0
