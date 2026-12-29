#!/usr/bin/env python3
"""The pictures of README.md and the schematic's PDF, made from the files as they are.

    python3 tools/readme_figures.py             all of them (some 8 minutes, nearly all of it the renders)
    python3 tools/readme_figures.py pdf         the schematic's PDF alone, with nothing but KiCad: a step of build.py
    python3 tools/readme_figures.py sch         the schematic's: its PDF, and USB port 5 as a picture
    python3 tools/readme_figures.py render      the board in 3D: tools/render_3d.py (Blender and FreeCAD)
    python3 tools/readme_figures.py blocks      the block diagram
    python3 tools/readme_figures.py map         the top view with its connectors named, from the last render
    python3 tools/readme_figures.py sim         the heat map and the USB eyes, computed again (sim/thermal.py, sim/field/eyes.py) and drawn

Needs poppler's pdftoppm, and Pillow, numpy and matplotlib ($BENCHPOWER_EM's Python, or the environment "em"). Writes docs/BenchPower_schematic.pdf and
docs/images/. The pictures are no step of build.py: run it when the board has changed.
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import board_info as BI, kienv                                                                             # noqa: E402
EM = os.environ.get("BENCHPOWER_EM") or os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
OUT, WORK, FULL = os.path.join(ROOT, "docs", "images"), os.path.join(ROOT, "build", "figures"), os.path.join(ROOT, "build", "render3d", "full")
PDF = os.path.join(ROOT, "docs", BI.NAME + "_schematic.pdf")
WINDOW = ("usbc", (17, 47, 673, 290))                                                                      # the sheet, and the window on it in mm: USB port 5
INK, SOFT, PAPER, BLUE, ORANGE, AQUA, VIOLET = "#191919", "#5c5c5c", "#ffffff", "#257de0", "#f47230", "#00b894", "#6a4ce2"


def pdf():
    """The PDF was made by hand with the pictures until 2026-12-23, and then showed the values of the day before."""
    root = os.path.join(BI.HW, BI.NAME + ".kicad_sch")
    kienv.run_cli(["sch", "export", "pdf", "-o", PDF, root])
    raw, stamp = open(PDF, "rb").read(), BI.DATE.replace("-", "").encode()                                 # the revision's day for the hour of plotting: the same sheets give the same file
    open(PDF, "wb").write(re.sub(rb"(/(?:Creation|Mod)Date ?\(D:)[\d:]+", lambda m: m.group(1) + stamp + b"000000", raw))
    return root


def schematic():
    root = pdf()
    pages = dict(re.findall(r'"Sheetfile" "(\w+)\.kicad_sch".*?\(page "(\d+)"\)', open(root).read(), re.S))
    (sheet, box), k = WINDOW, 450 / 25.4
    subprocess.check_call(["pdftoppm", "-r", "450", "-f", pages[sheet], "-l", pages[sheet], "-png", "-singlefile", "-x", str(int(box[0] * k)), "-y", str(int(box[1] * k)),
                           "-W", str(int((box[2] - box[0]) * k)), "-H", str(int((box[3] - box[1]) * k)), PDF, os.path.join(WORK, "schematic_port")])
    subprocess.check_call([EM, os.path.abspath(__file__), "--shrink", "schematic_port", "2200"])           # plotted fine and scaled down: directly, thin and bold lines come out alike
    return "the schematic, %d pages" % (len(pages) + 1)


def shrink(name, width):
    """At the width asked for, with 256 colours: a tenth of the bytes, nothing to see of it."""
    from PIL import Image
    im = Image.open(os.path.join(WORK, name + ".png")).convert("RGB")
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    im.quantize(256, dither=Image.Dither.NONE).save(os.path.join(OUT, name + ".png"), optimize=True)


def font(px, bold=False):
    from PIL import ImageFont
    want = "Inter:" + ("semibold" if bold else "regular")
    return ImageFont.truetype(subprocess.run(["fc-match", "-f", "%{file}", want], capture_output=True, text=True).stdout, px)


def blocks():
    """How the unit works, as a drawing of ten boxes."""
    o = []; W, H = 1200, 590; X = (24, 236, 474, 790); BW = (160, 186, 214, 372)
    esc = lambda t: t.replace("&", "&amp;")

    def box(col, y, colour, title, sub="", h=76):
        x, w = X[col], BW[col]
        o.append('<rect x="%d" y="%d" width="%d" height="%d" rx="9" fill="#fff" stroke="%s" stroke-width="2.5"/>' % (x, y, w, h, colour))
        o.append('<text x="%d" y="%d" class="t">%s</text>' % (x + w / 2, y + (h / 2 + 6 if not sub else 32), esc(title)))
        if sub:
            o.append('<text x="%d" y="%d" class="s">%s</text>' % (x + w / 2, y + 55, esc(sub)))

    def wire(pts, colour, dash=False, both=False):
        o.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.5"%s marker-end="url(#%s)"%s/>' % (" ".join("%g,%g" % q for q in pts), colour, ' stroke-dasharray="2 5" stroke-linecap="round"' if dash else "",
                 "a" + colour[1:], ' marker-start="url(#a%s)"' % colour[1:] if both else ""))
    A, B, C, D, E = 34, 142, 250, 358, 480
    m = lambda y: y + 38
    # power below, data above, control dotted
    wire([(X[0] + BW[0], m(A)), (X[1] - 3, m(A))], VIOLET, both=True); wire([(X[1] + BW[1], m(A)), (X[2] - 3, m(A))], BLUE, both=True); wire([(X[2] + BW[2], m(A)), (X[3] - 3, m(A))], BLUE, both=True)
    wire([(X[2] + 170, A + 76), (X[2] + 170, m(B)), (X[3] - 3, m(B))], BLUE, both=True); wire([(X[2] + 60, A + 76), (X[2] + 60, C - 3)], BLUE, both=True)
    wire([(X[2] + BW[2], m(C)), (X[3] - 3, m(C))], AQUA, both=True)
    wire([(X[0] + BW[0], m(E)), (X[1] - 3, m(E))], ORANGE); wire([(X[1] + BW[1], m(E)), (X[3] - 3, m(E))], ORANGE)
    wire([(X[2] + 60, m(E)), (X[2] + 60, D + 79)], ORANGE); wire([(745, m(E)), (745, m(D) + 14), (X[3] - 3, m(D) + 14)], ORANGE)
    wire([(X[2] + BW[2], m(D)), (712, m(D)), (712, m(A) + 20), (X[3] - 3, m(A) + 20)], ORANGE); wire([(X[3] + BW[3], m(D)), (1184, m(D)), (1184, m(A)), (X[3] + BW[3] + 3, m(A))], ORANGE)
    wire([(766, m(C)), (766, m(A) - 20), (X[3] - 3, m(A) - 20)], AQUA, dash=True); wire([(766, m(C)), (766, m(D) - 14), (X[3] - 3, m(D) - 14)], AQUA, dash=True); wire([(766, m(D) - 14), (766, m(E) - 20), (X[3] - 3, m(E) - 20)], AQUA, dash=True)
    o.append('<path d="M %d 12 V 134 H 12" fill="none" stroke="#c2334d" stroke-width="2.5" stroke-dasharray="9 7"/>' % (X[1] + BW[1] / 2))
    o.append('<text x="14" y="160" class="n" fill="#c2334d">Galvanic isolation: the PC\'s ground</text><text x="14" y="180" class="n" fill="#c2334d">is not joined to the bench\'s</text>')
    box(0, A, VIOLET, "Bench PC", "one USB cable"); box(1, A, VIOLET, "USB isolator", "480 Mbit/s"); box(2, A, BLUE, "Four USB hubs", "480 Mbit/s")
    box(2, C, AQUA, "Controller", "RP2354A, text commands"); box(2, D, ORANGE, "5 V converter", "8 A for the ports")
    box(0, E, ORANGE, "12 V supply", "up to 20 A"); box(1, E, ORANGE, "Input guard", "fuse, diode, cut-off")
    box(3, A, BLUE, "8 USB ports", "each: fuse, meter, data switch"); box(3, B, BLUE, "2 debug probes", "SWD and UART each"); box(3, C, AQUA, "16 voltage inputs, 8 contacts, 2 Qwiic", "to read a board and press its buttons")
    box(3, D, ORANGE, "4 programmable supplies", "0.8 to 20 V, 5 A, 60 W each; also feed USB 5 to 8"); box(3, E, ORANGE, "8 switched outputs, 12 V", "3 A each: fuse and meter")
    o.append('<text x="%d" y="%d" class="n" fill="%s">dotted: on, off, limits, readings</text>' % (X[1] - 6, m(C) + 5, SOFT))
    heads = "".join('<marker id="a%s" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="%s"/></marker>' % (c[1:], c) for c in (BLUE, ORANGE, AQUA, VIOLET))
    open(os.path.join(OUT, "blocks.svg"), "w").write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" font-family="Inter, \'Segoe UI\', Helvetica, Arial, sans-serif"><style>.t{font-size:19px;font-weight:600;text-anchor:middle;fill:%s}'
             '.s{font-size:15px;text-anchor:middle;fill:%s}.n{font-size:15px}</style><defs>%s</defs><rect width="%d" height="%d" rx="14" fill="#fff"/>\n%s\n</svg>\n' % (W, H, INK, SOFT, heads, W, H, "\n".join(o)))
    return "blocks"


def places():
    """Every part's place on the board, mm from its upper left corner."""
    r = {}
    for b in re.split(r"\n\t\(footprint ", open(BI.PCB).read())[1:]:
        x, y = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)", b).groups(); r[re.search(r'"Reference" "([^"]+)"', b)[1]] = (float(x) - 50, float(y) - 30)
    return r


def top(fade=False):
    """The straight view of the last render, and how to get from millimetres to its pixels (VIEWS in tools/render_3d.py)."""
    from PIL import Image
    import render_3d as R
    v = R.VIEWS["render_top"]; im = Image.open(os.path.join(FULL, "render_top.png")).convert("RGBA"); k = v["size"][0] / v["width"]
    assert im.size == tuple(v["size"])
    x0, y0 = im.width / 2 - v["target"][0] * k, im.height / 2 + v["target"][1] * k
    return im, k, lambda x, y: (x0 + x * k, y0 + y * k)


def name_connectors():
    """The top view with a coloured bar along each group of connectors and its name and limits beside it."""
    from PIL import Image, ImageDraw
    im, k, at = top(); P = places(); L, T, RT, B = 430, 175, 400, 170
    c = Image.new("RGBA", (im.width + L + RT, im.height + T + B), PAPER); c.alpha_composite(im, (L, T)); d = ImageDraw.Draw(c)
    at_ = lambda x, y: (at(x, y)[0] + L, at(x, y)[1] + T); big, small = font(46, True), font(37)

    def group(side, refs, colour, title, *more, reach=5.5):
        q = [P[r] for r in refs]; i = side in "LR"; reach = 4.2 if side == "L" else reach; lo, hi = min(p[i] for p in q) - reach, max(p[i] for p in q) + reach
        edge = dict(L=-3.5, R=203.5, T=-3.5, B=154.5)[side]
        if refs[0] == "J200":
            lo, hi, edge = P["J200"][0] - 5, P["J200"][0] + 12.5, -10.5
        if side in "LR":
            (x, y0), (_, y1) = at_(edge, lo), at_(edge, hi); d.rounded_rectangle([x - 6, y0, x + 6, y1], 6, fill=colour)
            h = 56 + 46 * len(more); y = (y0 + y1 - h) / 2; tx, an = (x - 24, "ra") if side == "L" else (x + 24, "la")
        else:
            (x0, y), (x1, _) = at_(lo, edge), at_(hi, edge); d.rounded_rectangle([x0, y - 6, x1, y + 6], 6, fill=colour)
            h = 56 + 46 * len(more); tx, an = (x0 + x1) / 2, "ma"; y = y - 20 - h if side == "T" else y + 16
        d.text((tx, y), title, INK, big, anchor=an)
        for n, m in enumerate(more):
            d.text((tx, y + 56 + 46 * n), m, SOFT, small, anchor=an)
    group("T", ["J2%d00" % n for n in range(1, 9)], ORANGE, "Eight 12 V outputs", "3 A each, 8 A together, each switched and measured", reach=6)
    group("T", ["J200"], ORANGE, "12 V in", "20 A")
    group("R", ["J3%d0%d" % (n, m) for n in range(1, 5) for m in (0, 1)], ORANGE, "Four supplies", "0.8 to 20 V, set", "by software", "5 A, 60 W each", "screw terminal", "and jack")
    group("B", ["J1%d00" % n for n in range(1, 5)], BLUE, "USB-A, ports 1 to 4", "5 V, 1.5 A (2 A by command)", reach=8)
    group("B", ["J1%d00" % n for n in range(5, 9)], BLUE, "USB-C, ports 5 to 8", "5 V, 3 A, or what a supply gives, up to 20 V", reach=6)
    group("L", ["J100"], VIOLET, "To the PC", "the only link:", "isolated USB")
    group("L", ["J350", "J351"], VIOLET, "Debug probe 1", "SWD and UART")
    group("L", ["J400", "J401"], VIOLET, "Debug probe 2", "SWD and UART")
    group("L", ["J720", "J721"], VIOLET, "Two Qwiic buses", "I2C at 3.3 V")
    group("L", ["J300", "J301"], VIOLET, "Its controller", "SWD and UART")

    def inside(x0, y0, x1, y1, text, tx, ty):
        a, b = at_(x0, y0), at_(x1, y1); d.rounded_rectangle([*a, *b], 16, outline=AQUA, width=7)
        x, y = at_(tx, ty); w = d.textlength(text, font(37, True)); d.rounded_rectangle([x - w / 2 - 18, y - 30, x + w / 2 + 18, y + 30], 14, fill=PAPER, outline=AQUA, width=5); d.text((x, y), text, INK, font(37, True), anchor="mm")
    inside(76.5, 35, 119.5, 63.8, "16 voltage inputs, ±35 V", 98, 33.5)
    inside(85, 65.5, 116.5, 90, "8 floating contacts", 100.7, 90)
    d.ellipse([at_(70.6, 60)[0] - 48, at_(70.6, 60)[1] - 48, at_(70.6, 60)[0] + 48, at_(70.6, 60)[1] + 48], outline=AQUA, width=7)
    x, y = at_(63.5, 70); w = d.textlength("ALL OFF button", font(37, True)); d.rounded_rectangle([x - w / 2 - 18, y - 30, x + w / 2 + 18, y + 30], 14, fill=PAPER, outline=AQUA, width=5); d.text((x, y), "ALL OFF button", INK, font(37, True), anchor="mm")
    c.convert("RGB").save(os.path.join(OUT, "connectors.webp"), quality=88, method=6)


def heat():
    """sim/thermal.py's temperatures of the top, laid over the board: one hue, stronger where it is hotter."""
    import numpy as np
    from PIL import Image, ImageDraw
    D = np.load(os.path.join(ROOT, "build", "heat.npz")); T, chips = D["top"], dict(zip(D["chips"], D["junction"])); P = places()
    im, k, at = top(); g = Image.new("RGBA", im.size, PAPER); g.alpha_composite(im); g = np.asarray(g.convert("L"), np.float32)
    base = 255 - (255 - g) * 0.42                                                                           # the board pale and grey, for the colour to stand out
    x0, y0 = at(0, 0); x1, y1 = at(200, 150); lay = np.full(im.size[::-1], np.nan, np.float32)
    t = np.where(np.isnan(T), np.nanmin(T), T); big = np.asarray(Image.fromarray(t).resize((round(x1 - x0), round(y1 - y0)), Image.BICUBIC)); lay[round(y0):round(y0) + big.shape[0], round(x0):round(x0) + big.shape[1]] = big
    LO, HI = 25.0, 110.0; ramp = np.array([[255, 255, 255], [253, 208, 172], [244, 134, 72], [205, 62, 20], [110, 22, 6]], np.float32)

    def colour(v):
        u = np.clip((v - LO) / (HI - LO), 0, 1) * (len(ramp) - 1); i = np.minimum(u.astype(int), len(ramp) - 2); f = (u - i)[..., None]
        return ramp[i] * (1 - f) + ramp[i + 1] * f
    ok = ~np.isnan(lay) & (np.asarray(im.getchannel("A")) > 128); rgb = np.repeat(base[..., None], 3, 2)
    rgb[ok] = rgb[ok] * colour(lay[ok]) / 255
    c = Image.new("RGB", (im.width + 260, im.height), PAPER); c.paste(Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)), (0, 0)); d = ImageDraw.Draw(c); big, small = font(42, True), font(36)
    names = {"U210": ("5 V converter", -21, 15), "U3100": ("supply 1", -27, 0), "U3200": ("supply 2", -27, 0), "U3300": ("supply 3", -27, 0)}
    for ref, (name, dx, dy) in names.items():
        a, b = at(*P[ref]), at(P[ref][0] + dx, P[ref][1] + dy); s = "%s  %.0f °C" % (name, chips[ref]); w = d.textlength(s, big)
        d.line([a, b], INK, 4); d.ellipse([a[0] - 9, a[1] - 9, a[0] + 9, a[1] + 9], fill=PAPER, outline=INK, width=4)
        d.rounded_rectangle([b[0] - w - 16, b[1] - 32, b[0] + 16, b[1] + 32], 12, fill=PAPER, outline="#b8b8b8", width=2); d.text((b[0] - w / 2, b[1]), s, INK, big, anchor="mm")
    x, h0, h1 = im.width + 40, 330, im.height - 330
    for y in range(h0, h1):
        d.line([x, y, x + 40, y], tuple(int(q) for q in colour(np.array(HI - (HI - LO) * (y - h0) / (h1 - h0)))))
    d.rectangle([x, h0, x + 40, h1], outline="#b8b8b8")
    for v in (30, 50, 70, 90, 110):
        d.text((x + 56, h0 + (HI - v) / (HI - LO) * (h1 - h0)), "%d °C" % v, SOFT, small, anchor="lm")
    c = c.crop((0, 20, c.width, c.height)); c.resize((1700, round(c.height * 1700 / c.width)), Image.LANCZOS).save(os.path.join(OUT, "heat.webp"), quality=88, method=6)


def eyes():
    """The USB links' eyes against the standard's template at a plug: small multiples on one scale."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt, numpy as np
    from matplotlib import font_manager as fm
    for s in ("regular", "semibold"):
        fm.fontManager.addfont(subprocess.run(["fc-match", "-f", "%{file}", "Inter:" + s], capture_output=True, text=True).stdout)
    plt.rcParams.update({"font.family": ["Inter", "DejaVu Sans"], "font.size": 11, "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT, "axes.edgecolor": "#b8b8b8"})
    D = np.load(os.path.join(ROOT, "build", "eyes.npz"), allow_pickle=True); (cut, high) = D["plug"]
    show = [("isolator to the PC's plug, usual", "At the PC's plug"), ("hub to USB2, usual", "At USB 2, usual chips"), ("hub to USB2, most", "At USB 2, every capacitance at its limit")]
    f, ax = plt.subplots(1, 3, figsize=(13, 3.9), sharey=True)
    for a, (n, title) in zip(ax, show):
        w = D[n] * 1e3; x = np.arange(w.shape[1]) / w.shape[1]
        a.fill([cut[1], cut[2], cut[3], cut[4], cut[3], cut[2]], [q * high * 1e3 for q in (0, 1, 1, 0, -1, -1)], color="#e2e2e2", lw=0)
        a.plot(x, w[::2].T, color=BLUE, alpha=0.05, lw=1.4)
        a.text(0.5, 0, "the standard's\nkeep-out", ha="center", va="center", color=SOFT, fontsize=10.5)
        a.set_title(title, fontsize=12.5, fontweight="semibold", loc="left", color=INK); a.set_xlim(0, 1); a.set_ylim(-460, 460); a.set_xlabel("time, in bits of 2.08 ns"); a.set_yticks([-400, -200, 0, 200, 400]); a.set_xticks([0, 0.5, 1])
        for s in ("top", "right"):
            a.spines[s].set_visible(False)
        a.tick_params(length=0)
    ax[0].set_ylabel("D+ less D−, mV"); f.tight_layout(w_pad=2.5); f.savefig(os.path.join(OUT, "usb_eyes.png"), dpi=130, facecolor=PAPER); plt.close(f)


def simulate():
    """sim/'s two figures' data: thermal.py exits 1 for a room of 40 C, where the firmware is meant to stop everything; what counts here is that it wrote its data."""
    data = [os.path.join(ROOT, "build", n) for n in ("heat.npz", "eyes.npz")]
    [os.path.exists(p) and os.remove(p) for p in data]
    with ThreadPoolExecutor(2) as pool:
        out = list(pool.map(lambda s: subprocess.run([EM, os.path.join(ROOT, "sim", s), "--plot"], capture_output=True, text=True), ("thermal.py", os.path.join("field", "eyes.py"))))
    for p, o in zip(data, out):
        if not os.path.exists(p):
            raise SystemExit("no %s: %s" % (os.path.basename(p), (o.stdout + o.stderr)[-1500:]))


def own(step):
    subprocess.check_call([EM, os.path.abspath(__file__), "--" + step]); return step


def main(what):
    os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    if what[:1] == ["--shrink"]:
        return shrink(what[1], int(what[2]))
    if what and what[0] in ("--map", "--heat", "--eyes"):
        return {"--map": name_connectors, "--heat": heat, "--eyes": eyes}[what[0]]()
    if what == ["pdf"]:
        return pdf()
    what = what or ["sch", "blocks", "render", "map", "sim"]
    if "blocks" in what:
        blocks()
    if "sch" in what:
        print(schematic())
    if "render" in what:
        subprocess.check_call([sys.executable, os.path.join(HERE, "render_3d.py")])
    if "sim" in what:
        simulate()
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(own, (["map"] if "map" in what else []) + (["heat", "eyes"] if "sim" in what else [])))
    for f in sorted(os.listdir(OUT)):
        print("  docs/images/%-24s %4d kB" % (f, os.path.getsize(os.path.join(OUT, f)) // 1024))


if __name__ == "__main__":
    main(sys.argv[1:])
