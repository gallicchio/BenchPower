#!/usr/bin/env python3
"""The footprints KiCad does not have, drawn from the makers' land patterns.

    python3 gen/library.py      writes hardware/lib/BenchPower.pretty

Top view, millimetres, y down. A pad is (number, [rectangles (x0, y0, x1, y1)]) or (number, "disc", x, y, diameter); a
pad of several rectangles becomes one custom pad. The footprints copied from Jason's other boards (the eFuse from
CostasLink-FMC; the RP2350A and its inductor, Raspberry Pi's own, from GPiBridge) are in the same folder and are not written here.
"""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "hardware", "lib", "BenchPower.pretty")


def box(cx, cy, w, h):
    return (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)


def rpm0026a():
    """TPS55288: TI drawing 4224618/A (SLVSF01B page 53)."""
    P = [("1", [(-2.2, -1.6, -1.425, -1.375), (-1.825, -1.95, -1.425, -1.375)]), ("19", [(1.425, -1.6, 2.2, -1.375), (1.425, -1.95, 1.825, -1.375)]),
         ("7", [(-2.2, 1.375, -1.5, 1.6), (-1.85, 1.375, -1.5, 1.95)]), ("13", [(1.5, 1.375, 2.2, 1.6), (1.5, 1.375, 1.85, 1.95)])]
    for n, y in zip(range(2, 7), (-1.0, -0.5, 0.0, 0.5, 1.0)):
        w = 0.6 if abs(y) == 1.0 else 0.725
        P += [(str(n), [(-2.2, y - 0.125, -2.2 + w, y + 0.125)]), (str(20 - n), [(2.2 - w, y - 0.125, 2.2, y + 0.125)])]
    P += [(str(n), [box(x, 1.6375, 0.25, 0.625)]) for n, x in zip(range(8, 13), (-1.125, -0.625, -0.125, 0.625, 1.125))]
    P += [("20", [box(1.05, -1.6125, 0.25, 0.675)]), ("21", [box(0.25, -1.65, 0.25, 0.6)]), ("22", [box(-0.25, -1.65, 0.25, 0.6)]), ("23", [box(-1.05, -1.6125, 0.25, 0.675)])]
    P += [("24", [box(-0.625, 0, 0.375, 1.425)]), ("25", [box(0, 0, 0.375, 1.425)]), ("26", [box(0.625, 0, 0.375, 1.425)])]
    return "Texas_RPM0026A_VQFN-HR-26_3.5x4mm_P0.5mm", "TI RPM0026A, TPS55288 (SLVSF01B page 53)", P, (4.0, 3.5)


def rpa0010a():
    """TPS56A37: TI drawing 4224047/A (SLVSHC9 page 27)."""
    P = [(str(n), [box(-1.4, y, 0.6, 0.25)]) for n, y in zip(range(1, 5), (-0.75, -0.25, 0.25, 0.75))]
    P += [("5", [box(-0.93, 1.4, 0.25, 0.6)]), ("10", [box(-0.93, -1.4, 0.25, 0.6)]), ("7", [box(0.87, 1.4, 0.25, 0.6)]),
          ("6", [box(0.37, 0.85, 0.25, 1.7)]), ("9", [box(-0.21, -0.65, 0.4, 2.1)]),
          ("8", [box(0.95, -0.65, 0.4, 2.1)] + [(1.14, y - 0.125, 1.70, y + 0.125) for y in (-0.75, -0.25, 0.25)])]
    return "Texas_RPA0010A_VQFN-HR-10_3x3mm", "TI RPA0010A, TPS56A37 (SLVSHC9 page 27)", P, (3.0, 3.0)


# The mask opens this much past a ball's land. TI draws up to 0.05; JLCPCB asks 0.10 mm of mask between two openings, or makes one opening of them, and 0.09 mm from an opening to
# the next track (its capabilities page, 2026-12-26). At 0.4 mm pitch, with 0.108 mm to the tracks, 0.04 left 0.090 and 0.068; this leaves 0.140 and 0.093. tools/plotted.py measures it.
BALL_MASK = 0.015


def yfp0012():
    """TS5USBC402: TI drawing 4223498/B (SCDS375A page 23), not solder-mask defined."""
    P = [("%s%d" % (r, c + 1), "disc", -0.6 + 0.4 * c, y, 0.23) for r, y in zip("ABC", (-0.4, 0.0, 0.4)) for c in range(4)]
    return "Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm", "TI YFP0012-C01, TS5USBC402 (SCDS375A page 23)", P, (1.6, 1.2)


def fuse2410():
    """A 2410 fuse, 6.1 x 2.6 mm: pads that take end caps from 1.0 to 1.9 mm long."""
    return "Fuse_2410_6125Metric", "Fuse 2410 (6.1 x 2.6 mm)", [("1", [box(-2.45, 0, 2.7, 2.9)]), ("2", [box(2.45, 0, 2.7, 2.9)])], (6.1, 2.6)


def barrel():
    """DC-005-5A-2.0, XKB's drawing (rev. A0). The origin is on the jack's axis, over which terminals 1 and 2 stand; terminal 3 is 4.7 mm beside it, outside
    the 9.0 mm body. The footprint copied from another board had its outline centred between the two rows: 2.35 mm off, and a body here would have
    stood 0.7 mm inside the next screw terminal."""
    name = "BarrelJack_XKB_DC-005-5A-2.0_Horizontal"
    L = ['(footprint "%s"' % name, '\t(version 20241229)', '\t(generator "benchpower")', '\t(layer "F.Cu")',
         '\t(descr "XKB DC-005-5A-2.0, a 5.5 x 2.1 mm barrel jack, 5 A: 1 the pin (+), 2 the sleeve, 3 a contact that a plug opens; the mouth is at -x")', '\t(attr through_hole)',
         '\t(property "Reference" "REF**" (at 0 -5.6 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.15))))',
         '\t(property "Value" "%s" (at 0 7 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))' % name]
    front, back, half = -10.65, 3.35, 4.5                                      # 7.7 and 13.6 mm from the mouth to terminals 2 and 1; 14.0 mm long; 9.0 wide
    for n, x, y, w, h in (("1", 2.95, 0, 1, 3.5), ("2", -2.95, 0, 1, 3.5), ("3", -0.05, 4.7, 3.5, 1)):
        L.append('\t(pad "%s" thru_hole oval (at %.2f %.2f) (size %.2f %.2f) (drill oval %.2f %.2f) (layers "*.Cu" "*.Mask"))' % (n, x, y, w + 0.9, h + 0.9, w, h))
    for (x0, y0, x1, y1) in ((front, -half, back + 0.9, -half), (front, half, -2.5, half), (2.4, half, back + 0.9, half), (back + 0.9, -half, back + 0.9, half)):
        L.append('\t(fp_line (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))' % (x0, y0, x1, y1))
    L.append('\t(fp_rect (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.1) (type solid)) (fill no) (layer "F.Fab"))' % (front, -half, back, half))
    x0, y0, x1, y1 = front - 0.25, -half - 0.25, back + 0.8, half + 0.25        # the body, terminal 1's pad behind it and terminal 3's beside it
    L.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))'
             % " ".join("(xy %.2f %.2f)" % q for q in ((x0, y0), (x1, y0), (x1, y1), (2.4, y1), (2.4, 5.9), (-2.5, 5.9), (-2.5, y1), (x0, y1))))
    open(os.path.join(OUT, name + ".kicad_mod"), "w").write("\n".join(L + [")"]) + "\n")


def terminal():
    """KF2EDGR-5.08-2P: KiCad's Phoenix MSTBA 2,5/2-G-5,08, which it copies, with holes that pass its 1.0 mm square pins
    (1.41 mm across the corners; JLCPCB's own pattern has 1.6 mm holes)."""
    import re, sys
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
    import kienv
    old = "PhoenixContact_MSTBA_2,5_2-G-5,08_1x02_P5.08mm_Horizontal"
    s = open(os.path.join(kienv.share(), "footprints", "Connector_Phoenix_MSTB.pretty", old + ".kicad_mod")).read()
    s = s.replace(old, "Terminal_KF2EDGR_1x02_P5.08mm_Horizontal")
    s, n = re.subn(r"\(drill 1\.4\)", "(drill 1.6)", s)
    s, m = re.subn(r"\(size 2\.08 3\.6\)", "(size 2.6 3.6)", s)
    assert (n, m) == (2, 2), (n, m)
    s = re.sub(r"\n\t\(model .*?\n\t\)", "", s, flags=re.S)

    def on(block):                                                             # Kefa's pins stand 1.3 mm from the back of a 12.2 mm body, Phoenix's 2.0 of 12.0
        t = block.group(0)
        return re.sub(r"\((start|end|xy) (\S+) ([-\d.]+)\)", lambda m: "(%s %s %.3f)" % (m[1], m[2], float(m[3]) + 0.8), t) if '"F.Fab"' in t or '"F.CrtYd"' in t else t
    s = re.sub(r"\n\t\(fp_(?:line|rect|poly).*?\n\t\)", on, s, flags=re.S)
    open(os.path.join(OUT, "Terminal_KF2EDGR_1x02_P5.08mm_Horizontal.kicad_mod"), "w").write(s)


def xt60():
    """XT60PW-M: KiCad's pattern with the holes of Amass's own drawing (2025V0): 2.9 mm (+0.1) for the pins, slots of 0.8 x 1.9 mm (+0.1). KiCad has
    2.7 and 0.6 x 1.7."""
    import re, kienv
    old = "AMASS_XT60PW-M_1x02_P7.20mm_Horizontal"
    s = open(os.path.join(kienv.share(), "footprints", "Connector_AMASS.pretty", old + ".kicad_mod")).read()
    s = s.replace('(footprint "%s"' % old, '(footprint "XT60PW-M_Amass2025"')
    s, n = re.subn(r"\(drill 2\.7\)", "(drill 2.95)", s)
    s, m = re.subn(r"thru_hole rect(\s+\(at \S+ \S+\)\s+)\(size 0\.9 2\)(\s+)\(drill oval 0\.6 1\.7\)", r"thru_hole oval\1(size 1.5 2.6)\2(drill oval 0.85 1.95)", s)
    assert (n, m) == (2, 2), (n, m)
    open(os.path.join(OUT, "XT60PW-M_Amass2025.kicad_mod"), "w").write(s)


def write(name, desc, pads, body, margin=0.25):
    L = ['(footprint "%s"' % name, '\t(version 20241229)', '\t(generator "benchpower")', '\t(layer "F.Cu")', '\t(descr "%s")' % desc, '\t(attr smd)']
    xs, ys = [abs(body[0] / 2)], [abs(body[1] / 2)]
    out = []
    for p in pads:
        if p[1] == "disc":
            _, _, x, y, d = p
            out.append('\t(pad "%s" smd circle (at %.4f %.4f) (size %.4f %.4f) (layers "F.Cu" "F.Mask" "F.Paste") (solder_mask_margin %g))' % (p[0], x, y, d, d, BALL_MASK))
            xs.append(abs(x) + d / 2); ys.append(abs(y) + d / 2)
            continue
        rs = p[1]
        for r in rs:
            xs += [abs(r[0]), abs(r[2])]; ys += [abs(r[1]), abs(r[3])]
        if len(rs) == 1:
            x0, y0, x1, y1 = rs[0]
            out.append('\t(pad "%s" smd roundrect (at %.4f %.4f) (size %.4f %.4f) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio %.3f))'
                       % (p[0], (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, 0.05 / min(x1 - x0, y1 - y0)))
        else:                                                              # its anchor in the middle of the largest rectangle
            x0, y0, x1, y1 = max(rs, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
            ax, ay = (x0 + x1) / 2, (y0 + y1) / 2
            polys = " ".join("(gr_poly (pts %s) (width 0) (fill yes))" % " ".join("(xy %.4f %.4f)" % (x - ax, y - ay) for x, y in ((a, b), (c, b), (c, d), (a, d)))
                             for a, b, c, d in rs)
            out.append('\t(pad "%s" smd custom (at %.4f %.4f) (size 0.2 0.2) (layers "F.Cu" "F.Mask" "F.Paste") (options (clearance outline) (anchor rect)) (primitives %s))'
                       % (p[0], ax, ay, polys))
    cx, cy = max(xs) + margin, max(ys) + margin
    bx, by = body[0] / 2, body[1] / 2
    L += ['\t(property "Reference" "REF**" (at 0 %.2f 0) (layer "F.SilkS") (effects (font (size 0.8 0.8) (thickness 0.12))))' % (-cy - 0.7),
          '\t(property "Value" "%s" (at 0 %.2f 0) (layer "F.Fab") (effects (font (size 0.8 0.8) (thickness 0.12))))' % (name, cy + 0.7)]
    L += out
    for (w, h, lay, wd) in ((bx, by, "F.Fab", 0.1), (cx, cy, "F.CrtYd", 0.05)):
        L.append('\t(fp_rect (start %.3f %.3f) (end %.3f %.3f) (stroke (width %.2f) (type solid)) (fill no) (layer "%s"))' % (-w, -h, w, h, wd, lay))
    if len(pads) > 2:
        L.append('\t(fp_circle (center %.3f %.3f) (end %.3f %.3f) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))' % (-cx - 0.05, -cy - 0.05, -cx + 0.03, -cy - 0.05))
    else:
        for y in (-by - 0.42, by + 0.42):
            L.append('\t(fp_line (start -1.5 %.3f) (end 1.5 %.3f) (stroke (width 0.12) (type solid)) (layer "F.SilkS"))' % (y, y))
    L.append('\t(fp_text user "${REFERENCE}" (at 0 0 0) (layer "F.Fab") (effects (font (size 0.4 0.4) (thickness 0.06))))')
    L.append(")")
    open(os.path.join(OUT, name + ".kicad_mod"), "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for f in (rpm0026a, rpa0010a, yfp0012, fuse2410):
        write(*f())
        print("wrote", f()[0])
    barrel()
    terminal()
    xt60()
    import models3d
    models3d.write()
