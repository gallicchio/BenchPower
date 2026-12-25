"""cuts.py: which wires does the simulation prove? Every pin of every part that has a model is cut in turn, and every resistor, capacitor, diode and transistor
left out, one a board. First rules.py looks at the netlist; what it does not see is walked over on the simulated board (walk.py). What neither shows is
listed, and has to be made visible or put into HARMLESS with its reason.

    python3 cuts.py [--jobs 10] [--part K/N] [NAME ...]     NAME: only cuts whose name holds it. Results go to ../../build/emu/cuts.json"""
import subprocess
import argparse
import json
import multiprocessing as mp
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import netlist as NL                                                    # noqa: E402

OUT = os.path.join(HERE, "..", "..", "build", "emu", "cuts.json")
GROUND = ("GND", "PC_GND")
HARMLESS = {"without R360": "R410 is there too: the two probes' blocks each bring the pull-up of their common wire",
            "without R410": "R360 is there too",
            "without R603": "holds the second converter's DRDY, which nobody reads",
            "open U601.18": "the second converter's DRDY, which nobody reads: both convert at one time"}


def cuts():
    nl = NL.Netlist()
    nl.index()
    out = []
    for r in sorted(nl.value, key=lambda x: (re.sub(r"\d", "", x), int(re.sub(r"\D", "", x) or 0))):
        k = nl.kind(r)[0]
        if k:
            for p, n in nl.pins[r].items():
                if not n.startswith("unconnected") and n not in GROUND:
                    out.append(("open", "%s.%s" % (r, p), n))
        elif re.match(r"[RQDFL]\d|FB\d", r) and not re.fullmatch(NL.PLAIN, nl.value[r]):
            out.append(("without", r, "%s: %s" % (nl.value[r], ", ".join(nl.pins[r].values()))))
    return out


good = None
walk_all = False


def one(c):
    from walk import answers, differ, leave
    import rules
    kind, what, _ = c
    nl = NL.Netlist()
    nl.open(what) if kind == "open" else nl.remove(what)
    t = time.time()
    r = rules.Rules(nl).all()
    if r and not walk_all:
        return "%s %s" % (kind, what), c[2], "rule: " + r[0], round(time.time() - t, 1)
    try:
        d = differ(good[0], answers(nl)) or differ(good[1], answers(nl, leave))
    except (subprocess.CalledProcessError, OSError):                    # the emulator was not built, or a file is gone: that says nothing about the cut
        raise
    except Exception as e:                                              # noqa: BLE001  the emulator itself gives up: noticed, and worth a look
        d = "the emulator: %s: %s" % (type(e).__name__, str(e)[:200])
    return "%s %s" % (kind, what), c[2], d, round(time.time() - t, 1)


def later(ms):
    from walk import answers, differ, leave
    return differ(good[0], answers(None, late=ms)) or differ(good[1], answers(None, leave, ms))


def start(g, everything):
    global good, walk_all
    good, walk_all = g, everything
    os.nice(19)
    sys.stderr = open(os.devnull, "w")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--part", default="1/1")
    ap.add_argument("--walk-all", action="store_true", help="walk over the simulated board also where rules.py has seen the cut")
    ap.add_argument("name", nargs="*")
    a = ap.parse_args()
    from walk import answers, differ, leave
    import emu
    os.environ["BENCHPOWER_EMU_SO"] = emu.frozen()                     # the workers' library stays as it is while the sources are worked on
    g = answers(), answers(None, leave)
    assert "it stopped" not in dict(g[0] + g[1]), (g[0][-1], g[1][-1])
    with mp.get_context("forkserver").Pool(min(a.jobs, 6), start, (g, False)) as pool:                 # good boards at other moments: a difference there is chance, and would "notice" a cut that did nothing
        chance = [x for x in pool.map(later, (0, 0.4, 1.3, 2.9, 7.7, 16.1)) if x]
    assert not chance, "good boards answer differently: %s" % chance
    k, n = map(int, a.part.split("/"))
    todo = [c for c in cuts() if not a.name or any(x in "%s %s" % c[:2] for x in a.name)][k - 1::n]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = json.load(open(OUT)) if os.path.exists(OUT) and (a.name or n > 1) else {}
    t0 = time.time()
    # forkserver: a worker that replaces an old one, forked from here where the pool's threads run, can hang for ever
    with mp.get_context("forkserver").Pool(a.jobs, start, (g, a.walk_all), maxtasksperchild=20) as pool:
        for i, (name, net, d, s) in enumerate(pool.imap_unordered(one, todo), 1):
            done[name] = [net, d, s]
            if d is None and name not in HARMLESS:
                print("not noticed: %-22s %s" % (name, net), flush=True)
            if i % 100 == 0:
                print("%d of %d, %.0f s" % (i, len(todo), time.time() - t0), flush=True)
                json.dump(done, open(OUT, "w"), indent=0)
    json.dump(done, open(OUT, "w"), indent=0)
    miss = sum(1 for k, v in done.items() if v[1] is None and k not in HARMLESS)
    print("%d cuts: rules.py notices %d, the simulated board %d more; harmless, with the reason in this file: %d; not noticed: %d" % (
        len(done), sum(1 for v in done.values() if (v[1] or "").startswith("rule: ")), sum(1 for v in done.values() if v[1] and not v[1].startswith("rule: ")),
        sum(1 for k, v in done.items() if v[1] is None and k in HARMLESS), miss))
    sys.exit(miss > 0)
