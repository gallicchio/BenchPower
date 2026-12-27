"""The bench's table of tests: what is connected, what must come out, and from which parts that number follows.

One table for everything: bringup/run.py carries it out on a board or on the simulated one, test_bringup.py plants faults and asks that the right step
finds them, and `python3 bringup/run.py --write` makes bringup/BRINGUP.md of it.

A step is a function of (b, bench, r): b the board's serial line, bench the hands (a person, or the simulator's side channel), r the results.
r.near(what, value, wanted, tolerance), r.inside(what, value, low, high), r.true(what, fact). Limits: the monitors are INA226 (0.1 % and 10 uV of offset) on
1 % shunts, so 1.5 % and an offset; the voltages are the design's own spread (docs/DESIGN_NUMBERS.md).
"""
import time

USB, OUT, SUP = ["USB%d" % n for n in range(1, 9)], ["OUT%d" % n for n in range(1, 9)], ["SUP%d" % n for n in range(1, 5)]
WORD = {"USB": ":PORT", "OUT": ":OUTPut", "SUP": ":SUPPly"}
OHMS = 10.0                     # the load: a 10 ohm, 50 W resistor on a barrel plug, and one of 10 W on a USB-A and on a USB-C plug
NOTHING = 0.004                 # A: an INA226's offset on a 10 mohm shunt is 1 mA; the 100 k of a data switch and the light are before the shunt
STEPS = []


def step(title, connect, why, meter=False, stop=False):
    """stop: at the first thing that is wrong, not at the step's end: for steps that load, short or raise a voltage."""
    def add(f):
        STEPS.append(dict(name=f.__name__, title=title, connect=connect, why=why, meter=meter, stop=stop, run=f))
        return f
    return add


def cmd(name, word=""):
    return WORD[name[:3]] + word, int(name[3:])


def on(b, name):
    b.do("%s %d ON" % cmd(name))


def off(b, name):
    b.do("%s %d OFF" % cmd(name))


def state(b, name):
    return b.ask("%s? %d" % cmd(name))


def measure(b, name):
    return [float(x) for x in b.ask(":MEASure? %s" % name).split(",")]


def table(b):
    f = b.ask(":MEASure:ALL?").split(",")
    return {f[i]: (float(f[i + 1]), float(f[i + 2])) for i in range(0, len(f) - 2, 3)}


def nominal(name, sup=3.3):
    return {"USB": (5.10, 0.13), "OUT": (12.0, 0.7), "SUP": (sup, 0.02 * sup + 0.02)}[name[:3]]


def fresh(b):
    b.do("*RST")
    for n in range(1, 5):
        b.do(":SUPPly:VOLTage %d,3.3; :SUPPly:CURRent %d,1" % (n, n))


# ---- by hand, before anything is trusted

@step("Cold, with a meter", "Nothing connected at all. A meter on ohms.", "A solder bridge on a rail is found here for nothing, and with power for the price of a board. The lowest values are estimates: a bridge is under 5 ohm, chips are far over them. The cans take a while to fill from a meter.", meter=True)
def cold(b, bench, r):
    r.inside("ohms from the input's + to its -, red lead on + (the input's MOSFETs are off: this sees nothing behind them)", bench.read("ohms, XT60 + to -"), 1e3, 1e9)
    for rail, where, least in (("12 V, behind the input's MOSFETs", "the + of the can C205", 200), ("5 V", "the + of the can C243", 200), ("5 V before its shunt", "the west end of C238", 200),
                               ("3.3 V", "the east end of C262", 40), ("the controller's core", "the coil beside U300", 15), ("probe 1's core", "the coil beside U350", 15), ("probe 2's core", "the coil beside U400", 15)):
        r.inside("ohms, red on %s (%s), black on a shell, after 30 s" % (where, rail), bench.read("ohms, %s: %s" % (rail, where)), least, 1e9)
    r.inside("ohms from the 5 V side of a USB-A socket's shell to its pin 1", bench.read("ohms, USB1 pin 1 to its shell"), 1e3, 1e9)
    r.inside("ohms from the PC's USB-C shell to any other socket's shell", bench.read("ohms, PC socket's shell to USB1's shell"), 5e6, 1e12)


@step("First power", "The bench supply on the XT60: 12.0 V, limited to 1.5 A (it fills the board with 0.2 A for a quarter of a second, then the converters start; a much lower limit makes it start over and over). No USB cable, nothing on any output.",
      "A blank controller, so only resistors hold the outputs off. Everything on 3.3 V takes 1.42 A at the very most with every port "
      "busy (docs/DESIGN_NUMBERS.md), 0.45 A of 12 V; with nothing running it must be less.", meter=True)
def first_power(b, bench, r):
    r.inside("A from the bench supply", bench.read("A, bench supply"), 0.03, 0.40)
    for name, limit in (("OUT1", 0.3), ("OUT8", 0.3), ("SUP1", 0.3), ("SUP4", 0.3), ("USB1", 0.3), ("USB5", 0.3)):
        r.inside("V at %s, everything off" % name, abs(bench.read("V, %s" % name)), 0, limit)


@step("The rails, by a meter", "The same. The meter's black lead on a USB shell.", "Before the controller gets a program: its own ADC cannot say whether 3.3 V is right, because that is its reference.", meter=True)
def rails(b, bench, r):
    r.near("V, 12 V rail, at the + of the can C205", bench.read("V, the + of C205"), 12.0, 0.3)
    r.near("V, 5 V rail, at the + of the can C243", bench.read("V, the + of C243"), 5.10, 0.10)
    r.near("V, 3.3 V rail, at the east end of C262", bench.read("V, the east end of C262"), 3.33, 0.10)
    for who in ("the controller, U300", "probe 1, U350", "probe 2, U400"):
        r.near("V, the core of %s, at its coil's far end" % who, bench.read("V, the core of " + who), 1.10, 0.05)


# ---- by itself, with the firmware in

@step("Who it is, and its own rails", "The PC's USB cable, into a port of the PC itself and not of another hub; the firmware loaded (picotool, or the BOOT button held while RUN is pressed).",
      "*TST? asks every chip on both I2C buses for its address, both ADCs for their identity and the rails for their voltage. "
      "If the PC sees no hub at all (`lsusb`: 0424:2514 four times): with the cable in and 12 V on, pin 14 of the isolator U100 (HOST_PRESENT) must be at 3.3 V; "
      "if it is not, 10 k from pin 14 to pin 18, and look at its crystal Y100 (24 MHz on pin 6, with a 10x probe; it should be within 150 ppm, and 10 pF in place of C103 and C104 slows it). "
      "The controller can be loaded without any of that, through the three-pin socket J300.")
def itself(b, bench, r):
    who = b.ask("*IDN?")
    r.true("*IDN? answers as a BenchPower: " + who, who.startswith("Gallicchio,BenchPower,"))
    r.near("*TST?, the number of things wrong", float(b.ask("*TST?")), 0, 0)
    v, i, _ = measure(b, "INPUT")
    r.near("V at the input, by its monitor", v, 12.0, 0.6)
    r.inside("A into the unit, everything off", i, 0.03, 0.6)
    r.near("V of the 5 V rail", measure(b, "RAIL5")[0], 5.10, 0.13)
    for name, c in zip(("5 V converter", "supplies", "input", "air"), b.ask(":MEASure:TEMPerature?").split(",")):
        r.inside("C, " + name, float(c), 10, 60)


@step("Everything off is off", "The same.", "What the expanders' reset must give, and what a fuse leaks: under 0.1 V into the monitor's own resistance.")
def all_off(b, bench, r):
    b.do(":OFF")
    time.sleep(0.05); bench.wait(0.5)
    for name, (v, i) in table(b).items():
        if name in USB + OUT + SUP:
            r.true("%s: %.3f V, %.4f A" % (name, v, i), abs(v) < 0.3 and abs(i) < NOTHING)


@step("Each outlet alone", "The same: nothing on any outlet.", "One outlet on, and only that one: a crossed enable, monitor or address shows as a voltage somewhere else.")
def each_alone(b, bench, r):
    fresh(b)
    for name in USB + OUT + SUP:
        on(b, name); bench.wait(0.15)
        t = table(b)
        v, tol = nominal(name)
        r.near("V at " + name, t[name][0], v, tol)
        r.true("A at %s with nothing on it: %.4f" % (name, t[name][1]), abs(t[name][1]) < 2 * NOTHING)
        others = [n for n in USB + OUT + SUP if n != name and t[n][0] > 0.4]
        r.true("nothing else is on: " + (" ".join(others) or "none"), not others)
        off(b, name); bench.wait(0.6)
        left = measure(b, name)[0]
        r.inside("V at %s 0.6 s after (its capacitors empty through 4.7 k)" % name, abs(left), 0, 0.5)


@step("Each outlet with a load", "The 10 ohm load, moved from outlet to outlet: every light is white where it is wanted next. No key to press.",
      "The current is the voltage over 10 ohm. With the limit set below it, the outlet must go off by itself, by its monitor and not by the firmware.", stop=True)
def each_loaded(b, bench, r):
    fresh(b)
    for name in USB + OUT + SUP:
        b.do(":LIGHt:FIND " + name)
        word, n = cmd(name)
        if name in SUP:
            b.do(":SUPPly:VOLTage %d,5" % n)
        else:
            b.do("%s:LIMit %d,1.9" % (word, n))
        on(b, name)
        bench.load(name, OHMS)
        bench.wait(0.2)
        v, i, w = measure(b, name)
        v0, tol = nominal(name, 5.0)
        r.near("V at %s, loaded" % name, v, v0, tol + 0.08)
        r.near("A at " + name, i, v / OHMS, 0.03 * v / OHMS + 0.005 if bench.exact else 0.08 * v / OHMS)
        if name not in SUP:
            b.send("%s:LIMit %d,%.3f" % (word, n, 0.6 * i)); bench.wait(0.1)
            r.true("%s goes off over its limit: %s" % (name, state(b, name)), state(b, name) == "TRIPPED,LIMIT")
            b.errors()
        else:
            # The converter's own limit is good to 2 mV on 10 mohm, 0.2 A (SLVSF01B 6.5), and its monitor switches it off at 1.2 times the limit and 50 mA: only from
            # about 1 A on must a good board hold the current. So 1 A of the 1.5 A that 15 V would give; and what it does at 0.3 A is written down, not judged.
            b.do(":SUPPly:CURRent %d,0.3" % n); bench.wait(0.3)
            v, i, _ = measure(b, name)
            r.true("for the record, %s set to 0.3 A: %.3f A, %.2f V, %s, %s" % (name, i, v, b.ask(":SUPPly:MODE? %d" % n), state(b, name)), True)
            b.errors(); off(b, name)
            b.do(":SUPPly:CEILing %d,15" % n); b.do(":SUPPly:VOLTage %d,15" % n); b.do(":SUPPly:CURRent %d,1" % n)
            on(b, name); bench.wait(0.3)
            v, i, _ = measure(b, name)
            mode = b.ask(":SUPPly:MODE? %d" % n)
            r.true("%s holds its current: %.3f A of 1.0, %.2f V of 15, %s" % (name, i, v, mode), mode == "CURRENT" and 0.75 < i < 1.25 and v < 13.5)
            off(b, name)
            b.do(":SUPPly:VOLTage %d,5" % n); b.do(":SUPPly:CEILing %d,5.3" % n)
        bench.load(name, 0)
    b.do(":LIGHt:FIND NONE")


@step("A short circuit", "A plug with its two wires joined: on USB1, USB5, OUT1 and OUT8 in turn.",
      "The electronic fuse opens in microseconds (it trips at twice its limit); the rail must not dip enough to disturb the neighbour.", stop=True)
def short(b, bench, r):
    fresh(b)
    for name, neighbour in (("USB1", "USB2"), ("USB5", "USB6"), ("OUT1", "OUT2"), ("OUT8", "OUT7")):
        b.do(":LIGHt:FIND " + name)
        on(b, neighbour); on(b, name)
        bench.load(name, 0.05); bench.wait(0.2)
        r.true("%s goes off: %s" % (name, state(b, name)), state(b, name).startswith("TRIPPED"))
        r.true("%s stays on" % neighbour, state(b, neighbour) == "ON")
        b.errors(); bench.load(name, 0); off(b, neighbour)
    b.do(":LIGHt:FIND NONE")


@step("USB-C: which way round, and what is offered", "A USB-C cable with a board or a 5.1 k plug on USB5 to USB8, each way round.",
      "5.1 k to ground on one CC wire, against the pull-ups of the offer: 0.41, 0.98 and 1.72 V at the board; the other wire stands higher, at 2.4 to 3.1 V. A wire that offers nothing lies at ground.")
def usb_c(b, bench, r):
    fresh(b)
    for name in USB[4:]:
        n = int(name[3:])
        b.do(":LIGHt:FIND " + name)
        on(b, name)                                                          # the levels are only read while the port offers something
        r.true("%s, nothing there: %s" % (name, b.ask(":PORT:ATTached? %d" % n)), b.ask(":PORT:ATTached? %d" % n) == "NONE")
        for side in "AB":
            bench.cc(n, side, 5100); bench.wait(0.05)
            got = b.ask(":PORT:ATTached? %d" % n)
            r.true("%s, plugged with CC on %s: %s" % (name, side, got), got == side)
            for amps, low, high, free in ((1.5, 0.85, 1.04, 2.92), (3, 1.55, 1.81, 3.12), (0.5, 0.34, 0.43, 2.39)):          # docs/DESIGN_NUMBERS.md, "CC with 100k to ground"
                b.do(":PORT:CC %d,%g" % (n, amps)); bench.wait(0.05)
                cc = [float(x) for x in b.ask(":PORT:LEVels? %d" % n).split(",")][2:]
                r.inside("V on CC %s of %s, %g A offered" % (side, name, amps), cc["AB".index(side)], low - 0.02, high + 0.02)
                r.near("V on its other CC wire", cc["BA".index(side)], free, 0.05 * free)
                r.true("and the plug is seen: " + b.ask(":PORT:ATTached? %d" % n), b.ask(":PORT:ATTached? %d" % n) == side)
            for one in "AB":
                b.do(":PORT:CC %d,1.5,%s" % (n, one)); bench.wait(0.05)
                cc = [float(x) for x in b.ask(":PORT:LEVels? %d" % n).split(",")][2:]
                r.near("V on CC %s of %s, 1.5 A offered on it alone" % (one, name), cc["AB".index(one)], 0.95 if one == side else 2.92, 0.15)
                r.inside("V on the wire that offers nothing", cc["BA".index(one)], -0.05, 0.1)
            b.do(":PORT:CC %d,0.5" % n)
            bench.cc(n, side, 0)
    b.do(":LIGHt:FIND NONE")


@step("A supply on a USB-C port, and its lock", "Nothing on USB5 to USB8, or on the supplies' jacks.",
      "Above 5.25 V the port refuses; unlocked it follows its supply; and off, it is locked again. Then what the fuse's sheet does not say: its lock closes again only under 5.0 to "
      "5.4 V. If it remembers the 9 V while the port is off, the port trips on 5.2 V (`FUSE`). Either is good; write down which. Under 5.0 V it must come back.", stop=True)
def supply_to_port(b, bench, r):
    for n in range(5, 9):
        fresh(b)
        s = n - 4
        b.do(":SUPPly:VOLTage %d,5; :SUPPly %d ON; :PORT:SOURce %d,SUPPly; :PORT %d ON" % (s, s, n, n)); bench.wait(0.2)
        r.near("V at USB%d from SUP%d" % (n, s), measure(b, "USB%d" % n)[0], 5.0, 0.15)
        b.do(":PORT %d OFF; :SUPPly %d OFF; :SUPPly:CEILing %d,9; :SUPPly:VOLTage %d,9; :SUPPly %d ON" % (n, s, s, s, s))
        r.near("USB%d refuses 9 V: error" % n, b.fails(":PORT %d ON" % n), 104, 0)
        b.do(":PORT:UNLock %d,ON; :PORT %d ON" % (n, n)); bench.wait(0.2)
        r.near("V at USB%d, unlocked" % n, measure(b, "USB%d" % n)[0], 9.0, 0.25)
        b.do(":PORT %d OFF" % n)
        r.near("USB%d is locked again: error" % n, b.fails(":PORT %d ON" % n), 104, 0)
        b.do(":SUPPly:VOLTage %d,5.2" % s); bench.wait(5)                  # with nothing but its resistor to empty it
        b.do(":PORT %d ON" % n); bench.wait(0.3)
        v = measure(b, "USB%d" % n)[0]
        r.true("V at USB%d, locked, from 5.2 V that stood at 9 V before: %.3g, so its lock %s" % (n, v, "forgets while the port is off" if v > 2.5 else "remembers, as the manual says it may"),
               abs(v - 5.2) <= 0.15 or abs(v) <= 0.3)
        b.errors()                                                         # a lock that remembers has tripped the port: FUSE
        b.do(":SUPPly:VOLTage %d,4.9" % s); bench.wait(5)
        b.do(":PORT %d ON" % n); bench.wait(0.3)
        r.near("V at USB%d, the supply under 5.0 V" % n, measure(b, "USB%d" % n)[0], 4.9, 0.15)
        b.do(":SUPPly:VOLTage %d,5.2" % s); bench.wait(1)
        r.near("V at USB%d, and at 5.2 V again" % n, measure(b, "USB%d" % n)[0], 5.2, 0.15)
        b.do("*RST")


@step("A board pulled out at 9 V", "The USB-C cable with its 5.1 k plug, or a board that bears 9 V, into each of USB5 to USB8, and out again.",
      "An unlocked port must not leave its voltage on an open socket: the firmware looks at the CC wires fifty times a second and switches off when the board has gone.", stop=True)
def pulled_out(b, bench, r):
    for n in range(5, 9):
        fresh(b)
        s, name = n - 4, "USB%d" % n
        b.do(":LIGHt:FIND " + name)
        b.do(":SUPPly:CEILing %d,9; :SUPPly:VOLTage %d,9; :SUPPly %d ON; :PORT:SOURce %d,SUPPly; :PORT:UNLock %d,ON; :PORT %d ON" % (s, s, s, n, n, n))
        bench.cc(n, "A", 5100); bench.wait(0.3)
        r.true("%s sees the board: %s" % (name, b.ask(":PORT:ATTached? %d" % n)), b.ask(":PORT:ATTached? %d" % n) == "A")
        r.near("V at " + name, measure(b, name)[0], 9.0, 0.25)
        bench.cc(n, "A", 0); bench.wait(0.5)
        r.true("%s went off when it was pulled out: %s" % (name, state(b, name)), state(b, name) == "TRIPPED,UNPLUGGED")
        r.inside("V left on it", abs(measure(b, name)[0]), 0, 0.5)
        r.true("and is locked again: " + b.ask(":PORT:UNLock? %d" % n), b.ask(":PORT:UNLock? %d" % n) == "OFF")
        b.errors()
    b.do("*RST; :LIGHt:FIND NONE")


@step("The lock itself", "Nothing on USB5 to USB8, or on the supplies' jacks.",
      "The firmware refuses before the comparator is ever asked. Here it raises a port's own supply past the lock, 20 mV at a time, until the port's fuse opens by itself: 5.52 to 5.89 V by its resistors, and a step.")
def lock(b, bench, r):
    fresh(b)
    for n in range(5, 9):
        r.inside("V at which USB%d's lock opened" % n, float(b.ask(":PORT:LOCK:TEST? %d" % n)), 5.50, 5.93)
        r.true("USB%d is off after it: %s" % (n, state(b, "USB%d" % n)), state(b, "USB%d" % n) == "OFF")
        b.errors()


@step("The voltage inputs", "One wire on SUP1's screw terminal (15 V, 0.1 A). It goes from input 1 to input 16 in turn, half a second on each; the others stay open. No key to press.",
      "One input at a time, so that crossed or joined ones show: every other input must stay at zero. The board measures its own supply, which its monitor also measures; 4 % before calibration, "
      "and each input is calibrated against that monitor (0.1 %, a 1 % shunt does not enter) on the way.")
def inputs(b, bench, r):
    fresh(b)
    b.do(":CALibrate:CLEar; :SUPPly:CEILing 1,20; :SUPPly:VOLTage 1,15; :SUPPly:CURRent 1,0.1")
    zero = [float(v) for v in b.ask(":MEASure:INput?").split(",")]
    r.true("all sixteen at 0 with nothing on them: the farthest %.3f V" % max(zero, key=abs), max(map(abs, zero)) < 0.05)
    b.do("; ".join(":CALibrate:INput %d,0" % n for n in range(1, 9))); b.do("; ".join(":CALibrate:INput %d,0" % n for n in range(9, 17)))
    b.do(":SUPPly 1 ON"); bench.wait(0.3)
    ref = measure(b, "SUP1")[0]
    for n in range(1, 17):
        bench.touch(n, ref); bench.wait(0.05)
        got = [float(v) for v in b.ask(":MEASure:INput?").split(",")]
        ref = measure(b, "SUP1")[0]
        there = [k for k, v in enumerate(got, 1) if abs(v) > 0.05]
        r.near("V at input %d, with %.2f V on it" % (n, ref), got[n - 1], ref, 0.045 * ref)
        r.true("and nowhere else: %s" % (" ".join("%d has %.2f V" % (k, got[k - 1]) for k in there if k != n) or "all under 0.05 V"), there == [n])
        if there == [n]:
            b.do(":CALibrate:INput %d,%.4f" % (n, ref))
            r.near("V at input %d, calibrated" % n, float(b.ask(":MEASure:INput? %d" % n)), ref, 0.003 * ref)
    bench.touch(0, 0.0)
    b.do(":SUPPly 1 OFF; :CALibrate:SAVE")


@step("The button", "A finger on the red button. Nothing on any outlet.",
      "One wire resets every expander: everything goes off with no firmware in the way, and the firmware says so. Something of each of the five is on, and a supply at 9 V; the firmware also says if a chip was not reset by the wire and had to be told.", stop=True)
def button(b, bench, r):
    fresh(b)
    b.do(":PORT 1 ON; :QWIic:POWer 1,ON; :PORT 5 ON; :PORT 7 ON; :OUTPut 1 ON; :CONTact 1 CLOSE")          # X1, X1, X2 and X4, X5 and X4, X3, X3
    b.do(":SUPPly:CEILing 2,9; :SUPPly:VOLTage 2,9; :SUPPly 2 ON; :PORT:SOURce 6,SUPPly; :PORT:UNLock 6,ON; :PORT 6 ON"); bench.wait(0.3)
    was = {n: measure(b, n)[0] for n in ("USB1", "USB5", "USB6", "USB7", "OUT1", "SUP2")}
    r.true("all of them are on: " + " ".join("%s %.1f V" % x for x in was.items()), min(was.values()) > 4.8 and was["USB6"] > 8.7)
    for n in (5, 7):
        r.near("V on CC A of USB%d" % n, float(b.ask(":PORT:LEVels? %d" % n).split(",")[2]), 2.39, 0.12)
    bench.button(); bench.wait(0.6)
    for name in was:
        r.true("%s: %s" % (name, state(b, name)), state(b, name) == "TRIPPED,BUTTON")
        r.inside("V left at " + name, abs(measure(b, name)[0]), 0, 1.0)
    r.true("contact 1: " + b.ask(":CONTact? 1"), b.ask(":CONTact? 1") == "OPEN")
    r.true("Qwiic 1: " + b.ask(":QWIic:POWer? 1"), b.ask(":QWIic:POWer? 1") == "OFF")
    r.true("USB6 is locked again: " + b.ask(":PORT:UNLock? 6"), b.ask(":PORT:UNLock? 6") == "OFF")
    said = [e for _, e in b.errors()]
    r.true("every expander was reset by the wire: " + (" ".join(e for e in said if "all-off wire" in e) or "yes"), not any("all-off wire" in e for e in said))
    r.near("nothing comes back before the stop is named: error", b.fails(":PORT 1 ON"), 102, 0)
    b.do(":STOP:CLEar " + b.ask(":STOP?").split(",")[0]); b.do(":PORT 1 ON"); bench.wait(0.1)
    r.near("V at USB1 after that", measure(b, "USB1")[0], 5.10, 0.13)
    b.do(":PORT 1 OFF")


@step("A PC that hangs", "Nothing on any outlet. Half a minute.",
      "A PC that hangs or sleeps keeps its 5 V on the cable, so that going by the cable alone the outputs would stay on for ever. With `:HOST:WATCH` so many seconds of silence switch everything off, "
      "and every line holds that off.", stop=True)
def hangs(b, bench, r):
    fresh(b)
    b.do(":HOST:WATCH 5; :OUTPut 1 ON; :CONTact 1 CLOSE")
    for _ in range(3):
        bench.wait(3)
        r.true("3 s of silence, then a question: OUT1 is " + state(b, "OUT1"), state(b, "OUT1") == "ON")
    bench.wait(6.5)
    r.true("6.5 s of silence: OUT1 is " + state(b, "OUT1"), state(b, "OUT1") == "TRIPPED,HOST")
    r.true("contact 1: " + b.ask(":CONTact? 1"), b.ask(":CONTact? 1") == "OPEN")
    r.inside("V left at OUT1", abs(measure(b, "OUT1")[0]), 0, 1.0)
    said = [e for _, e in b.errors()]
    r.true("the error says why: " + "; ".join(said), len(said) == 1 and "no command for 5 s" in said[0])
    b.do(":STOP:CLEar " + b.ask(":STOP?").split(",")[0])
    bench.wait(6.5)
    r.true("with nothing on, silence stops nothing: " + b.ask(":STOP?"), b.ask(":STOP?").endswith(",NONE"))
    b.do(":HOST:WATCH 0")


# ---- what the simulator has nothing to say about: a person, the PC and other instruments
BY_HAND = [
    ("Every USB port at 480 Mbit/s", "A USB 2.0 flash drive, moved from port to port, each USB-C port both ways round. `bringup/usb_walk.py` watches Linux and says which port it saw. Then two drives at once, one in USB 1 and one in USB 5, each read whole while the other is.",
     "The drive appears at the hub port it is in, at 480 Mbit/s, and 64 MB read back without an error, alone and beside the other. With `:PORT:SWAP` on it must not appear.",
     "The isolator, two hubs, the data switch and the pairs between them (`tools/check_board.py` says how long). A port that only comes up at 12 Mbit/s is a fault of the pair."),
    ("The same commands without USB", "A three-pin cable from probe 1's `UART` socket (J351) to the controller's (J301), after the step \"The probes\" below has loaded the probe; its serial port on the PC, 115200 baud. "
     "`*IDN?` there; `:OUTPut 1 ON` there and `:OUTPut? 1` over USB; then the cable pulled out and put back, an empty line, and `:SYSTem:ERRor?`. If a Debug Probe or a USB adapter is at hand: the same in J301 with the unit's own USB cable out.",
     "The same `*IDN?` as over USB; what one side switches the other reads; after the plug at most errors -360 or -113, and the next line is answered.",
     "UART0 on GPIO 28 and 29, each behind 4.7 k; the firmware's second way in, for a unit whose isolator or first hub does not come up. It shows the probe's UART in both directions as well."),
    ("The probes", "A new board's probes are drives already (`RP2350`); later `:PROBe:BOOT 1` makes one a drive again. Copy `firmware/build-probe/debugprobe.uf2` onto it (`python3 firmware/build.py --probe`; **not the file Raspberry Pi offers:** that is for an RP2040, and on this chip it hears no board), then a Pico on the SWD and UART sockets. A meter on pin 3 of the SWD socket before openocd is started.", "It appears as `Debug Probe (CMSIS-DAP)`; pin 3 stands above 2.5 V; openocd reads the Pico's ID; text goes both ways.", "Raspberry Pi's debugprobe and pinout, with this board's `firmware/boards/benchpower_probe.c`; all of it has run only on the emulated chip, and there with one processor of the two. 10 k (R359, R409) against the pad's pull-down of 36 k or more."),
    ("The 5 V rail under a step", "An electronic load on USB5 (`:PORT:LIMit 5,3.3; :PORT 5 ON`), 0.3 to 3 A at 100 Hz, edges of 1 A/us; then the same on USB5 and USB6 at once. A scope, AC coupled, on C238 (the converter's side of its shunt) and on the can C243.",
     "Under 0.15 V down and up at either, and at most one ring after an edge. The same ring grows with the load: stop.",
     "The converter has 550 uF behind its shunt, and its data sheet's table ends at 220. A port switched on by its fuse rises in milliseconds and would show none of this. If it rings on, take C243 or C244 out. `sim/` has what it should look like."),
    ("The I2C edges", "A scope with a short ground spring on SDA and SCL of each bus, at the chip farthest from the controller, while `:MEASure:ALL?` runs.", "Up from 1.0 to 2.3 V in under 300 ns, down to under 0.4 V, no ledge between.",
     "1 k pull-ups on an estimated 200 pF. The slowest part asks 300 ns at 400 kHz; TI's converter names 120 for its fast mode plus."),
    ("The inputs' sign", "A 9 V battery the wrong way round on input 1, then on input 9; a meter beside it.", "The meter's voltage, negative, within 0.5 %; the others at zero.", "Everything else the board can measure on itself is positive."),
    ("20 V on every pin a board could put it on", "The bench supply at 20 V **through 100 ohm, 10 W**, its ground on the unit's, onto USB1's 5 V, USB5's CC wires and OUT1, one after another; then USB1's own 5 V onto its D+ and D-, as a bent plug does it. **Not 20 V on D+ or D-:** that is the data switch's absolute maximum. Then steps `itself` and `each_alone` again.",
     "Nothing changes, and the PC's port never drops.", "PLAN.md section 4, line by line. The last step: it may cost the board."),
    ("The 3.3 V rail", "Nothing on Qwiic 1. `:QWIic:POWer 1,ON`, and a wire from its 3.3 V (the red wire of a Qwiic cable) to voltage input 1, calibrated. `:MEASure:INput? 1`.", "3.23 to 3.43 V.",
     "`*TST?` measures this rail with the controller's ADC, whose reference it is: it would say 3.3 V of any. The voltage inputs' converter has a reference of its own."),
    ("A live board on a unit that is off", "The XT60 and the USB cable out. 3.3 V (a Pico's) through 1 k and a meter onto pins 1 and 3 of each debug socket, then onto SDA and SCL of both Qwiic sockets.", "Under 0.5 mA at each, and the unit's 3.3 V rail stays under 0.3 V.", "The clamps on these sockets have their supply pin open, so that nothing leads from a board's pins to the unit's rail."),
    ("The barrier", "The bench supply's 32 V between the PC's shell and the unit's ground, through 1 M and a meter.", "Under 1 uA; and USB keeps working with the bench's ground 32 V up.", "ADuM3165, 3.75 kV; 5.05 mm of gap. Nobody claims more than was measured."),
    ("The supplies' corners", "An electronic load on each supply's jack in turn, a meter on the jack: 0.8 V into 3.5 A, 1.1 V into 5 A, 12 V into 5 A, 20 V into 3 A, a minute each; then its limit at 1 A and at 5 A (`:SUPPly:CURRent`) and the load raised until the voltage falls.",
     "The voltage it was set to, less 10 mV for each ampere, within 1 % and 10 mV; the current at which it falls within 0.25 A of the limit (the converter compares 10 mohm's voltage to 2 mV: 0.2 A at any setting); `:MEASure?` within 1.5 % of the meter and of the load. "
     "Then the limit at 0.1, 0.25 and 0.5 A into a short, at 1.5 V and at 5 V: write down what each supply does (holds, and at what current, or goes off by its monitor). Nothing is promised there.",
     "5 A are promised from 1.1 V up, because the converter's own limit falls with the voltage (`docs/DESIGN_NUMBERS.md`); 60 W; and `docs/COMMANDS.md`: the shunt lies between what is regulated and the jack."),
    ("A fuse switched onto a load", "A power resistor on the outlet **before** it is switched on, an oscilloscope on the outlet: OUT1 (`:OUTPut:LIMit 1,3.5`) onto 6 ohm, then onto 4 ohm (36 W). "
     "Then USB5 unlocked and fed from SUP1 (`docs/COMMANDS.md`; `:PORT:LIMit 5,3.3`), the supply on first at 9, 12, 15 and 20 V, and `:PORT 5 ON` onto 6.8 ohm (60 W at 20 V).",
     "Nothing is harmed in any case. Write down which come on, which go off as `TRIPPED,FUSE`, and how long the rise took. By the fuse's data sheet 20 V onto 6.8 ohm goes off, 12 V onto 4 ohm is at the edge, and 9 V comes on.",
     "The fuse lets its output rise at 0.43 V/ms and bears the difference meanwhile: 10 W for the 47 ms of a rise to 20 V, where its plot of time to thermal shutdown allows 6.5 ms. "
     "`docs/COMMANDS.md` says: switch on, then load, or raise the supply afterwards. If 12 V onto 4 ohm goes off, say there that an output is not switched onto more than 2 A of plain resistance."),
    ("The isolator's clock", "The PC's cable in. A counter, or an oscilloscope that counts, with a 10x probe on pin 6 of U100 (its crystal's output).",
     "24 MHz, within 150 ppm (3.6 kHz) with the probe's own 10 pF or so on it, which lowers it by a few tens of ppm (estimate).",
     "Y100 is cut for 10 pF and sees 6 to 8: 25 to 150 ppm fast by calculation, which is what the ADuM3165's data sheet asks for (a 10 pF crystal with less than 10 pF each side, to start in 0.3 ms). USB allows 500 ppm. Over 150: 10 pF in place of C103 and C104."),
    ("The outlets' limits", "The electronic load on USB1 (`:PORT:LIMit 1,2`), USB5 (3.3) and OUT1 (`:OUTPut:LIMit 1,3.5`): raised slowly to 5 % under the limit, a minute there, then over it.", "It stays on under the limit and goes off within 3 % over it, and `:PORT?` says `TRIPPED,LIMIT`, never `FUSE`.",
     "Each fuse carries its outlet's highest limit even at the low end of its spread (`gen/design.py`)."),
    ("A board that starts", "A capacitor of 470 uF, 10 V or more, with 1.5 ohm, 2 W in series, touched ten times across USB5's 5 V while it is on with a limit of 2 A (`:PORT:LIMit 5,2; :PORT 5 ON`); between two touches the capacitor is emptied through the resistor. "
     "Then an electronic load on USB5 stepped from nothing to 2.5 A, and to 8 A, and an oscilloscope on the port's 5 V. The same on OUT1 with a limit of 2 A.",
     "The capacitor never trips it. The step to 2.5 A is off after 1.7 to 4 ms as `TRIPPED,LIMIT`; the one to 8 A, of which the fuse lets about 3.9 pass, after 3.5 ms at the most.",
     "3.4 A that fall away with 0.7 ms: a start like ECP5-white-rabbit's. The monitor's reading takes 2.1 ms and weighs all of it alike, by its data sheet's figure 5-1; with 0.33 ms, as until 2026-12-24, such a board tripped its port. "
     "If the capacitor trips it, the figure does not hold: say so, and set a longer reading (`firmware/src/monitor.c`)."),
    ("The supplies' heat", "Each supply **alone**, SUP1 to SUP4: 20 V into 20 ohm, then 10, then 6.7 (3 A, 60 W), a quarter of an hour each, no fan, a thermal camera on U3100, U3200, U3300 and U3400; then the pair 1 and 4, the farthest from the thermistor; then all that the budget allows. `:MEASure:TEMPerature?` beside it.",
     "Alone at 60 W a chip at about 75 C and nowhere over 105; with all that the budget allows every chip under 115 and the thermistors under 72 (`sim/thermal.py`, a room of 25 C). Write down each chip's and the thermistors' readings. If a chip is over 125 while the thermistors are under `hot_limit` in `firmware/src/outlet.c`, lower that limit.",
     "One thermistor for four converters: TH501 is 12.5 mm from U3200 and U3300 and 37 from U3100 and U3400, which alone it hardly feels. It watches the board; a single converter that has gone wrong shuts itself down at 175 C (its data sheet)."),
    ("The 3.3 V rail under a step", "A Qwiic board with 100 uF on its 3.3 V, or that capacitor alone, on Qwiic 1, `:QWIic:POWer 1,ON`; then 10 ohm (1 W) onto the same pins by hand, on and off. An oscilloscope on the rail at C265, 50 mV a division, AC.",
     "It dips and settles in one or two swings, by less than 150 mV, and does not ring on.",
     "The TPS62933's loop has 38 to 53 degrees with this board's 108 uF and 30 to 40 with 100 uF more (`sim/spice/loops.py`): stable, with less in hand than the other rails. TI's own examples have 40 uF."),
    ("The supplies' switching nodes", "SUP1 at 20 V into 3 A (first at 12 V, then at 20). An oscilloscope of 200 MHz or more, its probe with the short ground spring: from L3100's pad on the snubber's side (R3109) to the ground end of C3122; then from the coil's other pad to the ground end of C3104. The same on SUP2 to SUP4 at 20 V.",
     "On R3109's side no peak over 24 V at 20 V out. On the other side none over 28 V, with SUP1 at 5 V and 5 A.",
     "The TPS55288's SW2 bears 25 V. Its own transistors' speed is not in its sheet, so `sim/spice/ring.py` fits it to published waveforms and finds 22.7 to 23.6 V at 60 W and 23.5 to 24.7 at the coil's limit. Over 24.5 V: put 2.2 nF at C3122 if R3109 stays under 100 C, or lower the supplies' ceiling to 18 V in the firmware. On the other side the AON7544 bears 30 V, and 36 for 100 ns."),
    ("Dead shorts, again and again", "One outlet of each kind (USB1, USB5 at 5 V, USB5 from SUP1 at 20 V, OUT1, and SUP2's jack at 20 V): a screwdriver's blade straight across the plug's contacts, twenty times each, with a second between; an oscilloscope on the outlet and on its fuse's input.",
     "After each twenty the outlet works as before: its voltage, its limit within 5 % of what it was, and under 0.1 V with the outlet off. The fuse's input stays under 28 V.",
     "The capacitor on the outlet rings with the short: the fuse's output pin is 1 to 3 V under ground for some microseconds (over 4 V at 20 V), where TI allows 0.8 V for 1 us, and TI's own circuit does no better (`sim/spice/short.py`). A supply's shunt sees 7 V for a moment where its chip is rated 6. Nothing says that it breaks; only this can say that it does not."),
    ("An hour of everything", "The groups at their most together, 21 A of fuse and supply behind them: USB1 and USB2 at 1.5 A, USB5 and USB6 at 2.5 (8 A in all); OUT1 and OUT2 at 3 A, OUT3 at 2 (8 A); SUP1 at 12 V and 5 A. A room of 25 C, no fan. Only after the steps above.",
     "No part over 105 C by a thermal camera, no trip, the 5 V rail over 4.9 V, over 4.75 V at the far end of each USB port's socket, the thermistors 10 C under `hot_limit`. Write all of them down.", "215 W of the 228 that the firmware shares out; 1.8 W in the 5 V converter at 8 A; `sim/thermal.py`."),
]
