#!/usr/bin/env python3
"""Voids of the plane layers: every connected area without the plane's copper, by its size.  voids.py LAYER NET [min_mm]"""
import sys, numpy as np
from scipy import ndimage
import ras
layer, net = sys.argv[1], sys.argv[2].split(","); mn = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
px = 20; box = (0, 0, 200, 150)
cu = ras.raster(layer, box, px, nets=set(net), tracks=False, pads=False, vias=False)
print(layer, net, "copper %.0f mm2" % (cu.sum()/px/px))
lab, n = ndimage.label(~cu)
sl = ndimage.find_objects(lab)
rows = []
for i, s in enumerate(sl):
    h = (s[0].stop-s[0].start)/px; w = (s[1].stop-s[1].start)/px
    if max(h, w) >= mn:
        a = (lab[s] == i+1).sum()/px/px
        rows.append((max(h, w), w, h, a, s[1].start/px, s[0].start/px, s[1].stop/px, s[0].stop/px))
for r in sorted(rows, reverse=True)[:60]:
    print("  void %5.1f x %5.1f mm, area %7.1f mm2, at (%.1f, %.1f)-(%.1f, %.1f)" % (r[1], r[2], r[3], r[4], r[5], r[6], r[7]))
print("  %d voids in all, %d of %.1f mm and more" % (n, len(rows), mn))
