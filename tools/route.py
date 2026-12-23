#!/usr/bin/env python3
"""Route the board with KiCadRoutingTools and keep the result in gen/routes.json, so that a build needs no router.

    python3 tools/route.py                every stage in order
    python3 tools/route.py pairs rest     these stages; the ones before them are kept as they are
    python3 tools/route.py --log rest     the same, the router's whole output on the screen

Each stage starts from a board that gen/board.py writes afresh: the planned copper and the earlier stages' routes, all
locked. What the router adds is what is not locked in its answer. The router is build/kct (its commit in tools/ROUTER.md).
"""
import json, math, os, re, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import kienv, stack                                                                                        # noqa: E402
from sexp import parse, kids, kid, val                                                                     # noqa: E402
KCT = os.path.join(ROOT, "build", "kct")
KEPT = os.path.join(ROOT, "gen", "routes.json")
W = os.path.join(ROOT, "build", "route")
X0, Y0 = 50.0, 30.0                                                          # gen/board.py's ORIGIN
PAIR = ["--layers", "F.Cu", "B.Cu", "--layer-costs", "1", "3", "--track-width", str(stack.PAIR[0]), "--diff-pair-gap", str(stack.PAIR[1]), "--clearance", "0.127", "--via-size", "0.45", "--via-drill", "0.25",
        "--grid-step", "0.05", "--fab-tier", "standard"]
ONE = ["--layers", "F.Cu", "In2.Cu", "B.Cu", "--track-width", "0.15", "--class-track-widths", "--clearance", "0.127", "--via-size", "0.45", "--via-drill", "0.25", "--grid-step", "0.05", "--fab-tier", "standard",
       "--keep-input-copper", "--escalation", "board", "--max-iterations", "3000000"]                                # its own 200000 ends a 20 mm way on this grid
# stage: the side of the barrier, the router's script, its nets, its options
OTHER = re.compile(r"PC_|GND$|3V3$|5V$|12V$|.*_D[PM]$|SW_|unconnected")
STAGES = {"pcpair": ("pc", "route_diff.py", ["PC_DP", "PC_DM"], PAIR),
          "pc": ("pc", "route.py", ["PC_*"], ONE),
          "pairs": ("bench", "route_diff.py", ["*_UP_DP", "*_UP_DM", "MCU_DP", "MCU_DM", "PRB*_DP", "PRB*_DM"], PAIR),
          # what has the least room for a detour goes first: a crystal, a regulator's coil, a strap
          "near": ("bench", "route.py", lambda far: sorted(n for n, mm in far.items() if mm < 8 and not OTHER.match(n)), ONE),
          # before the rails: these wrap round a monitor's two bus pins, and the router never moves a rail
          "buses": ("bench", "route.py", ["I2C*", "ALLOFF_N", "TRIP*"], ONE + ["--layer-costs", "1.5", "1", "1", "--rip-existing-nets", "*"]),
          # the small loads that stand over another supply's part of the plane: before the signals fill the way
          "rails": ("bench", "route.py", ["3V3", "5V"], ONE + ["--power-nets", "3V3", "5V", "--power-nets-widths", "0.3", "0.4", "--layer-costs", "1.5", "1", "1", "--rip-existing-nets", "*"]),
          "rest": ("bench", "route.py", ["*", "!PC_*", "!GND", "!3V3", "!5V", "!12V"], ONE + ["--rip-existing-nets", "*"])}


MOVES = {"buses": ["near"], "rails": ["near", "buses"], "rest": ["near", "buses", "rails"]}        # the stages whose copper this one may move; it then holds theirs too


def reach(path):
    """net -> how far its pads lie apart, in mm: the longer side of the box round them."""
    doc, at = parse(open(path, encoding="utf-8").read())[0], {}
    num = lambda e: [float(x[1]) for x in e[1:]]                                                             # noqa: E731
    for fp in kids(doc, "footprint"):
        x, y, turn = (num(kid(fp, "at")) + [0])[:3]
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        for pad in kids(fp, "pad"):
            n = kid(pad, "net")
            if n:
                a, b = num(kid(pad, "at"))[:2]
                at.setdefault(val(n, len(n) - 1), []).append((x + a * c + b * s, y - a * s + b * c))
    return {n: max(max(q[k] for q in v) - min(q[k] for q in v) for k in (0, 1)) for n, v in at.items() if len(v) > 1}


def new_copper(path):
    """Tracks and vias of the router's board that are not locked, in board millimetres."""
    doc = parse(open(path, encoding="utf-8").read())[0]
    names = {val(n): val(n, 2) for n in kids(doc, "net")}
    def net(e):
        v = val(kid(e, "net")); return names.get(v, v)
    def locked(e):
        k = kid(e, "locked"); return "locked" in [x for x in e if isinstance(x, str)] or (k is not None and val(k) != "no")
    xy = lambda e: (round(float(val(e)) - X0, 4), round(float(val(e, 2)) - Y0, 4))                            # noqa: E731
    out = {"tracks": [], "vias": []}
    for s in kids(doc, "segment"):
        if not locked(s):
            out["tracks"].append([net(s), val(kid(s, "layer")), *xy(kid(s, "start")), *xy(kid(s, "end")), float(val(kid(s, "width")))])
    for v in kids(doc, "via"):
        if not locked(v):
            out["vias"].append([net(v), *xy(kid(v, "at")), float(val(kid(v, "size"))), float(val(kid(v, "drill")))])
    out["tracks"].sort(key=str); out["vias"].sort(key=str)
    return out


def kicad_python():
    """KiCad's Python as one executable, for the router's exact zone fills."""
    path = os.path.join(W, "kicad_python.sh")
    with open(path, "w") as f:
        f.write("#!/bin/sh\nexec " + " ".join("'%s'" % x for x in kienv.python()) + ' "$@"\n')
    os.chmod(path, 0o755)
    return path


def run(stage, loud):
    side, script, nets, options = STAGES[stage]
    kept = json.load(open(KEPT)) if os.path.exists(KEPT) else {}
    order = list(STAGES)
    before = [s for s in order[:order.index(stage)] if s in kept]
    subprocess.run([sys.executable, os.path.join(ROOT, "gen", "board.py"), "--router", side] + [("+" if s in MOVES.get(stage, ()) else "") + s for s in before], check=True, stdout=subprocess.DEVNULL)
    a, b, log = os.path.join(W, "in.kicad_pcb"), os.path.join(W, stage + ".kicad_pcb"), os.path.join(W, stage + ".log")
    if os.path.exists(b):
        os.remove(b)
    if callable(nets):
        nets = nets(reach(a))
    env = dict(os.environ, PYTHONHASHSEED="0", KICAD_PYTHON=kicad_python())
    cmd = [os.path.join(KCT, ".venv", "bin", "python"), os.path.join(KCT, "py_router", script), a, b, "--nets"] + nets + options
    t = time.time()
    with open(log, "w") as f:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=ROOT)
        for line in p.stdout:
            f.write(line); f.flush()
            if loud:
                sys.stdout.write(line)
        p.wait()
    if not os.path.exists(b):
        raise SystemExit("%s: the router wrote no board; see %s" % (stage, os.path.relpath(log, ROOT)))
    kept = {s: kept[s] for s in before}
    kept[stage] = dict(new_copper(b), **({"replaces": MOVES[stage]} if stage in MOVES else {}))
    with open(KEPT, "w") as f:                                                # one track a line, so that a diff can be read
        f.write("{\n" + ",\n".join('"%s": {"tracks": [\n%s],\n"vias": [\n%s]%s}' % (s, ",\n".join(map(json.dumps, d["tracks"])), ",\n".join(map(json.dumps, d["vias"])), ', "replaces": %s' % json.dumps(d["replaces"]) if "replaces" in d else "") for s, d in kept.items()) + "\n}\n")
    print("%-7s %4d tracks, %3d vias, %4.0f s" % (stage, len(kept[stage]["tracks"]), len(kept[stage]["vias"]), time.time() - t), flush=True)
    for line in open(log):
        if re.search(r"^\s+(Diff pairs|Single-ended|SE fallback|Member-incomplete|Failed|Multi-point:|Unrouted)", line) or "FAILED:" in line:
            print("   ", line.strip()[:200])


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for s in args or list(STAGES):
        run(s, "--log" in sys.argv)
