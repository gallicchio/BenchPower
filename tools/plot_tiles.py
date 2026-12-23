#!/usr/bin/env python3
"""Draw solved tiles (gen/place/tiles.json) to look at:  python3 tools/plot_tiles.py usba usbc ... -> build/tiles_<names>.png"""
import json, os, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "gen", "place"), os.path.join(ROOT, "gen"), HERE]
import matplotlib                                                                                          # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                                                            # noqa: E402
from matplotlib.patches import Rectangle                                                                   # noqa: E402
import sch, solve, tiles                                                                                   # noqa: E402


def turn(x0, y0, x1, y1, rot):
    for _ in range(rot // 90 % 4):
        x0, y0, x1, y1 = y0, -x1, y1, -x0
    return x0, y0, x1, y1


def main():
    names = sys.argv[1:]
    c, F = solve.circuit(), solve.footprints()
    T, ans = tiles.tiles(c), json.load(open(solve.ANSWERS))
    scale = 0.36
    fig, axes = plt.subplots(1, len(names), figsize=(sum(T[n]["size"][0] for n in names) * scale + 1, max(T[n]["size"][1] for n in names) * scale + 0.6), squeeze=False,
                             width_ratios=[T[n]["size"][0] for n in names])
    cm = plt.get_cmap("tab20")
    for ax, n in zip(axes[0], names):
        t = T[n]
        ax.add_patch(Rectangle((0, 0), *t["size"], fill=False, lw=1.5))
        for x0, y0, x1, y1 in t["keepouts"]:
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, color="#eeeeaa"))
        for r, (x, y, rot) in ans[n]["at"].items():
            f = F[sch.foot(c.parts[r].type)]
            q = turn(*t["court"].get(r, f["court"]), rot)
            ax.add_patch(Rectangle((x + q[0], y + q[1]), q[2] - q[0], q[3] - q[1], fill=False, ec="k" if r in t["fixed"] else "#888888", lw=0.7))
            for num, px, py, w, h, *_ in f["pads"]:
                p = turn(px - w / 2, py - h / 2, px + w / 2, py + h / 2, rot)
                net = c.parts[r].net.get(num)
                col = "#bbbbbb" if net in solve.FREE else ("#ffffff" if net is None else cm(zlib.crc32(net.encode()) % 20))
                ax.add_patch(Rectangle((x + p[0], y + p[1]), p[2] - p[0], p[3] - p[1], fc=col, ec="k", lw=0.2))
            ax.text(x + (q[0] + q[2]) / 2, y + (q[1] + q[3]) / 2, r, fontsize=5, ha="center", va="center", rotation=0 if q[2] - q[0] >= q[3] - q[1] else 90)
        ax.set_xlim(-0.5, t["size"][0] + 0.5); ax.set_ylim(t["size"][1] + 1.5, -0.5); ax.set_aspect("equal"); ax.set_title(n, fontsize=8); ax.tick_params(labelsize=5)
    fig.tight_layout()
    out = os.path.join(ROOT, "build", "tiles_%s.png" % "_".join(names))
    fig.savefig(out, dpi=110)
    print(out)


if __name__ == "__main__":
    main()
