#!/usr/bin/env python3
"""Carry out the bench's table of tests (bringup/steps.py).

    python3 bringup/run.py --sim                      every step, on the simulated board (firmware/build.py --host makes it)
    python3 bringup/run.py /dev/serial/by-id/usb-...  every step on a real board: says what to connect, one thing at a time
    python3 bringup/run.py PORT each_alone short      only these
    python3 bringup/run.py PORT --from each_loaded    this one and all after it
    python3 bringup/run.py --cold                     the first three, which need no USB
    python3 bringup/run.py --write                    bringup/BRINGUP.md

A step that fails ends the run, with everything off: what comes later puts loads and shorts on outlets that this step was to clear. --go-on, for finding out
more about a board that is known to be bad, carries on all the same.

The results go to bringup/results/<serial>_<time>.txt. Everything is switched off at the end, whatever happens.
"""
import datetime, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "firmware", "test")]
import steps                                                                                               # noqa: E402
from simboard import Board                                                                                 # noqa: E402


class Enough(Exception):
    pass


class Results:
    def __init__(self, stop=False):
        self.lines, self.bad, self.stop = [], 0, stop

    def _add(self, ok, text, stop=True):
        self.bad += not ok
        self.lines.append("  %s %s" % ("ok  " if ok else "FAIL", text))
        if not ok:
            print(self.lines[-1])
            if self.stop and stop:
                raise Enough

    def near(self, what, v, wanted, tol):
        self._add(abs(v - wanted) <= tol, "%s: %g (%g +- %.2g)" % (what, v, wanted, tol))

    def inside(self, what, v, low, high):
        self._add(low <= v <= high, "%s: %g (%g to %g)" % (what, v, low, high))

    def true(self, what, fact):
        self._add(bool(fact), what)


class Real(Board):
    """A board's serial port with simboard's manners, and no side channel."""

    def __init__(self, port):
        import termios, tty
        self.p, self.port, self.buf = None, port, b""
        self.fd = os.open(port, os.O_RDWR | os.O_NOCTTY)
        tty.setraw(self.fd, termios.TCSANOW)
        self.errors()

    def close(self):
        os.close(self.fd)


class Hands:
    """A person at the bench. A load is seen by its current, so nothing has to be typed when it is in place."""
    exact = False                                         # what the 10 ohm really is: 5 % resistors, and their leads

    def __init__(self, b):
        self.b = b

    def read(self, what):
        while True:
            try:
                return float(input("    read %s: " % what))
            except ValueError:
                pass

    def wait(self, s):
        time.sleep(s)

    def load(self, name, ohms):
        print("    %s: %s" % (name, "take it out" if not ohms else "plug in the short" if ohms < 1 else "plug in the 10 ohm load"))
        end = time.monotonic() + 300
        while time.monotonic() < end:
            if ohms:
                if steps.state(self.b, name).startswith("TRIPPED") or steps.measure(self.b, name)[1] > 0.1:
                    return
            elif steps.state(self.b, name) != "ON":
                return
            time.sleep(0.1)
        raise SystemExit("nothing happened at %s in 5 minutes" % name)

    def cc(self, n, side, ohms):
        input("    USB%d: %s, then Enter: " % (n, "unplug" if not ohms else "plug in, " + ("the other way round" if side == "B" else "one way round")))

    def touch(self, n, volts):
        """The wire is seen by its voltage: wherever it comes, the step looks at what came where."""
        print("    " + ("the wire to input %d" % n if n else "take the wire off"))
        end, was = time.monotonic() + 300, getattr(self, "seen", None)
        while time.monotonic() < end:
            v = [float(x) for x in self.b.ask(":MEASure:INput?").split(",")]
            on = {k for k, x in enumerate(v, 1) if abs(x) > 0.5 * volts and volts}
            if (on and on != was) or (not n and max(map(abs, v)) < 1):
                self.seen = on
                time.sleep(0.4)                           # let the hand come to rest
                return
        raise SystemExit("nothing came to input %d in 5 minutes" % n)

    def button(self):
        input("    press the red button, then Enter: ")


class Simulated:
    exact = True

    def __init__(self, b):
        self.b = b

    def read(self, what):
        return None

    def wait(self, s):
        self.b.side("skip %g" % (s * 1000))

    def load(self, name, ohms):
        self.b.side("load %s %g" % (name, ohms))

    def cc(self, n, side, ohms):
        self.b.side("cc %d %s %g" % (n, side, ohms))

    def touch(self, n, volts):
        for k in range(1, 17):
            self.b.side("vin %d %g" % (k, volts if k == n else 0))

    def button(self):
        self.b.side("button down"); self.b.side("skip 50"); self.b.side("button up")


def all_off(b):
    """Off, and seen to be."""
    try:
        b.buf = b""
        b.errors()
        b.send(":OFF"); b.errors()
        on = [n for n in steps.USB + steps.OUT + steps.SUP if steps.state(b, n) == "ON"]
        if not on:
            return
        print("STILL ON: %s" % " ".join(on))
    except Exception:
        print("THE BOARD DOES NOT ANSWER")
    print("SWITCH ITS 12 V OFF")


def run(b, bench, names=(), sim=False, go_on=False):
    """name -> its Results, of the steps named (all of them if none is). It ends with the first step that fails: a load or a short is no test for a board that
    did not pass what comes before."""
    out = {}
    try:
        for s in steps.STEPS:
            if (names and s["name"] not in names) or (sim and s["meter"]):
                continue
            print("%s (%s)\n    %s" % (s["title"], s["name"], s["connect"]))
            if not sim:
                input("    Enter when it is so: ")
            r = out[s["name"]] = Results(s["stop"] and not go_on)
            try:
                s["run"](b, bench, r)
            except Enough:
                pass
            except (AssertionError, TimeoutError, ValueError, IndexError, KeyError) as e:
                r._add(False, "stopped: %s %s" % (type(e).__name__, e), stop=False)
            print("    %d checks, %d failed" % (len(r.lines), r.bad))
            if r.bad and not go_on:
                print("STOPPED. Everything goes off now. Find out why first; then go on with\n    python3 bringup/run.py %s" % ("--cold" if b is None else "PORT --from " + s["name"]))
                break
            if r.bad:
                all_off(b)
    finally:
        if b is not None:
            all_off(b)
    return out


def write():
    L = ["# Bringing up a board", "", "Written by `bringup/run.py --write` from [`steps.py`](steps.py); do not edit. **No board exists yet** (2026-12-23): the steps have run on the simulated board, where planted faults show that they can fail (`test_bringup.py`).", "",
         "**The board stands** on five M3 columns of 10 mm and on four to six rubber feet as high, stuck under the rows of sockets: by estimate the lower edge, 191 mm between its screws, bends 2 to 4 mm under 10 N on a plug, and ceramic capacitors crack from about 1000 microstrain (700 to 1100 there).", "",
         "**To have ready:** the bench supply (12 V, 3 A) and, for the last steps, the 12 V, 20 A supply that the unit is for, a meter, a 10 ohm 50 W resistor on a 5.5 x 2.1 mm barrel plug, a 10 ohm 10 W resistor on a USB-A plug and on a USB-C plug, a 100 ohm 10 W resistor, an electronic load, a 9 V battery, one plug of each kind with its wires joined, two USB 2.0 flash drives, a Pico.", "",
         "**Start:** `python3 bringup/run.py /dev/serial/by-id/usb-Gallicchio_BenchPower*`. It says one thing to do at a time, and writes what it measured. The first three steps need no USB cable: `python3 bringup/run.py --cold`.", "", "## Steps it carries out", ""]
    for k, s in enumerate(steps.STEPS, 1):
        L += ["%d. **%s** (`%s`%s)" % (k, s["title"], s["name"], ", with a meter" if s["meter"] else ""), "   - *Connect:* " + s["connect"], "   - *Why that number:* " + s["why"]]
    L += ["", "## Steps for a person", "", "| Step | Connect | Must be | Rests on |", "|---|---|---|---|"] + ["| **%s** | %s | %s | %s |" % x for x in steps.BY_HAND]
    open(os.path.join(HERE, "BRINGUP.md"), "w").write("\n".join(L) + "\n")


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"):
        sys.exit(__doc__)
    if a[0] == "--write":
        return write()
    names = [s["name"] for s in steps.STEPS]
    go_on = "--go-on" in a
    a = [x for x in a if x != "--go-on"]
    if "--from" in a:
        k = a.index("--from")
        a[k:k + 2] = names[names.index(a[k + 1]):]
    assert not set(a[1:]) - set(names), "no such step: %s; there are %s" % (" ".join(set(a[1:]) - set(names)), " ".join(names))
    if a[0] == "--cold":
        out, who = run(None, Hands(None), a[1:] or [s["name"] for s in steps.STEPS if s["meter"]], go_on=go_on), "blank"
    else:
        sim = a[0] == "--sim"
        b = Board() if sim else Real(a[0])
        who = b.ask("*IDN?").split(",")[2]
        out = run(b, (Simulated if sim else Hands)(b), a[1:], sim, go_on)
        b.close()
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    path = os.path.join(HERE, "results", "%s_%s.txt" % (who, datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")))
    if a[0] != "--sim":
        open(path, "w").write("".join("%s\n%s\n" % (n, "\n".join(r.lines)) for n, r in out.items()))
        print("written: " + path)
    bad = [n for n, r in out.items() if r.bad]
    print("%d steps, %d checks; failed: %s" % (len(out), sum(len(r.lines) for r in out.values()), " ".join(bad) or "none"))
    return 1 if bad or not out else 0


if __name__ == "__main__":
    sys.exit(main())
