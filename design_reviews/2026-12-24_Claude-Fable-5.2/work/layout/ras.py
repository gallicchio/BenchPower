#!/usr/bin/env python3
"""Raster of copper of chosen nets on one layer, for measuring voids and necks.  Used by the other scripts."""
import pickle, os, math, numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
_D = None
def load():
    global _D
    if _D is None: _D = pickle.load(open(os.path.join(HERE, "..", "big", "layout", "board.pkl"), "rb"))
    return _D
def raster(layer, box, px, nets=None, zones=True, tracks=True, pads=True, vias=True, notnets=None):
    """True where copper of `nets` (None: any) on `layer`."""
    D = load(); x0, y0, x1, y1 = box
    Wp, Hp = int(round((x1-x0)*px)), int(round((y1-y0)*px))
    im = Image.new("1", (Wp, Hp), 0); dr = ImageDraw.Draw(im)
    def T(p): return ((p[0]-x0)*px, (p[1]-y0)*px)
    def ok(n): return (nets is None or n in nets) and not (notnets and n in notnets)
    if zones:
        for z in D["zones"]:
            if z["layer"] == layer and ok(z["net"]):
                for pts, holes in z["poly"]:
                    dr.polygon([T(p) for p in pts], fill=1)
                    for h in holes: dr.polygon([T(p) for p in h], fill=0)
    if tracks:
        for t in D["tracks"]:
            if t["layer"] == layer and ok(t["net"]):
                w = t["w"]*px; a, b = T(t["a"]), T(t["b"])
                dr.line([a, b], fill=1, width=max(1, int(round(w))))
                for q in (a, b): dr.ellipse([q[0]-w/2, q[1]-w/2, q[0]+w/2, q[1]+w/2], fill=1)
    if pads:
        for p in D["pads"]:
            if layer in p["layers"] and ok(p["net"]):
                shp = p["shape"].get(layer) or p["shape"][p["layers"][0]]
                for pts, holes in shp: dr.polygon([T(q) for q in pts], fill=1)
    if vias:
        for v in D["vias"]:
            if ok(v["net"]):
                q = T(v["pos"]); r = v["dia"]/2*px
                dr.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=1)
    return np.array(im, dtype=bool)
def holes(box, px):
    """True where a drilled hole is (vias and pads)."""
    D = load(); x0, y0, x1, y1 = box
    im = Image.new("1", (int(round((x1-x0)*px)), int(round((y1-y0)*px))), 0); dr = ImageDraw.Draw(im)
    for v in D["vias"]:
        q = ((v["pos"][0]-x0)*px, (v["pos"][1]-y0)*px); r = v["drill"]/2*px
        dr.ellipse([q[0]-r, q[1]-r, q[0]+r, q[1]+r], fill=1)
    for p in D["pads"]:
        if p["drill"][0] > 0:
            q = ((p["pos"][0]-x0)*px, (p["pos"][1]-y0)*px); rx, ry = p["drill"][0]/2*px, p["drill"][1]/2*px
            dr.ellipse([q[0]-rx, q[1]-ry, q[0]+rx, q[1]+ry], fill=1)
    return np.array(im, dtype=bool)
