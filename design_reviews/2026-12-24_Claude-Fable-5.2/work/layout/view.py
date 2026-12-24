#!/usr/bin/env python3
"""A picture of one copper layer, coloured by net, from big/layout/board.pkl.
   python3 -B view.py OUT.png x0 y0 x1 y1 LAYER [--px N] [--hi NET,NET] [--refs] [--nets] [--under LAYER] [--pins]"""
import pickle, sys, os, hashlib, colorsys, math
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
PKL = os.path.join(HERE, "..", "big", "layout", "board.pkl")
_D = None
def load():
    global _D
    if _D is None: _D = pickle.load(open(PKL, "rb"))
    return _D
FIX = {"GND": (150, 150, 150), "PC_GND": (120, 140, 170), "12V": (230, 60, 60), "5V": (240, 150, 40), "3V3": (230, 210, 60), "": (255, 0, 255)}
def col(net):
    if net in FIX: return FIX[net]
    h = int(hashlib.md5(net.encode()).hexdigest()[:6], 16)
    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, 0.55 + 0.4 * ((h >> 9) % 10) / 10.0, 0.75 + 0.25 * ((h >> 14) % 10) / 10.0)
    return (int(r * 255), int(g * 255), int(b * 255))
def arc_pts(a, m, b, n=16):
    ax, ay = a; bx, by = b; cx, cy = m
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    if abs(d) < 1e-9: return [a, b]
    ux = ((ax*ax+ay*ay)*(by-cy)+(bx*bx+by*by)*(cy-ay)+(cx*cx+cy*cy)*(ay-by))/d
    uy = ((ax*ax+ay*ay)*(cx-bx)+(bx*bx+by*by)*(ax-cx)+(cx*cx+cy*cy)*(bx-ax))/d
    r = math.hypot(ax-ux, ay-uy)
    t0 = math.atan2(ay-uy, ax-ux); t1 = math.atan2(cy-uy, cx-ux); t2 = math.atan2(by-uy, bx-ux)
    def norm(t): 
        while t < 0: t += 2*math.pi
        while t >= 2*math.pi: t -= 2*math.pi
        return t
    ccw = norm(t1 - t0) < norm(t2 - t0)
    sweep = norm(t2 - t0) if ccw else -norm(t0 - t2)
    return [(ux + r*math.cos(t0 + sweep*i/n), uy + r*math.sin(t0 + sweep*i/n)) for i in range(n+1)]
def render(out, x0, y0, x1, y1, layer, px=40, hi=None, refs=False, nets=False, under=None, pins=False, only=None, grid=None):
    D = load()
    Wp, Hp = int((x1-x0)*px), int((y1-y0)*px)
    im = Image.new("RGB", (Wp, Hp), (16, 16, 24))
    def T(p): return ((p[0]-x0)*px, (p[1]-y0)*px)
    def inb(bb): return not (bb[2] < x0 or bb[0] > x1 or bb[3] < y0 or bb[1] > y1)
    def bbox(pts):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; return (min(xs), min(ys), max(xs), max(ys))
    def draw_layer(dr, L, dim=1.0, outline_only=False):
        def c(net):
            r, g, b = col(net)
            if hi is not None and net not in hi: r, g, b = (r+3*60)//4, (g+3*60)//4, (b+3*60)//4
            return (int(r*dim), int(g*dim), int(b*dim))
        for z in sorted(D["zones"], key=lambda z: z["prio"]):
            if z["layer"] != L or (only and z["net"] not in only): continue
            for pts, holes in z["poly"]:
                if not inb(bbox(pts)): continue
                cc = c(z["net"]); cc = tuple(int(v*0.72) for v in cc)
                if outline_only: dr.line([T(p) for p in pts] + [T(pts[0])], fill=cc, width=1)
                else:
                    dr.polygon([T(p) for p in pts], fill=cc)
                    for h in holes: dr.polygon([T(p) for p in h], fill=(16, 16, 24))
        if outline_only: return
        for t in D["tracks"]:
            if t["layer"] != L or (only and t["net"] not in only): continue
            pts = arc_pts(t["a"], t["m"], t["b"]) if "m" in t else [t["a"], t["b"]]
            if not inb(bbox(pts)): continue
            w = max(1, int(round(t["w"]*px)))
            dr.line([T(p) for p in pts], fill=c(t["net"]), width=w)
            for p in pts:
                q = T(p); dr.ellipse([q[0]-w/2, q[1]-w/2, q[0]+w/2, q[1]+w/2], fill=c(t["net"]))
        for p in D["pads"]:
            if L not in p["layers"] or (only and p["net"] not in only): continue
            shp = p["shape"].get(L) or p["shape"][p["layers"][0]]
            for pts, holes in shp:
                if not inb(bbox(pts)): continue
                cc = c(p["net"]); cc = tuple(min(255, int(v*1.15)+15) for v in cc)
                dr.polygon([T(q) for q in pts], fill=cc, outline=(255, 255, 255))
        for v in D["vias"]:
            if only and v["net"] not in only: continue
            x, y = v["pos"]
            if not inb((x-1, y-1, x+1, y+1)): continue
            r = v["dia"]/2*px; q = T(v["pos"])
            dr.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=c(v["net"]), outline=(255, 255, 255))
    dr = ImageDraw.Draw(im)
    draw_layer(dr, layer)
    # holes
    for v in D["vias"]:
        q = T(v["pos"]); r = v["drill"]/2*px
        if -10 < q[0] < Wp+10 and -10 < q[1] < Hp+10: dr.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=(0, 0, 0))
    for p in D["pads"]:
        if p["drill"][0] > 0:
            q = T(p["pos"]); rx = p["drill"][0]/2*px; ry = p["drill"][1]/2*px
            if -200 < q[0] < Wp+200 and -200 < q[1] < Hp+200: dr.ellipse([q[0]-rx, q[1]-ry, q[0]+rx, q[1]+ry], fill=(0, 0, 0))
    if under:
        ov = Image.new("RGB", (Wp, Hp), (0, 0, 0)); d2 = ImageDraw.Draw(ov)
        draw_layer(d2, under, dim=1.0)
        im = Image.blend(im, ov, 0.35); dr = ImageDraw.Draw(im)
    try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(10, int(px*0.32)))
    except Exception: font = ImageFont.load_default()
    try: small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", max(8, int(px*0.2)))
    except Exception: small = font
    if pins or nets:
        for p in D["pads"]:
            if layer not in p["layers"]: continue
            x, y = p["pos"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                s = (p["num"] if pins else "") + ((":" if pins else "") + p["net"] if nets else "")
                dr.text(T((x, y)), s, fill=(255, 255, 255), font=small, anchor="mm", stroke_width=1, stroke_fill=(0, 0, 0))
    if refs:
        for f in D["fps"]:
            x, y = f["pos"]
            if x0 <= x <= x1 and y0 <= y <= y1:
                dr.text(T((x, y)), f["ref"], fill=(255, 255, 0), font=font, anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
    # scale ticks every mm (or grid)
    g = grid or (1 if (x1-x0) <= 30 else 5)
    xx = math.ceil(x0/g)*g
    while xx <= x1:
        q = T((xx, y0)); dr.line([q[0], 0, q[0], 6], fill=(255, 255, 255))
        if round(xx) % (5 if g == 1 else g*2) == 0 and abs(xx-round(xx)) < 1e-6: dr.text((q[0]+2, 6), "%g" % xx, fill=(255, 255, 255), font=small)
        xx += g
    yy = math.ceil(y0/g)*g
    while yy <= y1:
        q = T((x0, yy)); dr.line([0, q[1], 6, q[1]], fill=(255, 255, 255))
        if round(yy) % (5 if g == 1 else g*2) == 0 and abs(yy-round(yy)) < 1e-6: dr.text((8, q[1]-2), "%g" % yy, fill=(255, 255, 255), font=small)
        yy += g
    im.save(out)
    return out
if __name__ == "__main__":
    a = sys.argv[1:]
    def opt(k, d=None): return a[a.index(k)+1] if k in a else d
    out = a[0]; x0, y0, x1, y1 = map(float, a[1:5]); layer = a[5]
    hi = opt("--hi"); only = opt("--only")
    print(render(out, x0, y0, x1, y1, layer, px=int(opt("--px", 40)), hi=set(hi.split(",")) if hi else None, refs="--refs" in a, nets="--nets" in a, under=opt("--under"), pins="--pins" in a,
                 only=set(only.split(",")) if only else None))
