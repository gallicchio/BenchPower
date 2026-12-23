#!/usr/bin/env python3
"""The root sheet, a block diagram: the control sheet on the left, the others in a column facing it.

A net between the control sheet and one other is a straight wire. A net on three sheets or more (the two I2C buses, the
all-off line, resets) is a vertical rail in the field between them, with a dot where a sheet joins it. A net between two
sheets of the column is a rail on the column's right. Each net is named once, by a small global label, so that KiCad's
name for it is the model's. Supplies are power symbols on every sheet and are not drawn here.
"""
import collections, re

G = 2.54
HUB = "control"
ORDER = ["power", "upstream", "probes", "usba", "usbc", "supplies", "out12", "inputs"]


def key(n):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", n)]


def plan(cross, x0=38.1, y0=50.8, hub_w=71.12, box_w=101.6):
    order = [s for s in ORDER if any(s in ss for ss in cross.values())]
    assert set().union(*cross.values()) <= set(order) | {HUB}, "a sheet the root does not know"
    one = {n: next(iter(ss - {HUB})) for n, ss in cross.items() if HUB in ss and len(ss) == 2}
    many = {n: ss for n, ss in cross.items() if HUB in ss and len(ss) > 2}
    side = {n: ss for n, ss in cross.items() if HUB not in ss}
    rails = sorted(many, key=key)
    y, boxes, ly, ry = y0, {}, {}, {}
    hub_y = {}
    for n in rails:                                         # the rails leave the control sheet above everything else
        hub_y[n] = y + G
        y += G
    y += 4 * G
    field = (len(rails) + 6) * G + 45.72
    xb = x0 + hub_w + field
    for s in order:
        left = [n for n in rails if s in many[n]] + sorted((n for n, t in one.items() if t == s), key=key)
        right = sorted((n for n, ss in side.items() if s in ss), key=key)
        for k, n in enumerate(left):
            ly[s, n] = y + (k + 1) * G
            if n in one:
                hub_y[n] = ly[s, n]
        for k, n in enumerate(right):
            ry[s, n] = y + (k + 1) * G
        h = (max(len(left), len(right), 6) + 1) * G
        boxes[s] = (xb, y, box_w, h)
        y += h + 5 * G
    xr = {n: xb - (len(rails) + 2 - k) * G for k, n in enumerate(rails)}
    xs = {n: xb + box_w + 25.4 + k * G for k, n in enumerate(sorted(side, key=key))}
    return dict(order=order, boxes=boxes, hub=(x0, y0, hub_w, y - 5 * G - y0), one=one, many=many, side=side, ly=ly, ry=ry, hub_y=hub_y, xr=xr, xs=xs,
                width=xb + box_w + 25.4 + len(side) * G + 12, height=y)


def draw(root, P, shapes, titles, says, pages):
    def name(x, y, n):
        root.wire(x, y, x, y - G / 2)
        root.glabel(x, y - G / 2, n, shape="passive", rot=0, size=0.8)
    x0, y0, w, h = P["hub"]
    sh = lambda s, n: shapes.get((s, n), "passive")                                                        # noqa: E731
    root.sheet(x0, y0, w, h, titles[HUB], HUB + ".kicad_sch", pages[HUB], pins=[(n, sh(HUB, n), "r", yy - y0) for n, yy in sorted(P["hub_y"].items(), key=lambda t: t[1])])
    root.text(x0, y0 - 2 * G, says[HUB], size=1.2)
    for s in P["order"]:
        bx, by, bw, bh = P["boxes"][s]
        ps = [(n, sh(s, n), "l", yy - by) for (t, n), yy in P["ly"].items() if t == s] + [(n, sh(s, n), "r", yy - by) for (t, n), yy in P["ry"].items() if t == s]
        root.sheet(bx, by, bw, bh, titles[s], s + ".kicad_sch", pages[s], pins=ps)
        root.text(bx + 2 * G, by + bh - 0.6, says[s], size=1.0)
    for n, s in P["one"].items():
        root.wire(x0 + w, P["hub_y"][n], P["boxes"][s][0], P["hub_y"][n])
        name(x0 + w + 2 * G, P["hub_y"][n], n)
    for rails, xs, ys, start in ((P["many"], P["xr"], P["ly"], True), (P["side"], P["xs"], P["ry"], False)):
        for n, ss in rails.items():
            x = xs[n]
            yy = sorted(ys[s, n] for s in ss if s != HUB)
            for s in ss:
                if s != HUB:
                    bx, by, bw, bh = P["boxes"][s]
                    root.wire(x, ys[s, n], bx if start else bx + bw, ys[s, n])
            if start:
                root.wire(x0 + w, P["hub_y"][n], x, P["hub_y"][n])
                yy = [P["hub_y"][n]] + yy
                name(x0 + w + 2 * G, P["hub_y"][n], n)
            else:
                name(P["boxes"][P["order"][0]][0] + P["boxes"][P["order"][0]][2] + 2 * G, yy[0], n)
            root.wire(x, yy[0], x, yy[-1])
            for q in yy[1:-1]:
                root.junction(x, q)
    return []
