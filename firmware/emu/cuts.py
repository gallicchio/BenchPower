"""cuts.py: which wires does the simulation prove? Every pin of every part that has a model is cut in turn, and every resistor, capacitor, diode and transistor
left out, one a board; each board is walked over (walk.py), and what no answer and no finding shows is listed. What is on that list has to be
checked by hand against the data sheets.

    python3 cuts.py [--jobs 10] [--part K/N] [NAME ...]     NAME: only cuts whose name holds it. Results go to ../../build/emu/cuts.json"""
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


def one(c):
    from walk import answers, differ
    kind, what, _ = c
    nl = NL.Netlist()
    nl.open(what) if kind == "open" else nl.remove(what)
    t = time.time()
    try:
        d = differ(good, answers(nl))
    except Exception as e:                                              # noqa: BLE001  the emulator itself gives up: noticed, and worth a look
        d = "the emulator: %s: %s" % (type(e).__name__, str(e)[:200])
    return "%s %s" % (kind, what), c[2], d, round(time.time() - t, 1)


def start(g):
    global good
    good = g
    os.nice(19)
    sys.stderr = open(os.devnull, "w")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--part", default="1/1")
    ap.add_argument("name", nargs="*")
    a = ap.parse_args()
    from walk import answers, differ
    import emu
    emu.build()
    g = answers()
    assert differ(g, answers()) is None, "two good boards answer differently: " + differ(g, answers())
    assert "it stopped" not in dict(g), g[-1]
    k, n = map(int, a.part.split("/"))
    todo = [c for c in cuts() if not a.name or any(x in "%s %s" % c[:2] for x in a.name)][k - 1::n]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    done = json.load(open(OUT)) if os.path.exists(OUT) and (a.name or n > 1) else {}
    t0 = time.time()
    with mp.Pool(a.jobs, start, (g,), maxtasksperchild=20) as pool:
        for i, (name, net, d, s) in enumerate(pool.imap_unordered(one, todo), 1):
            done[name] = [net, d, s]
            if d is None:
                print("not noticed: %-22s %s" % (name, net), flush=True)
            if i % 100 == 0:
                print("%d of %d, %.0f s" % (i, len(todo), time.time() - t0), flush=True)
                json.dump(done, open(OUT, "w"), indent=0)
    json.dump(done, open(OUT, "w"), indent=0)
    miss = sum(1 for v in done.values() if v[1] is None)
    print("%d cuts, %d of them not noticed" % (len(done), miss))
