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
    assert not b.fed("USB3") and b.state()["data"] == [0] * 8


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
    assert not b.fed(name)
    assert b.ask(cmd.replace(" ON", "").replace(" ", "? ")) == "TRIPPED,LIMIT"
    (code, text), = b.errors()
    assert code == 101 and name in text
    b.side("load %s 100" % name)                    # stays off when the cause is gone, and goes on when told to
    b.side("skip 100")
    assert not b.fed(name)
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
    assert not b.fed("OUT2")
    assert b.ask(":OUTPut? 2") in ("TRIPPED,FUSE", "TRIPPED,LIMIT")
    assert b.errors()[0][0] == 101


@pytest.mark.parametrize("name,on,limit,uf,slew", [
    ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,3", 551, 7),              # ECP5-white-rabbit behind its TPS2121: 3.9 A for 0.7 ms
    ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,2", 551, 7),
    ("USB2", ":PORT 2 ON", ":PORT:LIMit 2,0.5", 100, 10),           # 1 A for half a millisecond, at the limit of every start
    ("OUT5", ":OUTPut 5 ON", ":OUTPut:LIMit 5,3", 400, 7),          # 2.8 A for 1.7 ms, and 0.5 A beside it
])
def test_a_board_may_charge_its_capacitors(b, name, on, limit, uf, slew):
    """At any moment of the monitor's conversions, when the outlet is switched on and when the board is plugged into one that is on."""
    b.do(limit)
    if name == "OUT5":
        b.side("load OUT5 0 0.5")
    for k in range(9):
        b.side("starts %s %d %g %.3f" % (name, uf, slew, 1 + 0.27 * k))
        b.do(on)
        b.side("skip 100")
        assert b.fed(name)
        b.side("starts %s %d %g %.3f" % (name, uf, slew, 0.27 * k))         # the next board, or the same one again
        b.side("skip 20")
        assert b.fed(name)
        b.do(on.replace("ON", "OFF"))
        b.side("skip 30")
    assert b.errors() == []


@pytest.mark.parametrize("name,on,limit,amps,ms", [
    ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,1", 1.15, 5), ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,0.8", 3.2, 2.9),
    ("OUT3", ":OUTPut 3 ON", ":OUTPut:LIMit 3,1", 1.15, 5), ("OUT3", ":OUTPut 3 ON", ":OUTPut:LIMit 3,0.8", 3.2, 2.9)])
def test_an_overload_lasts_milliseconds(b, name, on, limit, amps, ms):
    """What the patience costs, and no more: 4.4 ms at the most, 2.8 at four times the limit. At any moment of the monitor's conversions."""
    b.do(limit)
    for k in range(9):
        b.do(on)
        b.side("skip %g" % (100 + 0.53 * k))
        b.side("load %s 0 %g" % (name, amps))
        b.side("skip %g" % ms)
        assert not b.fed(name)
        b.side("skip 60")
        assert b.ask(on.replace(" ON", "").replace(" ", "? ")) == "TRIPPED,LIMIT"
        b.side("load %s 0" % name)
        b.errors()


@pytest.mark.parametrize("name,on,limit,holds,ms", [
    ("USB1", ":PORT 1 ON", ":PORT:LIMit 1,0.5", 2.33, 2.9), ("USB1", ":PORT 1 ON", ":PORT:LIMit 1,2", 2.33, 4.9),
    ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,0.5", 3.85, 2.9), ("USB5", ":PORT 5 ON", ":PORT:LIMit 5,3.3", 3.85, 4.9),
    ("OUT8", ":OUTPut 8 ON", ":OUTPut:LIMit 8,1", 4.04, 2.9), ("OUT8", ":OUTPut 8 ON", ":OUTPut:LIMit 8,3.5", 4.04, 4.9)])
def test_a_dead_short(b, name, on, limit, holds, ms):
    """The fuse has the current down to its own limit at once, whatever the monitor's patience; then the monitor switches off: after 2.8 ms at the most with a limit far below the fuse's,
    4.4 with the highest, and up to half a millisecond of the model's step. At any moment of the monitor's conversions."""
    b.do(limit)
    for k in range(9):
        b.do(on)
        b.side("skip %g" % (100 + 0.53 * k))
        b.side("load %s 0.02" % name)
        b.side("skip 0.2")
        assert b.state()["outlets"][name][1] < 1.05 * holds
        b.side("skip %g" % (ms - 0.2))
        assert b.state()["outlets"][name][1] == 0                   # amperes: volts there are none in a short
        b.side("skip 60")
        assert b.ask(on.replace(" ON", "").replace(" ", "? ")) == "TRIPPED,LIMIT"        # and not the fuse, which would open by itself after 5 ms
        b.side("load %s 0" % name)
        b.side("skip 100")
        assert not b.fed(name)                                      # latched
        b.errors()


def test_what_the_whole_unit_shares_stays_quick(b):
    """The 5 V converter gives up 0.26 ms after its limit: three boards that start at the same moment, 10.8 A for 1.3 ms, are stopped by the rail's own monitor, as before."""
    for p in (5, 6, 7):
        b.do(":PORT:LIMit %d,2.6" % p)
        b.do(":PORT %d ON" % p)
    b.side("skip 100")
    for p in (5, 6, 7):
        b.side("starts USB%d 900 4 3" % p)
        b.side("skip 20")
    assert all(b.fed("USB%d" % p) for p in (5, 6, 7))               # one after another they may
    b.side("starts together")
    b.side("skip 60")
    assert not any(b.fed("USB%d" % p) for p in (5, 6, 7))
    assert b.ask(":STOP?") == "1,RAIL5"
    b.errors()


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
    assert not b.fed("USB6")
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
        b.do(":PORT:LIMit %d,1" % n)
        b.do(":PORT %d ON" % n)
    assert b.fails(":PORT:LIMit 3,1.05") == 103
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
    s = b.state()                                   # a supply's capacitors may still be full: test_off_empties_a_supply
    return not any(s["fed"].values()) and s["converting"] == [0] * 4 and s["data"] == [0] * 8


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


def test_button_at_any_moment(b):
    """Whatever the program was looking at when it came down: the button is named, and no part that the button switched off."""
    b.do(":SUPPly:VOLTage 1,3")
    for k in range(160):
        for c in (":PORT 1 ON", ":PORT 5 ON", ":OUTPut 3 ON", ":SUPPly 1 ON"):
            b.do(c)
        b.side("press %.3f" % (8 + 0.0731 * k))
        b.side("skip 40")
        assert [c for c, _ in b.errors()] == [102] and b.ask(":STOP?").endswith("BUTTON"), k
        b.clear()


def test_button_at_any_moment_with_a_slow_wire(b):
    """The firmware gives the all-off wire 3 ms to rise. This board's needs 0.4 ms (3.4 k, 100 nF), and its chips answer again before the firmware could ask one: so
    the wait is tried on a wire of 1 ms, as it was with 10 k, where a firmware that does not wait blames a chip that is only still held."""
    b.side("wire 1.0")
    test_button_at_any_moment(b)


def test_button(b):
    some_on(b)
    b.side("button down")
    assert everything_is_off(b)                     # before the firmware has done anything
    b.side("skip 50")
    b.do("*CLS")
    assert b.fails(":PORT 2 ON") == 102             # while it is held
    b.side("button up")
    b.side("skip 50")
    assert b.ask(":PORT? 1") == "TRIPPED,BUTTON" and b.ask(":STOP?") == "1,BUTTON"
    b.clear()
    b.do(":PORT 1 ON")
    b.side("bounce 5")
    b.side("skip 50")
    assert [c for c, _ in b.errors()] == [102] and b.ask(":STOP?") == "2,BUTTON"


def test_input_over_its_limit(b):
    for n in (1, 2, 3):
        set_supply(b, n, 20, 3, 20)
        b.side("load SUP%d 0 2.9" % n)
        b.do(":SUPPly %d ON" % n)
    b.do(":OUTPut:LIMit 3,2.1")
    b.side("load OUT3 0 2")
    b.do(":OUTPut 3 ON")
    b.side("skip 30")
    assert not everything_is_off(b)                 # all that the budget allows, and 12 V bear it
    b.side("supply 9.3")                            # a supply that sags: the same watts take more than 21 A of it. Below 9.0 V the input circuit opens
    b.side("skip 50")
    assert everything_is_off(b)
    assert b.ask(":SUPPly? 1") == "TRIPPED,INPUT"
    assert 102 in [c for c, _ in b.errors()]


def test_hot(b):
    some_on(b)
    b.side("temp 2 83")                             # the supplies' thermistor stands farther from its chips, and has a limit of its own
    b.side("temp 1 88")
    b.side("temp 3 90")
    b.side("skip 1500")
    assert not everything_is_off(b)
    b.side("temp 2 87")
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
    b.side("host on")
    b.do("*CLS")
    b.do(":HOST:LOST HOLD")


def test_restart_changes_nothing(b):
    b.do(":PORT:LIMit 1,0.8"), b.do(":PORT:DATA 5,OFF"), b.do(":PORT:SWAP 1,ON")
    set_supply(b, 1, 9, 0.7, 10)
    b.do(":SUPPly 1 ON"), b.do(":PORT 1 ON"), b.do(":PORT 5 ON"), b.do(":OUTPut 3 ON")
    b.side("skip 60")
    before = b.state()
    b.side("restart")
    b.side("skip 100")
    assert [c for c, _ in b.errors()] == [105]
    after = b.state()
    assert before["outlets"] == after["outlets"] and before["data"] == after["data"]
    assert b.ask(":PORT? 1") == "ON" and b.ask(":OUTPut? 3") == "ON" and b.ask(":SUPPly? 1") == "ON"
    assert b.ask(":PORT:LIMit? 1") == "0.800" and b.ask(":PORT:DATA? 5") == "OFF" and b.ask(":PORT:SWAP? 1") == "ON"
    assert abs(float(b.ask(":SUPPly:VOLTage? 1")) - 9) < 0.01 and b.ask(":SUPPly:CURRent? 1") == "0.700"
    b.do(":SUPPly:VOLTage 1,8")
    b.side("skip 400")                              # nothing but its resistor empties it
    assert abs(b.volts("SUP1") - 8) < 0.02


def test_restart_after_a_trip_switches_nothing_on(b):
    b.do(":PORT 2 ON")
    b.side("skip 60")
    b.side("load USB2 5")
    b.side("skip 4.4")                              # it trips in hardware
    assert not b.fed("USB2")
    b.side("restart")                               # and the firmware starts before it has seen that
    b.side("skip 200")
    assert not b.fed("USB2")
    assert b.ask(":PORT? 2") == "TRIPPED,LIMIT"
    b.do("*CLS")


# ---- chips that fail

def test_no_monitor_no_power(b):
    b.side("dead A 0x41")
    assert b.fails(":PORT 2 ON") == -240
    assert not b.fed("USB2")
    b.do(":PORT 3 ON")
    b.send("*TST?")
    assert b.line() == "1" and "USB2:MON" in b.errors()[0][1]
    b.side("dead ok")


def test_monitor_dies_while_on(b):
    b.do(":OUTPut 1 ON")
    b.side("dead B 0x40")
    b.side("skip 100")
    assert not b.fed("OUT1")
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
    b.clear()
    b.do(":PORT 1 ON")


def test_off_means_off(b):
    some_on(b)
    b.side("dead B 0x20")                           # the expander that holds OUT3's enable, which is on
    b.send(":OUTPut 3 OFF")
    assert -240 in [c for c, _ in b.errors()]
    assert not b.fed("OUT3")                     # by the wire that needs no bus, before the command has answered
    assert everything_is_off(b)
    b.side("skip 3000")
    assert len(b.errors()) <= 2                     # said, and not over and over
    b.side("dead ok")
    b.side("skip 200")
    b.clear()
    b.do(":OUTPut 1 ON")
    b.side("skip 100")
    assert abs(b.volts("OUT1") - 12) < 0.1


def test_a_failed_on_leaves_nothing_on(b):
    b.do(":PORT:CC 5,OFF")
    b.side("dead A 0x21")                           # USB5's data line hangs on this expander, its power on another
    b.side("skip 3000")
    b.clear()
    b.send(":PORT 5 ON")
    assert -240 in [c for c, _ in b.errors()]
    assert not b.fed("USB5") and b.ask(":PORT? 5") == "OFF"


def on_nine_volts(b):
    b.side("cc 5 B 5100")
    for c in (":SUPPly:CEILing 1,20", ":SUPPly:VOLTage 1,9", ":SUPPly 1 ON", ":PORT:SOURce 5,SUPPly", ":PORT:UNLock 5,ON", ":PORT 5 ON"):
        b.do(c)
    b.side("skip 200")
    assert b.fed("USB5") and b.ask(":PORT:ATTached? 5") == "B"


@pytest.mark.parametrize("nth", range(1, 14))
def test_an_offer_that_does_not_arrive_leaves_no_port_on(b, nth):
    """From Kimi's review: the bus fails while the offer of a port at 9 V changes, and is well again before anybody looks. The port then judged its CC wires by the new offer, did not
    see its board any more, and would have left 9 V on the open socket when the board was pulled out."""
    on_nine_volts(b)
    b.side("deaf A 0x21 %d 6" % nth)                # the nth transfer with that chip from now on, and the five after it, unanswered: more than one line tries again
    b.send(":PORT:CC 5,3")
    e = b.errors()
    b.side("dead ok")
    if b.fed("USB5"):                               # it had arrived whole by then
        assert not e and b.ask(":PORT:CC? 5") == "3.0" and b.ask(":PORT:ATTached? 5") == "B"
        assert nth > 4
    else:
        assert e and b.ask(":PORT:CC? 5") == "0.5" and b.ask(":PORT? 5").startswith("TRIPPED,LOST")
    b.side("cc 5 B 0")
    b.side("skip 200")
    assert not b.fed("USB5")
    b.errors()


@pytest.mark.parametrize("close, open_, chip", [(":CONTact 4 CLOSE", ":CONTact 4 OPEN", "B 0x20"), (":QWIic:POWer 1,ON", ":QWIic:POWer 1,OFF", "A 0x20")])
def test_what_must_open_and_does_not_takes_everything_along(b, close, open_, chip):
    b.do(close), b.do(":OUTPut 1 ON"), b.side("skip 60")
    closed = lambda: b.state()["contacts"][3] if "CONT" in close else b.ask(":QWIic:POWer? 1") == "ON"
    assert closed() and b.fed("OUT1")
    b.side("deaf %s 1 6" % chip)
    b.send(open_)
    assert -240 in [c for c, _ in b.errors()]
    assert not closed() and not b.fed("OUT1")


def test_a_monitor_forgets_its_limit(b):
    some_on(b)
    b.side("forget B 0x42")                         # OUT3's: it reads on, and would stop nothing
    b.side("skip 500")
    assert b.errors()[0][0] == 101
    assert not b.fed("OUT3") and b.volts("USB1") > 5
    b.side("forget B 0x4a")                         # the input's: set again, and said
    b.side("skip 500")
    assert [c for c, _ in b.errors()] == [-240]
    b.side("skip 500")
    assert b.errors() == [] and b.volts("USB1") > 5
    b.do(":OUTPut 3 ON")


def test_the_shared_monitors_must_answer(b):
    b.do(":PORT 1 ON"), b.do(":OUTPut 1 ON")
    b.side("dead A 0x4a")                           # the 5 V rail's
    b.side("skip 1000")
    assert [c for c, _ in b.errors()] == [-240, 101]    # said, once
    assert not b.fed("USB1") and b.ask(":PORT? 1") == "TRIPPED,LOST"
    assert b.fails(":PORT 2 ON") == -240 and not b.fed("USB2")
    b.do(":OUTPut 3 ON")                            # does not hang on that rail
    b.side("dead B 0x4a")                           # the input's
    assert b.fails(":OUTPut 2 ON") == -240 and not b.fed("OUT2")
    b.side("skip 1000")
    assert everything_is_off(b) and b.ask(":OUTPut? 1") == "TRIPPED,LOST"
    b.side("dead ok")
    b.side("skip 500")
    b.errors()
    b.do(":PORT 2 ON"), b.do(":OUTPut 2 ON")


def test_supply_that_does_not_answer(b):
    b.do(":SUPPly:VOLTage 3,3")
    b.side("dead A 0x74")
    assert b.fails(":SUPPly 3 ON") == -240
    assert not b.fed("SUP3")
    b.side("dead ok")


# ---- what an outside reviewer (GPT-6.3 Astra, 2026-12-23) got past the tests above

def high(b, n=1, volts=20, amps=3):
    set_supply(b, n, volts, amps, 20)
    b.do(":SUPPly %d ON" % n)
    b.side("skip 100")


def test_a_supply_on_its_way_down_counts_as_high(b):
    high(b)
    b.do(":SUPPly:RAMP 1,0.1"), b.do(":SUPPly:VOLTage 1,5")
    assert b.fails(":SUPPly:CURRent 1,5") == 103    # 5 V are asked for, and 20 V stand there: 100 W
    assert num(b.ask(":BUDGet?"))[0] > 60
    b.do(":SUPPly:RAMP 1,0")                        # the rest at once, and not never
    b.side("skip 40")
    assert b.fails(":SUPPly:CURRent 1,5") == 103    # the converter is told 5 V, and its capacitors still have 19
    b.side("skip 2500")
    assert abs(b.volts("SUP1") - 5) < 0.03 and b.ask(":SUPPly:MODE? 1") == "VOLTAGE"
    b.do(":SUPPly:CURRent 1,5")


def test_an_unlocked_port_that_was_off_is_locked_after_a_restart(b):
    high(b)
    b.do(":PORT:UNLock 5,ON")
    assert b.state()["unlocked"] == [1, 0, 0, 0]
    b.side("restart")
    assert b.state()["unlocked"] == [0] * 4 and b.ask(":PORT:UNLock? 5") == "OFF"
    b.errors()
    b.do(":SUPPly:RAMP 1,0.1"), b.do(":SUPPly:VOLTage 1,5"), b.do(":PORT:SOURce 5,SUPPly")
    assert b.fails(":PORT 5 ON") == 104 and not b.fed("USB5")


def test_a_port_waits_for_its_supply_to_come_down(b):
    high(b, volts=9)
    b.do(":PORT:SOURce 5,SUPPly"), b.do(":SUPPly:VOLTage 1,5"), b.do(":PORT 5 ON")
    b.side("skip 200")
    assert abs(b.volts("USB5") - 5) < 0.6 and b.ask(":PORT? 5") == "ON"


def test_a_converter_that_is_silent_after_a_restart_is_switched_off(b):
    high(b)
    b.side("dead B 0x74")
    b.side("restart")
    b.side("skip 200")
    assert b.state()["converting"] == [0] * 4
    assert b.ask(":SUPPly? 1") == "TRIPPED,LOST" and sorted(c for c, _ in b.errors()) == [101, 105]
    b.side("skip 7000")
    assert b.volts("SUP1") < 0.1


def test_the_ceiling_after_a_restart_is_what_was_there(b):
    b.do(":SUPPly:CEILing 1,3.3"), b.do(":SUPPly:VOLTage 1,3.3"), b.do(":SUPPly 1 ON")
    b.side("restart")
    b.errors()
    assert b.fails(":SUPPly:VOLTage 1,5") == -222
    for _ in range(5):                              # and no step higher with each restart
        b.do(":SUPPly:VOLTage 1,%s" % b.ask(":SUPPly:CEILing? 1"))
        b.side("restart")
        b.errors()
    assert float(b.ask(":SUPPly:CEILing? 1")) < 3.304 and abs(b.volts("SUP1") - 3.3) < 0.01


@pytest.mark.parametrize("name,where", [("OUT1", "B 0x40"), ("SUP1", None)])
def test_a_limit_lost_before_a_restart_is_no_new_one(b, name, where):
    kind = {"OUT": ":OUTPut", "SUP": ":SUPPly"}[name[:3]]
    if where:
        b.do(":OUTPut:LIMit 1,0.1")
    else:
        b.do(":SUPPly:VOLTage 1,3")
    b.do("%s 1 ON" % kind)
    b.side("forget " + (where or monitor_of(b, "SUP1")))
    b.side("restart")
    b.side("skip 300")
    assert b.ask("%s? 1" % kind) == "TRIPPED,LOST" and 101 in [c for c, _ in b.errors()]
    assert b.volts(name) < 1


def monitor_of(b, name):
    """Its bus and address, from the generator's table."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "gen"))
    import pins
    return "%s 0x%02x" % pins.MONITOR[name][:2]


@pytest.mark.parametrize("stop", ["button", "host"])
def test_what_waits_does_not_switch_on_after_a_stop(b, stop):
    b.do(":HOST:LOST DROP"), b.do(":OUTPut 1 ON")
    if stop == "button":
        b.side("press 300")
        b.send(":OUTPut:CYCLe 1,900")               # it waits, and meanwhile everything goes off
        b.side("skip 1000")
    else:
        b.side("host off 500")                      # the cable is pulled while it waits
        b.send(":OUTPut:CYCLe 1,6000")
        b.side("skip 7000")
        b.side("host on")
    assert [c for c, _ in b.errors()] == [102, 102] and everything_is_off(b)
    b.clear()
    b.do(":OUTPut 1 ON")
    b.side("press 300")
    b.send(":CONTact:PULSe 1,900; :OUTPut 2 ON")    # what stands behind it in the line is not done at all
    b.side("skip 1000")
    assert [c for c, _ in b.errors()] == [102] and everything_is_off(b)
    b.do(":HOST:LOST HOLD")


@pytest.mark.parametrize("cmd", [":OUTPut 3 ON", ":CONTact 1 CLOSE"])
def test_a_press_too_short_to_see(b, cmd):
    """The chips were reset, the firmware does not know: the next command must not bring the old outputs back. A contact is on the outputs' chip."""
    b.do(":OUTPut 1 ON"), b.do(":OUTPut 2 ON")
    b.side("press")
    assert everything_is_off(b)
    b.send(cmd)
    assert [c for c, _ in b.errors()] in ([102, 102], [-240, 102]) and b.ask(":STOP?") == "1,BUTTON"
    assert everything_is_off(b) and b.state()["contacts"] == [0] * 8


def test_a_press_while_a_converter_answers(b):
    """Its enable goes with the expander's reset, in the middle of a byte, and the rest of that byte is ones: among them the flag for 'more than 22 V'. Found by
    the button sweep on the emulated board, at one press in 160 (second review, 2026-12-24)."""
    b.do(":SUPPly:VOLTage 1,3"), b.do(":SUPPly 1 ON")
    b.side("press status")
    b.side("skip 60")
    assert [c for c, _ in b.errors()] == [102] and b.ask(":STOP?") == "1,BUTTON" and everything_is_off(b)


def test_a_press_while_the_flash_is_written(b):
    """45 ms in which nothing else runs. The finger is gone again before the firmware can look: only the pin's own latch has seen it."""
    b.do(":OUTPut 1 ON")
    b.side("press flash")
    b.send(":HOST:LOST HOLD")
    b.side("skip 60")
    assert [c for c, _ in b.errors()] == [102] and b.ask(":STOP?") == "1,BUTTON" and everything_is_off(b)


@pytest.mark.parametrize("kind", ["glitch 2", "misread 7"])
def test_a_glitch_on_a_bus_switches_nothing_off(b, kind):
    """Two transfers refused, or every seventh read with a wrong bit: at any moment, and in the middle of a command."""
    some_on(b)
    before = {n: v > 0.5 for n, (v, _) in b.state()["outlets"].items()}
    for k in range(60):
        b.side(kind)
        b.side("skip %d" % (1 + k % 7))
        b.side(kind)
        b.do(":CONTact 1 %s" % ("CLOSE", "OPEN")[k % 2])
    b.side("misread 0")
    assert not b.errors() and {n: v > 0.5 for n, (v, _) in b.state()["outlets"].items()} == before


def test_an_expander_that_the_wire_does_not_reach(b):
    """Its reset is broken: "all off" has to do it over the bus, and never writes a high level where a line may still be driven."""
    some_on(b)
    b.do(":PORT 5 OFF")                             # so that lines of its chip are driven low
    for x in range(1, 6):
        b.side("noreset %d" % x)
    b.send(":OFF")
    said = [e for c, e in b.errors() if c == -240]                      # and says so: with no firmware these would have stayed on
    assert [x for x in range(1, 6) if any("expander X%d off" % x in e for e in said)] == [int(e.split(" expander X")[1][0]) for e in said] and len(said) >= 4
    assert everything_is_off(b) and b.state()["unlocked"] == [0] * 4
    b.side("noreset ok")


@pytest.mark.parametrize("n,cmd,other", [(2, ":SUPPly 1", ":OUTPut 3"), (1, ":PORT 1", ":SUPPly 1"), (3, ":OUTPut 3", None)])
def test_a_broken_thermistor_protects_nothing(b, n, cmd, other):
    b.do(":SUPPly:VOLTage 1,3"), b.do(cmd + " ON")
    b.side("temp %d 999" % n)
    b.side("skip 3500")
    assert everything_is_off(b) and b.ask(cmd.replace(" ", "? ")) == "TRIPPED,HOT"
    b.clear()
    assert b.fails(cmd + " ON") == -240
    if other:                                       # what it does not watch goes on
        b.do(other + " ON")
    b.side("temp %d 35" % n)
    b.side("skip 1500")
    b.do(cmd + " ON")


def test_hot_stays_off_until_it_has_cooled(b):
    b.do(":SUPPly:VOLTage 1,3"), b.do(":SUPPly 1 ON")
    b.side("temp 2 87")
    b.side("skip 1500")
    b.clear()
    b.side("temp 2 80")
    b.side("skip 1500")
    assert b.fails(":SUPPly 1 ON") == -240
    for cmd in (":OUTPut 1 ON", ":CONTact 1 CLOSE", ":QWIic:POWer 1,ON"):      # what is hot may not be known: nothing is switched on beside it
        assert b.fails(cmd) == -240
    assert everything_is_off(b) and b.state()["contacts"] == [0] * 8
    b.side("temp 2 70")
    b.side("skip 1500")
    b.do(":SUPPly 1 ON")


def test_the_pc_gone_before_a_restart(b):
    b.do(":HOST:LOST DROP"), b.do(":OUTPut 1 ON")
    b.side("host off")
    b.side("skip 2000")
    b.side("restart")
    b.side("skip 3000")
    assert b.volts("OUT1") == 12
    b.side("skip 3000")
    assert everything_is_off(b)
    b.side("host on")
    assert sorted(c for c, _ in b.errors()) == [102, 105]
    b.do(":HOST:LOST HOLD")


def test_a_supplys_current_goes_in_its_own_steps(b):
    assert b.fails(":SUPPly:CURRent 1,0.02") == -222
    b.do(":SUPPly:CURRent 1,0.14")
    assert b.ask(":SUPPly:CURRent? 1") == "0.100"   # never more than was asked for
    b.do(":SUPPly:CURRent 1,0.15")
    assert b.ask(":SUPPly:CURRent? 1") == "0.150"
    b.do(":SUPPly:CURRent 1,0.0999")
    assert b.ask(":SUPPly:CURRent? 1") == "0.050"


def test_off_empties_a_supply(b):
    high(b)
    b.do(":SUPPly 1 OFF")
    assert b.volts("SUP1") < 0.9                    # before the command has answered
    high(b)
    b.side("button down")
    b.side("skip 300")
    assert b.volts("SUP1") > 5                      # with the wire low only a resistor does it
    b.side("button up")
    b.side("skip 300")
    assert b.volts("SUP1") < 0.9 and b.state()["converting"] == [0] * 4
    b.clear()
    high(b)
    b.side("restart")
    b.do("*CLS; *RST")
    assert b.volts("SUP1") < 0.9


def test_not_onto_a_live_wire(b):
    b.do(":SUPPly:VOLTage 1,3.3")
    b.side("back SUP1 12")
    assert b.fails(":SUPPly 1 ON") == -221
    assert b.state()["converting"] == [0] * 4
    b.side("back SUP1 0")
    b.do(":SUPPly 1 ON")
    b.side("back SUP1 24")
    b.side("skip 300")
    assert [c for c, _ in b.errors()] == [-240]     # said, once
    b.side("back SUP1 0")


def test_a_markers_resistor_is_no_board(b):
    b.do(":PORT 5 ON")
    for amps in ("0.5", "1.5", "3"):
        b.do(":PORT:CC 5,%s" % amps)
        b.side("cc 5 A 5100"), b.side("cc 5 B 1000")
        assert b.ask(":PORT:ATTached? 5") == "A"
        b.side("cc 5 A 0")
        assert b.ask(":PORT:ATTached? 5") == "NONE"
        b.side("cc 5 A 5100"), b.side("cc 5 B 5100")
        assert b.ask(":PORT:ATTached? 5") == "BOTH"


def test_an_adc_that_dies_or_forgets_says_so(b):
    b.side("vin 9 12")
    assert abs(float(b.ask(":MEASure:INput? 9")) - 12) < 0.3
    b.side("dead ADC 2")
    assert b.fails(":MEASure:INput? 9") == -240     # and not 0.0000
    assert b.fails(":CALibrate:INput 9,0") == -221
    b.side("dead ok")
    assert abs(float(b.ask(":MEASure:INput? 9")) - 12) < 0.3
    b.side("adcreset 2")                            # it runs four times as fast now, and says so: set up again, and read again
    assert abs(float(b.ask(":MEASure:INput? 9")) - 12) < 0.3 and b.state()["adc"] == [0xff96, 0xff96]
    b.side("torn 1")
    assert abs(float(b.ask(":MEASure:INput? 9")) - 12) < 0.3
    b.side("torn 40")
    assert b.fails(":MEASure:INput? 9") == -240
    b.side("torn 0")
    for n in (1, 2):                                # whole frames, and old readings in them
        b.side("stale %d" % n)
        assert b.fails(":MEASure:INput? 9") == -240
        b.side("stale ok")
        assert abs(float(b.ask(":MEASure:INput? 9")) - 12) < 0.3


def test_every_short_form_is_one_command(b):
    names = b.ask(":LST?").split(",")
    short = [re.sub("[a-z]", "", n) for n in names]
    assert len(set(short)) == len(short), sorted(n for n in names if short.count(re.sub("[a-z]", "", n)) > 1)
    assert b.ask(":OUTP? 1") == "OFF" and b.ask(":OUTPUTS?") == "8"


# ---- its second look (2026-12-23): what the answers to the first had left, and more

def test_a_stop_holds_until_it_is_named(b):
    """A line that was sent before the button was pressed is no decision to go on. Neither is *RST, with which every program begins."""
    b.do(":OUTPut 1 ON")
    b.side("press 300")
    b.send(":OUTPut:CYCLe 1,700; :OUTPut 3 ON")
    b.send(":OUTPut 2 ON")
    b.send("*RST; :CONTact 1 CLOSE")
    b.send(":STOP:CLEar 0; :OUTPut 2 ON")
    b.side("skip 1500")
    codes = [c for c, _ in b.errors()]
    assert set(codes) == {102, -221} and everything_is_off(b) and b.state()["contacts"] == [0] * 8
    assert b.ask(":STOP?") == "1,BUTTON"
    b.do(":STOP:CLEar 1")
    assert b.ask(":STOP?") == "1,NONE"
    b.do(":OUTPut 2 ON")
    b.do(":OFF"), b.do(":OUTPut 2 ON")              # an "off" that was asked for holds nothing
    b.side("button down")
    b.side("skip 50")
    b.errors()
    assert b.fails(":STOP:CLEar 2") == 102          # not while it is pressed
    b.side("button up")


@pytest.mark.parametrize("cmd", [":OUTPut 3 ON", ":CONTact 1 CLOSE"])
def test_an_expander_that_was_reset_by_itself(b, cmd):
    """Its supply blinked, and the wire did not move: the next command must not give the chip its old lines back."""
    b.do(":OUTPut 1 ON"), b.do(":OUTPut 2 ON")
    b.side("dropin 3")
    b.send(cmd)
    assert {c for c, _ in b.errors()} <= {-240, 102} and everything_is_off(b)


def test_an_expander_reset_between_two_writes(b):
    """Its output latches are high after a reset: an "off" that drove its line low would switch it on."""
    b.side("dropat 3")
    b.do(":OUTPut 1 OFF")                           # it was never on: the first time its line is written at all
    assert not b.fed("OUT1") and b.volts("OUT1") == 0
    b.do(":OUTPut 1 ON"), b.do(":OUTPut 2 ON")
    b.side("dropat 3")
    b.do(":OUTPut 1 OFF")
    assert not b.fed("OUT1")


def test_a_converter_is_known_only_by_what_it_reads_back(b):
    b.do(":SUPPly:CEILing 1,20"), b.do(":SUPPly:CURRent 1,3"), b.do(":SUPPly:VOLTage 1,5"), b.do(":SUPPly 1 ON")
    b.side("unsaid 6")                              # the write arrives, and every answer is lost
    b.do(":SUPPly:VOLTage 1,20")
    b.side("unsaid 0")
    assert b.fails(":SUPPly:CURRent 1,5") == 103    # 100 W, whatever the bus says
    b.side("mute B 0x74 0")                         # and one that can be told and not asked
    assert b.fails(":SUPPly:VOLTage 1,5") == 101
    assert b.ask(":SUPPly? 1") == "TRIPPED,LOST" and b.state()["converting"] == [0] * 4
    b.side("mute ok")


def test_a_silent_converter_is_lost_whoever_notices(b):
    """The command that asks it, or the look round that the firmware takes by itself: the reason is the same. A supply has no electronic fuse to blame."""
    for wait in (0, 60):
        b.do(":SUPPly:VOLTage 1,5"), b.do(":SUPPly 1 ON")
        b.side("skip 30")
        b.side("mute B 0x74 0"), b.side("skip %d" % wait)
        b.send(":SUPPly:VOLTage 1,5")
        assert b.ask(":SUPPly? 1") == "TRIPPED,LOST" and b.state()["converting"] == [0] * 4
        b.side("mute ok"), b.errors()


@pytest.mark.parametrize("volts,times", [(20, 1), (20, 2), (20, 20), (5, 1)])
def test_a_wrong_bit_at_a_restart(b, volts, times):
    """One bit in the converter's answer makes 9.7 V of 20: with 5 A that would be 95 W. And 14 V of 5, which would be a ceiling nobody set."""
    high(b, volts=volts)
    b.side("wrong B 0x74 1 2 %d" % times)
    b.side("restart")
    b.side("skip 100")
    assert b.ask(":SUPPly? 1") == "TRIPPED,LOST" and b.state()["converting"] == [0] * 4
    assert any("SUP1" in e and "after a restart" in e for _, e in b.errors())       # seen by the restart itself, and not by a look round afterwards


def test_a_supply_whose_monitor_does_not_say(b):
    b.do(":SUPPly:VOLTage 1,3.3")
    bus, addr = monitor_of(b, "SUP1").split()
    b.side("back SUP1 12")
    for reg in (1, 2):
        b.side("mute %s %s %d" % (bus, addr, reg))
        assert b.fails(":SUPPly 1 ON") == -240 and b.state()["converting"] == [0] * 4
    b.side("mute ok")
    b.side("back SUP1 0")
    b.do(":SUPPly 1 ON")
    b.side("back SUP1 3.3")
    assert b.fails(":SUPPly 1 OFF") == -221         # off, and something stands on it
    assert b.ask(":SUPPly? 1") == "OFF" and b.state()["converting"] == [0] * 4
    b.side("skip 100")
    assert b.state()["lights"][9] == 0x081400       # and its light says so
    b.side("back SUP1 0")


def twenty_on_usb5(b):
    high(b)
    b.do(":PORT:SOURce 5,SUPPly"), b.do(":PORT:UNLock 5,ON"), b.do(":PORT 5 ON")
    b.side("skip 200")
    assert abs(b.volts("USB5") - 20) < 0.1


def test_a_jack_is_safe_before_it_is_used_again(b):
    twenty_on_usb5(b)
    b.do(":PORT 5 OFF")
    assert b.volts("USB5") < 5.6                    # before the command has answered
    b.side("back USB5 12")
    b.side("skip 3")                                # what its monitor says is up to 2.3 ms old
    b.do(":PORT:SOURce 5,RAIL")
    assert b.fails(":PORT 5 ON") == 104 and not b.fed("USB5")
    assert b.fails(":PORT 5 OFF") == -221
    b.side("back USB5 0")
    b.do(":PORT 5 ON")


def test_a_board_pulled_out_of_an_unlocked_port(b):
    b.side("cc 5 B 5100")
    twenty_on_usb5(b)
    b.side("cc 5 B 0")
    b.side("skip 150")
    assert not b.fed("USB5") and b.ask(":PORT? 5") == "TRIPPED,UNPLUGGED" and b.ask(":PORT:UNLock? 5") == "OFF"
    b.errors()
    b.do(":SUPPly 1 OFF")
    twenty_on_usb5(b)                               # one that never showed a resistor is not missed
    b.side("skip 1000")
    assert b.fed("USB5")


def test_a_port_on_a_supply_stays_within_what_its_fuse_can_do(b):
    b.do(":SUPPly:VOLTage 1,5"), b.do(":SUPPly:CEILing 1,6"), b.do(":SUPPly 1 ON"), b.do(":PORT:SOURce 5,SUPPly"), b.do(":PORT 5 ON")
    assert b.fails(":SUPPly:VOLTage 1,1") == -221
    assert b.fails(":SUPPly:VOLTage 1,5.5") == 104
    assert b.fails(":SUPPly:VOLTage 1,5.3") == 104      # 5.25 V at the most: the lock opens from 5.52 V and closes again only under 5.02 to 5.37
    b.do(":SUPPly:VOLTage 1,5.25"), b.do(":PORT 5 OFF"), b.do(":PORT 5 ON")
    b.side("skip 100")
    assert abs(b.volts("USB5") - 5.25) < 0.03


@pytest.mark.parametrize("offer,side", [("3", ""), ("1.5", ""), ("0.5", ""), ("3", ",A"), ("1.5", ",B")])
def test_what_a_port_offers_survives_a_restart(b, offer, side):
    b.side("cc 5 A 5100"), b.side("cc 5 B 1000")
    b.do(":PORT:CC 5,%s%s" % (offer, side)), b.do(":PORT 5 ON")
    b.side("restart")
    assert [c for c, _ in b.errors()] == [105]
    assert b.ask(":PORT:CC? 5") == "%.1f%s" % (float(offer), side)
    if not side:
        assert b.ask(":PORT:ATTached? 5") == "A"


def test_heat_opens_the_contacts_too(b):
    b.do(":CONTact 1 CLOSE"), b.do(":QWIic:POWer 1,ON")
    b.side("temp 3 100")
    b.side("skip 1500")
    assert b.state()["contacts"] == [0] * 8 and b.ask(":QWIic:POWer? 1") == "OFF" and b.ask(":STOP?") == "1,HOT"


def test_the_lock_tests_itself(b):
    b.do(":SUPPly:VOLTage 1,3"), b.do(":PORT:CC 5,1.5")
    for n in range(5, 9):
        assert abs(float(b.ask(":PORT:LOCK:TEST? %d" % n)) - 5.70) < 0.03
    assert everything_is_off(b) and b.ask(":SUPPly:VOLTage? 1") == "3.000" and b.ask(":PORT:CC? 5") == "1.5"
    b.side("nolock 7")
    assert b.fails(":PORT:LOCK:TEST? 7") == -240
    b.side("nolock ok")
    b.side("cc 6 A 5100")
    assert b.fails(":PORT:LOCK:TEST? 6") == -221    # not into somebody's board
    b.do(":PORT 5 ON")
    assert b.fails(":PORT:LOCK:TEST? 5") == -221 and b.fails(":PORT:LOCK:TEST? 1") == -221
    b.side("skip 100")
    assert b.volts("USB5") > 5


@pytest.mark.parametrize("name", ["USB1", "USB5", "OUT1"])
def test_a_short_circuit_latches(b, name):
    """The fuse conducts again at its own limit 30 us after a short: the monitor's limit is lower, and latches."""
    head = {"USB": ":PORT", "OUT": ":OUTPut"}[name[:3]]
    b.do("%s:LIMit %s,%s" % (head, name[3:], {"USB1": 2, "USB5": 3.3, "OUT1": 3.5}[name])), b.do("%s %s ON" % (head, name[3:]))
    b.side("skip 100")
    b.side("load %s 0.05" % name)
    b.side("skip 100")
    b.side("load %s 0" % name)
    b.side("skip 100")
    assert not b.fed(name) and b.ask("%s? %s" % (head, name[3:])).startswith("TRIPPED")


# ---- inputs and the rest

def test_inputs(b):
    for n in range(1, 17):
        b.side("vin %d %g" % (n, n - 8.5))
    v = num(b.ask(":MEASure:INput?"))
    assert len(v) == 16 and all(abs(x - (n - 8.5)) < 0.25 for n, x in enumerate(v, 1)), v
    b.side("vin 4 40")
    assert b.fails(":MEASure:INput? 4") == -222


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


def test_a_hub_wakes_with_its_ports_apart(b):
    b.do(":PORT 2 ON"), b.do(":PORT 6 ON")
    b.side("skip 100")
    assert b.state()["data"][1] == 1 and b.state()["data"][5] == 1
    b.do(":HUB:RESet A"), b.do(":HUB:RESet C")
    s = b.state()
    assert s["strapped"] == [0, 0]                  # it reads D+ and D- as straps when it wakes: a board holding both high would lose its port
    assert s["data"][1] == 1 and s["data"][5] == 1 and s["hubs"] == [1, 1]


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
    assert not b.fed("USB1")


# ---- what the finer model of the board showed (its converters keep two readings, and its all-off wire takes a millisecond to rise)

def test_a_voltage_that_changed_is_read_at_once(b):
    """The converters keep the two oldest readings that nobody fetched, and the first after a start is not settled: one reading asked for must be neither."""
    for v in (24, -5, 10):
        b.side("vin 3 %g" % v)
        assert abs(float(b.ask(":MEASure:INput? 3,1")) - v) < 0.03 * abs(v)
        b.side("skip 300")


def test_a_stop_blames_no_chip(b):
    """While the wire is still rising the expanders are in reset and do not answer; that is no fault of theirs."""
    for _ in range(4):
        some_on(b)
        b.side("press")
        b.side("skip 30")
        assert [c for c, _ in b.errors()] == [102] and b.ask(":STOP?").endswith("BUTTON")
        b.clear()
    some_on(b)
    b.do(":OFF")


# ---- a second way in, and a PC that hangs (second review, 2026-12-24: findings 18 and 9)

def test_the_debug_uart_takes_the_same_commands(b):
    assert b.uart_ask("*IDN?") == b.ask("*IDN?")
    b.uart_send(":PORT 2 ON")
    assert b.uart_ask(":PORT? 2") == "ON" and b.ask(":PORT? 2") == "ON" and b.fed("USB2")
    b.uart_send(":PORT 9 ON")                       # the errors of both are in the one queue
    assert b.uart_ask(":SYSTem:ERRor:COUNt?") == "1" and [c for c, _ in b.errors()] == [-222]
    assert b.uart_ask(":SYSTem:ERRor?").startswith("0,")


def test_an_answer_goes_to_who_asked(b):
    """The PC is in the middle of a line when the debug UART sends a whole one: each line stays its own, and each answer goes back where its question came from."""
    b.send(":PORTS", end="")
    b.side("skip 20")
    assert b.uart_ask(":SUPPLIES?") == "4"
    b.send("?")
    assert b.line() == "8"
    b.uart_send(":OUTPUTS", end="")                 # and the other way round
    b.side("skip 20")
    assert b.ask("*OPC?") == "1"
    b.uart_send("?")
    assert b.uart_line() == "8"
    assert b.ask("*OPC?") == "1" and b.uart_ask("*OPC?") == "1"     # and nothing else has come to either


def test_a_damaged_line_on_the_debug_uart_is_not_done(b):
    """Nothing holds a UART's sender back, and a wire can be touched: a line with a character lost or damaged is not done, and the queue says so."""
    assert b.uart_ask("*OPC?") == "1"
    b.uart_send(":OUTPut 1", end="")
    b.side("skip 20")
    b.side("uart damage")
    b.uart_send(" ON")
    b.side("skip 60")
    assert not b.fed("OUT1") and [c for c, _ in b.errors()] == [-360]
    b.uart_send(":OUTPut 2 ON")                     # the next line is whole
    b.side("skip 60")
    assert b.fed("OUT2") and not b.errors()
    b.side("uart damage")                           # a plug going in: no line is on its way, and none is to be lost to it
    b.side("skip 1200")
    assert [c for c, _ in b.errors()] == [-360]
    b.uart_send(":OUTPut 3 ON")
    b.side("skip 60")
    assert b.fed("OUT3") and not b.errors()


def test_a_pc_that_hangs(b):
    """It keeps its 5 V on the cable, so :HOST:LOST never acts. With :HOST:WATCH n, n seconds without a line switch everything off; a line from the debug
    UART counts as well. With nothing on it does nothing."""
    assert b.ask(":HOST:WATCH?") == "0"
    b.do(":HOST:WATCH 8"), b.do(":OUTPut 1 ON"), b.do(":CONTact 2 CLOSE")
    b.side("skip 4000")
    assert b.uart_ask(":OUTPut? 1") == "ON"         # a line: it counts from here
    b.side("skip 5000")
    assert b.volts("OUT1") == 12
    b.side("skip 4000")
    assert everything_is_off(b) and b.state()["contacts"] == [0] * 8
    e = b.errors()
    assert [c for c, _ in e] == [102] and "no command for 8 s" in e[0][1]
    assert b.ask(":STOP?") == "1,HOST" and b.fails(":OUTPut 1 ON") == 102
    b.clear()
    b.side("skip 9000")                             # a unit left alone over night has no stop to clear in the morning
    assert b.ask(":STOP?") == "1,NONE" and not b.errors()
    b.do(":HOST:WATCH 0")


def test_a_contact_alone_is_something_on(b):
    b.do(":HOST:WATCH 8"), b.do(":CONTact 2 CLOSE")
    b.side("skip 9000")
    assert b.state()["contacts"] == [0] * 8 and b.ask(":STOP?") == "1,HOST"
    b.errors()
    b.do(":HOST:WATCH 0")


def test_the_watch_waits_for_a_command_that_takes_long(b):
    """It counts from the end of the last line: a cycle of six seconds is not a PC that has gone."""
    b.do(":HOST:WATCH 4"), b.do(":OUTPut 1 ON"), b.do(":OUTPut 2 ON")
    assert b.ask(":OUTPut:CYCLe 1,6000; *OPC?") == "1"
    b.side("skip 60")
    assert b.volts("OUT1") == 12 and b.volts("OUT2") == 12 and not b.errors() and b.ask(":STOP?") == "0,NONE"
    b.do(":HOST:WATCH 0")


def test_the_watch_goes_on_after_a_restart(b):
    b.do(":HOST:WATCH 8"), b.do(":OUTPut 1 ON")
    b.side("skip 60")
    b.side("restart")
    b.side("skip 100")
    assert [c for c, _ in b.errors()] == [105] and b.ask(":HOST:WATCH?") == "8" and b.volts("OUT1") == 12
    b.side("skip 9000")
    assert everything_is_off(b) and b.ask(":STOP?") == "1,HOST"
    b.errors()
    b.do(":HOST:WATCH 0")


def test_the_watch_is_kept(b):
    assert b.fails(":HOST:WATCH 3601") == -222 and b.fails(":HOST:WATCH soon") == -222 and b.fails(":HOST:WATCH -1") == -222
    b.do(":HOST:WATCH 600"), b.do(":CALibrate:CLEar"), b.do(":CALibrate:SAVE")
    b.side("restart")
    assert b.ask(":HOST:WATCH?") == "600"
    n = b.state()["flash_writes"]
    b.do(":HOST:WATCH 600")                         # the same again: a program that sets it at every start writes nothing
    assert b.state()["flash_writes"] == n
    b.do(":HOST:WATCH 0")
    assert b.state()["flash_writes"] == n + 1
