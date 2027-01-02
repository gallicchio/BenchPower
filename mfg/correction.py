#!/usr/bin/env python3
"""What goes back to JLCPCB with a rejected production file:  python3 mfg/correction.py

Writes mfg/production_2027-01-01/BenchPower_correction.zip: the uploaded files, byte for byte, in case an upload there replaces the order's, with CORRECTION.txt and
CORRECTION.png; and prints the note for the box on their page, which takes about 500 characters. The places for tabs are held against every connector of the board.
"""
import os, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import production_file as P                                                  # finds a python with numpy, shapely and matplotlib by itself
import matplotlib; matplotlib.use("Agg")                                     # noqa: E402,E702
import matplotlib.pyplot as plt                                              # noqa: E402
from matplotlib.patches import Rectangle                                     # noqa: E402
from shapely.geometry import box                                             # noqa: E402
OUT = os.path.join(ROOT, "mfg", "production_2027-01-01")
W, H, GAP, RAIL = P.W, P.H, 2.0, 5.0
TABS = {"left": [(8, 42), (54, 62), (138, 147)], "right": [(3, 7.5), (108, 147)]}      # mm down from the top corner: where a tab may stand
NOTE = ("Do NOT produce this file. Rails and V-cuts are on the two 200 mm edges (top and bottom): wrong, connectors overhang there (XT60 by 7.8 mm, 8 DC jacks, 8 USB sockets). "
        "Remove them. Put rails on the two 150 mm edges (left and right) only, with a 2 mm routed gap and tabs, no V-cut. Change nothing else on the board. "
        "Tab positions: CORRECTION.txt and CORRECTION.png in the zip; its Gerbers are unchanged. Then send a new file to confirm.")
say = lambda v, to, last: (", ".join("%g %s %g" % (a, to, b) for a, b in v[:-1]) + last + "%g %s %g" % (v[-1][0], to, v[-1][1]))      # noqa: E731
TEXT = """BenchPower rev A (Y33): CORRECTION OF YOUR PRODUCTION FILE. The drawing is CORRECTION.png.

Please do NOT produce the file you sent. Please correct it and send a new one to confirm.
The Gerber and drill files in this zip are the same as in our order: nothing in them has changed.

1. THE RAILS ARE ON THE WRONG EDGES.
   - Remove both rails and both V-cuts from the two 200 mm edges (top and bottom). Connectors stand out over these edges:
     top: J200 (XT60) by 7.8 mm, J2100 to J2800 (DC jacks) by 0.6 mm; bottom: J1100 to J1800 (USB sockets) by 0.4 to 0.5 mm.
   - Put the rails on the two 150 mm edges (left and right) only, joined by tabs with a routed gap of 2 mm or more. No V-cut.
   - Left edge: tabs only at %s mm, measured down from the top left corner, seen from the top.
   - Right edge: tabs only at %s mm, measured down from the top right corner. J3101 to J3401 stand out by 1.3 mm there.

2. Please change nothing else. The filled and capped holes are right as they are.

If you cannot put the rails on the 150 mm edges, please ask us before you make anything.

----------------------------------------------------------------------------------------------------------------------
中文:

请不要按您发来的生产稿生产。请修改后重新发给我们确认。
本压缩包中的 Gerber 和钻孔文件与原订单完全相同，没有任何改动。

1. 工艺边加错了位置。
   - 请删除两条 200 mm 边（上边和下边）上的工艺边和 V-cut。这两条边上有连接器伸出板外：
     上边：J200（XT60）伸出 7.8 mm，J2100 至 J2800（DC 插座）伸出 0.6 mm；下边：J1100 至 J1800（USB 插座）伸出 0.4 至 0.5 mm。
   - 工艺边只能加在两条 150 mm 边（左边和右边）上，用锣槽加连接筋的方式连接，锣槽宽度不小于 2 mm，不要 V-cut。
   - 左边：连接筋只能放在从左上角向下（顶视图）%s mm 处。
   - 右边：连接筋只能放在从右上角向下（顶视图）%s mm 处。J3101 至 J3401 在这条边伸出 1.3 mm。

2. 其他内容请不要改动。树脂塞孔并盖帽的孔没有问题，请保持不变。

如果无法把工艺边加在 150 mm 边上，请在生产之前先与我们联系。
""" % (say(TABS["left"], "to", " and "), say(TABS["right"], "to", " and "), say(TABS["left"], "至", "、").replace(", ", "、"), say(TABS["right"], "至", "、"))


def board(ax, body, over):
    ax.add_patch(Rectangle((0, 0), W, H, fc="#e6efe6", ec="black", lw=1.2))
    names = {"J200": "XT60"}
    for r, b in body.items():
        x0, y0, x1, y1 = b.bounds
        if min(x0, y0, W - x1, H - y1) < 1:
            out = any(k == r for _, k in over)
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#b9c7dd" if out else "#dde3ec", ec="#35507a", lw=0.7))
            ax.text((x0 + x1) / 2, (y0 + y1) / 2, names.get(r, r), ha="center", va="center", fontsize=6.5, rotation=90 if x1 - x0 < 12 else 0)


def main():
    body, over = P.bodies(), P.overhangs(zipfile.ZipFile(P.UPLOAD).read("ASSEMBLY_NOTES.txt").decode())
    for e, spans in TABS.items():
        for a, b in spans:
            place = box(-9, H - b, 1, H - a) if e == "left" else box(W - 1, H - b, W + 9, H - a)
            hit = [r for r, s in body.items() if s.intersects(place)]
            assert not hit, "a tab at %g to %g mm on the %s edge meets %s" % (a, b, e, hit)
    assert len(NOTE) <= 500, len(NOTE)
    f, axes = plt.subplots(1, 2, figsize=(20, 9.2))
    bad, good = "#c0281c", "#1c7a35"
    for ax in axes:
        board(ax, body, over); ax.set_xlim(-27, W + 27); ax.set_ylim(-16, H + 20); ax.set_aspect("equal"); ax.axis("off")
    ax = axes[0]
    for y, t in ((H, H + RAIL), (-RAIL, 0)):
        ax.add_patch(Rectangle((0, y), W, RAIL, fc="#f3c1bb", ec=bad, lw=1.2, alpha=0.55)); ax.plot([-8, W + 8], [H if y == H else 0] * 2, color=bad, lw=2.2, ls=(0, (6, 3)))
    ax.text(60, H + 7.2, "rail and V-cut: REMOVE", color=bad, fontsize=13, ha="center"); ax.text(150, -10, "rail and V-cut: REMOVE", color=bad, fontsize=13, ha="center")
    ax.set_title("WRONG: your production file Y33", color=bad, fontsize=17, weight="bold")
    ax = axes[1]
    for x in (-GAP - RAIL, W + GAP):
        ax.add_patch(Rectangle((x, 0), RAIL, H, fc="#cfe8d4", ec=good, lw=1.2))
    for e, spans in TABS.items():
        for a, b in spans:
            ax.add_patch(Rectangle((-GAP if e == "left" else W, H - b), GAP, b - a, fc="#f0b429", ec="none"))
            x = -GAP - RAIL - 1.5 if e == "left" else W + GAP + RAIL + 1.5
            ax.text(x, H - (a + b) / 2, "%g to %g" % (a, b), fontsize=9, ha="right" if e == "left" else "left", va="center", color="#7a5200", weight="bold")
    ax.text(W / 2, H / 2 + 8, "rails on the two 150 mm edges only\n%g mm routed gap, tabs, no V-cut" % GAP, color=good, fontsize=14, ha="center", va="center")
    ax.text(W / 2, H / 2 - 12, "yellow: where tabs may stand,\nmm down from the top corner", color="#7a5200", fontsize=12, ha="center", va="center")
    ax.set_title("RIGHT: please make it like this", color=good, fontsize=17, weight="bold")
    f.suptitle("BenchPower rev A, seen from the top. Blue: connectors at the edges (with 0.5 mm of room round them)", fontsize=12, y=0.05)
    f.tight_layout(); f.savefig(os.path.join(OUT, "CORRECTION.png"), dpi=70); plt.close(f)
    open(os.path.join(OUT, "CORRECTION.txt"), "w", encoding="utf-8-sig").write(TEXT)
    mine = zipfile.ZipFile(P.UPLOAD); path = os.path.join(OUT, "BenchPower_correction.zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for n in mine.namelist():
            z.writestr(n, mine.read(n))
        for n in ("CORRECTION.txt", "CORRECTION.png"):
            z.write(os.path.join(OUT, n), n)
    z = zipfile.ZipFile(path)
    assert all(z.read(n) == mine.read(n) for n in mine.namelist()) and len(z.namelist()) == len(mine.namelist()) + 2
    print("%s: %d files as uploaded, and two; %.1f MB\nthe note, %d characters:\n%s" % (os.path.relpath(path, ROOT), len(mine.namelist()), os.path.getsize(path) / 1e6, len(NOTE), NOTE))


if __name__ == "__main__":
    main()
