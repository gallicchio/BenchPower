#!/usr/bin/env python3
"""Solve each tile's small parts round its fixed ones, and keep the answers in gen/place/tiles.json.

    python3 gen/place/solve.py [tile ...] [--seeds N] [--long]      no names: every tile whose definition changed
    python3 gen/place/solve.py --keep [tile ...]                    the parts fixed by hand to where the definition has them now, and every other
                                                                    part left where it is: for a change that needs no new places

A tile (gen/place/tiles.py) is a rectangle with its connector at the bottom edge, some parts fixed by hand, and rules
for the rest. Several seeds run side by side; the cheapest legal answer is kept. The build only reads tiles.json, so
the board is the same every time and needs no compiler.
"""
import concurrent.futures, fnmatch, hashlib, json, math, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "tools")]
import blocks, model, sch                                                                                  # noqa: E402
ANSWERS = os.path.join(HERE, "tiles.json")
EXE = os.path.join(ROOT, "build", "anneal")
FREE = {"GND", "PC_GND"}                                    # nets that every pad reaches through its own via


def circuit():
    return blocks.build(model.Circuit("x"))


def footprints():
    return json.load(open(os.path.join(ROOT, "build", "footprints.json")))


def outside(T, ans, c, F):
    """{tile: {net: (x, y)}}: where each net that leaves a tile is wanted, in the tile's own coordinates, averaged over
    its copies: the nearest pad of that net on any other tile."""
    import floorplan as fp
    pos, home, pads = fp.positions(T, ans), {}, {}
    for k, (name, add, at, turn) in enumerate(fp.PLACED):
        for r in T[name]["parts"]:
            home[fp.rename(r, add)] = k
    for r, (x, y, rot) in pos.items():
        a = math.radians(rot)
        for num, px, py, *_ in F[sch.foot(c.parts[r].type)]["pads"]:
            n = c.parts[r].net.get(num)
            if n and n not in FREE:
                pads.setdefault(n, []).append((x + px * math.cos(a) + py * math.sin(a), y - px * math.sin(a) + py * math.cos(a), home.get(r, -1)))
    want = {}
    for k, (name, add, at, turn) in enumerate(fp.PLACED):
        t = T[name]
        mid = fp.out((t["size"][0] / 2, t["size"][1] / 2), t["size"], at, turn)
        for r in t["parts"]:
            for num, n0 in c.parts[r].net.items():
                n = c.parts[fp.rename(r, add)].net.get(num)
                if not n or not n0 or n in FREE or n0 in t["planes"]:
                    continue
                far = [q for q in pads[n] if q[2] != k]
                if far:
                    q = min(far, key=lambda q: math.hypot(q[0] - mid[0], q[1] - mid[1]))
                    want.setdefault(name, {}).setdefault(n0, {})[k] = fp.back(q[:2], t["size"], at, turn)
    return {name: {n: (sum(p[0] for p in d.values()) / len(d), sum(p[1] for p in d.values()) / len(d)) for n, d in w.items()} for name, w in want.items()}


def job(tile, c, F, seed, iters, ext=None):
    """The annealer's input for one tile, and the order of its parts."""
    ext = ext or {}
    refs = tile["parts"]
    index = {r: k for k, r in enumerate(refs)}
    nets, L, padno = {}, [], {}
    for r in refs:
        for p in c.parts[r].type.pins:
            n = c.parts[r].net.get(p.num)
            if n and n not in FREE and n not in tile["planes"]:
                nets.setdefault(n, set()).add(r)
    live = {n: k for k, n in enumerate(sorted(n for n, s in nets.items() if len(s) > 1 or n in ext))}
    for r in refs:
        f = F[sch.foot(c.parts[r].type)]
        court = tile["court"].get(r, f["court"])
        m = tile["margin"].get(r, 0.0)
        x, y, rot = tile["fixed"].get(r, (-999, -999, 0))
        L.append("%d %.3f %.3f %.3f %.3f %.3f %.3f %d %d" % (r in tile["fixed"], court[0] - m, court[1] - m, court[2] + m, court[3] + m, x, y, rot // 90, len(f["pads"])))
        for k, (num, px, py, w, h, *_) in enumerate(f["pads"]):
            padno.setdefault((r, num), []).append(k)
            L.append("%.4f %.4f %.4f %.4f %d" % (px, py, w, h, live.get(c.parts[r].net.get(num), -1)))
    for x0, y0, x1, y1 in tile["keepouts"]:
        L.append("1 %.3f %.3f %.3f %.3f 0 0 0 0" % (x0, y0, x1, y1))
    virtual = [(live[n], x, y) for n, (x, y) in sorted(ext.items()) if n in live]
    for k, x, y in virtual:
        L.append("1 0 0 0 0 %.3f %.3f 0 1\n0 0 0 0 %d" % (x, y, k))
    for n in sorted(live, key=live.get):
        alone = 0.25 if len(nets[n]) == 1 else 1.0
        w = alone * next((v for k, v in tile["weights"].items() if fnmatch.fnmatchcase(n, k)), 1.0)
        nets[n] = w
    head = "%.3f %.3f %.3f %.3f %d %g\n%d" % (*tile["region"], seed, iters, len(refs) + len(tile["keepouts"]) + len(virtual))
    springs = []
    for a, pa, b, pb, w in tile["springs"]:
        ks = padno[(b, pb)]
        springs.append("%d %d %d %d %.3f" % (index[a], padno[(a, pa)][0], index[b], ks[len(ks) // 2], w))
    targets = ["%d %d %.3f %.3f %.3f" % (index[a], padno[(a, pa)][0], x, y, w) for a, pa, x, y, w in tile["targets"]]
    out = [head] + L + [str(len(live))] + ["%.3f" % nets[n] for n in sorted(live, key=live.get)] + [str(len(springs))] + springs + [str(len(targets))] + targets
    return "\n".join(out) + "\n", refs


def run(text):
    r = subprocess.run([EXE], input=text, text=True, capture_output=True, check=True)
    rows = r.stdout.splitlines()
    cost, over, out = map(float, rows[0].split())
    return cost, over, out, [tuple(float(v) for v in x.split()) for x in rows[1:]]


def court(t, c, F, r, x, y, rot):
    q = t["court"].get(r, F[sch.foot(c.parts[r].type)]["court"])
    for _ in range(rot // 90 % 4):
        q = (q[1], -q[2], q[3], -q[0])
    return x + q[0], y + q[1], x + q[2], y + q[3]


def main():
    import tiles
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seeds = int(sys.argv[sys.argv.index("--seeds") + 1]) if "--seeds" in sys.argv else 24
    if "--seeds" in sys.argv:
        args.remove(str(seeds))
    iters = 400000 if "--long" in sys.argv else 80000
    os.makedirs(os.path.dirname(EXE), exist_ok=True)
    src = os.path.join(HERE, "anneal.cpp")
    if not os.path.exists(EXE) or os.path.getmtime(EXE) < os.path.getmtime(src):
        subprocess.run(["g++", "-O3", "-march=native", "-o", EXE, src], check=True)
    c, F = circuit(), footprints()
    defs = tiles.tiles(c)
    ans = json.load(open(ANSWERS)) if os.path.exists(ANSWERS) else {}
    todo = []
    for name, t in defs.items():
        key = hashlib.sha256(job(t, c, F, 0, 0)[0].encode()).hexdigest()[:16]
        if name in args or (not args and ans.get(name, {}).get("key") != key):
            todo.append((name, t, key))
    if "--all" in sys.argv:
        todo = [(name, t, hashlib.sha256(job(t, c, F, 0, 0)[0].encode()).hexdigest()[:16]) for name, t in defs.items()]
    if "--keep" in sys.argv:
        bad = 0
        for name, t, key in todo:
            at = {r: list(q) for r, q in ans[name]["at"].items()}
            at.update({r: [round(q[0], 3), round(q[1], 3), q[2]] for r, q in t["fixed"].items() if r not in at})      # a new part has its place by hand
            if set(at) != set(t["parts"]):
                print("%-10s has other parts than before: solve it" % name); bad += 1; continue
            moved = [r for r, q in t["fixed"].items() if [round(v, 3) for v in q[:2]] + [q[2]] != at[r]]
            at.update({r: [round(q[0], 3), round(q[1], 3), q[2]] for r, q in t["fixed"].items()})
            box = {r: court(t, c, F, r, *q) for r, q in at.items()}
            hit = [(a, b) for a in box for b in box if a < b and min(box[a][2], box[b][2]) - max(box[a][0], box[b][0]) > 0.011 and min(box[a][3], box[b][3]) - max(box[a][1], box[b][1]) > 0.011]
            print("%-10s kept; turned or moved: %s; boxes round courtyards that meet (DRC judges their true shapes): %s" % (name, " ".join(moved) or "none", hit or "none"))
            ans[name] = dict(key=key, cost=ans[name]["cost"], at=at)
        if not bad:
            json.dump(ans, open(ANSWERS, "w"), indent=1, sort_keys=True)
        return 1 if bad else 0
    ext = outside(defs, ans, c, F)
    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() - 2) as ex:
        fut = {(name, s): ex.submit(run, job(t, c, F, s + 1, iters, ext.get(name))[0]) for name, t, _ in todo for s in range(seeds)}
    bad = 0
    for name, t, key in todo:
        best = min((fut[(name, s)].result() for s in range(seeds)), key=lambda r: (r[1] > 1e-3 or r[2] > 1e-3, r[1] + r[2] if r[1] > 1e-3 or r[2] > 1e-3 else 0, r[0]))
        cost, over, out, rows = best
        fx = [(r, court(t, c, F, r, *t["fixed"][r])) for r in t["fixed"]]
        clash = [(a, b) for i, (a, qa) in enumerate(fx) for b, qb in fx[i + 1:] if min(qa[2], qb[2]) - max(qa[0], qb[0]) > 1e-3 and min(qa[3], qb[3]) - max(qa[1], qb[1]) > 1e-3]
        if clash:
            print("%-8s parts fixed on top of each other: %s" % (name, clash))
        ok = over < 1e-3 and out < 1e-3 and not clash
        bad += not ok
        ans[name] = dict(key=key, cost=round(cost, 2), at={r: [round(x, 3), round(y, 3), int(k) * 90] for r, (x, y, k) in zip(t["parts"], rows)})
        print("%-8s %3d parts  cost %8.2f  overlap %.3f  outside %.3f%s" % (name, len(t["parts"]), cost, over, out, "" if ok else "   NOT LEGAL"))
    json.dump(ans, open(ANSWERS, "w"), indent=1, sort_keys=True)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
