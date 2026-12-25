"""walk.py: once over every function of the board in about a second of its time, and what it answered. Two boards that are wired alike answer alike:
cuts.py compares a board with one wire cut with the whole one.

    python3 walk.py             prints what a good board answers"""
import re
import sys

import netlist as NL
from emu import Stopped
from emuboard import Board

USB, OUT, SUP = range(1, 9), range(1, 9), range(1, 5)


def say(b, out, *cmds):
    for c in cmds:                                                      # an error has no answer: *IDN? shows that none came
        b.send(c), b.send("*IDN?")
        got = [b.line(6)]
        while not got[-1].startswith("Gallicchio,"):
            got.append(b.line(6))
        out.append((c, "; ".join(got[:-1]) or "no answer"))


def look(b, out, what):
    say(b, out, ":SYSTem:ERRor:COUNt?")      # when it answers, all that was sent is done
    b.side("skip 40")                                                   # and has settled
    s = b.state()
    for k in ("fed", "outlets", "converting", "unlocked", "data", "contacts", "hubs", "probes") + (("lights",) if what in ("off", "odd", "all") else ()):
        out.append((what + " " + k, str(s[k])))                         # later some of the lights blink


def walk(b, out):
    """Appends (what, answer) to out: what came before a fault stops it is kept."""
    out.append(("at the start", "; ".join(sorted("%s %s" % f[:2] for f in b.at_start if len(f) == 4))))
    for k in range(1, 17):
        b.side("vin %d %g" % (k, -14 + 1.7 * k))
    for k, t in enumerate((30, 40, 50, 20), 1):
        b.side("temp %d %g" % (k, t))
    for n in USB:
        b.side("data %d %g %g" % (n, 0.2 + 0.1 * n, 1.6 + 0.1 * n))
        b.side("load USB%d %g" % (n, 5.1 / (0.10 + 0.03 * n)))
        b.side("load OUT%d %g" % (n, 12 / (0.12 + 0.03 * n)))
    for n in SUP:
        b.side("load SUP%d %g" % (n, (3 + n) / (0.2 + 0.05 * n)))
    b.side("skip 120")
    say(b, out, "*TST?", ":MEASure:INput?", ":MEASure:TEMPerature?")
    look(b, out, "off")

    # every second one, so that a wire that serves two shows
    for n in (5, 6, 7, 8):
        b.send(":PORT:CC %d,%s" % (n, {5: "0.5", 6: "1.5", 7: "3", 8: "3,A"}[n]))
        b.side("cc %d %s 5100" % (n, "AB"[n % 2]))
    for n in SUP:
        b.send(":SUPPly:VOLTage %d,%g" % (n, 2 + 0.7 * n))
    for n in (1, 3, 5, 7):
        b.send(":PORT %d ON; :OUTPut %d ON; :CONTact %d CLOSE" % (n, n, n))
    b.send(":SUPPly 1 ON; :SUPPly 3 ON")
    look(b, out, "odd")
    say(b, out, ":MEASure:ALL?")
    for n in (2, 4, 6, 8):
        b.send(":PORT %d ON; :OUTPut %d ON; :CONTact %d CLOSE" % (n, n, n))
    b.send(":SUPPly 2 ON; :SUPPly 4 ON; :PORT:SWAP 2,ON; :PORT:SWAP 3,ON; :PORT:SWAP 6,ON; :PORT:DATA 4,OFF; :PORT:DATA 7,OFF")
    look(b, out, "all")
    say(b, out, ":MEASure:ALL?", *[":PORT:LEVels? %d" % n for n in USB], *[":PORT:ATTached? %d" % n for n in (5, 6, 7)])
    for n in (5, 6, 7, 8):                                              # the other wire, and the other offers
        b.send(":PORT:CC %d,%s" % (n, {5: "1.5", 6: "3", 7: "0.5", 8: "1.5,B"}[n]))
        b.side("cc %d %s 0" % (n, "AB"[n % 2]))
        b.side("cc %d %s 5100" % (n, "BA"[n % 2]))
    b.ask(":SYSTem:ERRor:COUNt?")
    b.side("skip 20")
    say(b, out, *[":PORT:LEVels? %d" % n for n in (5, 6, 7, 8)], ":SYSTem:ERRor:COUNt?")

    # over the limit, each one, and away with it
    for n in USB:
        b.side("load USB%d %g" % (n, 5.1 / 0.8)), b.side("load OUT%d %g" % (n, 12 / 1.3))
    b.side("skip 150")                                                  # all have been looked at: at 30 ms the last was on or tripped by chance, and a cut that did nothing "noticed"
    say(b, out, ":PORT?", ":OUTPut?")
    look(b, out, "tripped")
    b.errors()
    for n in USB:
        b.side("load USB%d 0" % n), b.side("load OUT%d 0" % n)
        if n > 4:
            b.side("cc %d A 0" % n), b.side("cc %d B 0" % n)
    for n in SUP:
        b.side("load SUP%d 0" % n)
    for n in (5, 6, 7, 8):
        b.send(":SUPPly %d OFF" % (n - 4)), b.send(":PORT %d OFF" % n)
    b.ask(":SYSTem:ERRor:COUNt?")
    b.side("skip 100")
    say(b, out, *[":PORT:LOCK:TEST? %d" % n for n in (5, 6, 7, 8)])
    out.append(("errors so far", str(sorted(c for c, _ in b.errors()))))

    # the button, by the wire that no firmware holds
    b.send(":PORT 1 ON; :PORT 2 ON; :PORT 5 ON; :PORT 6 ON; :OUTPut 1 ON; :OUTPut 5 ON; :SUPPly 1 ON; :SUPPly 2 ON; :SUPPly 3 ON; :SUPPly 4 ON")
    look(b, out, "on again")
    b.side("button down"), b.side("skip 50"), b.side("button up")
    look(b, out, "pressed")
    say(b, out, ":STOP?")
    b.clear()
    for c in (":PROBe:RESet 1", ":PROBe:BOOT 2", ":PROBe:RESet 2", ":PROBe:BOOT 1"):
        b.send(c)
        say(b, out, ":SYSTem:ERRor?")
        out.append((c, str(b.state()["probes"])))
    for c, hub in ((":HUB:RESet A", 0), (":HUB:RESet C", 1)):
        b.send(c)
        low = []
        for _ in range(60):
            b.run(0.0005)
            low.append([b.lib.emu_part_level(NL.HUB, k, 26) for k in range(4)])
        out.append((c, "pulled: %s; it stays so: %s" % ([0 in x for x in zip(*low)], b.ask(":SYSTem:ERRor?"))))
    out.append(("the debug UART", b.uart_ask(":PORTS?; :SYSTem:ERRor:COUNt?")))
    say(b, out, ":QWIic:SCAN? 1")
    b.send(":QWIic:POWer 1,ON")
    say(b, out, ":QWIic:SCAN? 1", ":QWIic:SCAN? 2")
    out.append(("found", "; ".join(sorted("%s: %s" % f[:2] for f in b.new_findings()))))


def leave(b, out):
    """The PC goes away for longer than its 5 s, and that is to switch everything off. Six seconds of the board's time, so only for a cut that walk() has not seen."""
    b.send(":HOST:LOST DROP; :PORT 1 ON; :OUTPut 1 ON")
    look(b, out, "with its PC")
    b.side("host off"), b.side("skip 5600")
    out.append(("its PC is away", str(b.state()["fed"])))
    b.side("host on")


def answers(netlist=None, walk=walk, late=0):
    """What a board on this wiring answers, or how far it came. late: ms before the walk begins, which must change nothing."""
    out = []
    Board.netlist = (lambda self=None: netlist) if netlist else None
    try:
        with Board() as b:
            if late:
                b.side("skip %g" % late)
            walk(b, out)
    except (Stopped, TimeoutError, AssertionError, ValueError, IndexError) as e:
        out.append(("it stopped", "%s: %s" % (type(e).__name__, str(e)[:200])))
    return out


def differ(good, bad):
    """The first difference that is more than 1.5 % and 30 mV, or None. Where the button has just let the jacks run empty: more than 15 % and 0.1 V, for they fall while they are read,
    and a program that ran a millisecond later is no wire that is cut."""
    num = re.compile(r"-?\d+(?:\.\d+)?")
    for (what, x), (what2, y) in zip(good, bad):
        if what != what2:
            return "%s in place of %s: %s" % (what2, what, y)
        if x == y:
            continue
        if num.sub("#", x) != num.sub("#", y):
            if what == "at the start":
                a, b = x.split("; "), y.split("; ")
                return "at the start: " + "; ".join([w for w in b if w not in a] + ["no more: " + w for w in a if w not in b and w])
            return "%s: %s, not %s" % (what, y, x)
        for p, q in zip(num.findall(x), num.findall(y)):
            if abs(float(p) - float(q)) > (max(0.1, 0.15 * abs(float(p))) if what == "pressed outlets" else max(0.03, 0.015 * abs(float(p)))) and "lights" not in what:
                return "%s: %s, not %s" % (what, y, x)
        if "lights" in what:
            return "%s: %s, not %s" % (what, y, x)
    return None if len(good) == len(bad) else "%d answers, not %d" % (len(bad), len(good))


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    for what, x in answers():
        print("%-28s %s" % (what, x))
