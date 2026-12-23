"""Plain 3D bodies for the parts KiCad has no model of, sizes from their data sheets: boxes and cylinders in VRML. After BenchRF's.

gen/library.py writes them to hardware/lib/BenchPower.3dshapes; MODEL says which body each footprint gets, and gen/board.py puts it on the
board. A footprint's frame: x right, y UP, z off the board, millimetres (KiCad's VRML unit is 2.54 mm). They are for the pictures and
for seeing two parts in one place; nothing is made from them.
"""
import math, os
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "hardware", "lib", "BenchPower.3dshapes")
OURS, STOCK = "${KIPRJMOD}/lib/BenchPower.3dshapes/%s.wrl", "${KICAD10_3DMODEL_DIR}/%s"
BLACK, GOLD, WHITE, STEEL, CREAM = (0.12, 0.12, 0.12), (0.85, 0.68, 0.25), (0.93, 0.93, 0.93), (0.5, 0.5, 0.52), (0.85, 0.82, 0.7)
GREEN, YELLOW, DARK = (0.15, 0.5, 0.25), (0.93, 0.78, 0.1), (0.03, 0.03, 0.03)


def box(x0, y0, z0, x1, y1, z1, col):
    p = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    q = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return p, q, col


def rod(along, u, z, a0, a1, r, col, n=28):
    """A cylinder along x or y from a0 to a1, its axis at (u, z)."""
    p = [(u + r * math.cos(2 * math.pi * k / n), a, z + r * math.sin(2 * math.pi * k / n)) for a in (a0, a1) for k in range(n)] + [(u, a0, z), (u, a1, z)]
    q = [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)] + [(2 * n, (k + 1) % n, k) for k in range(n)] + [(2 * n + 1, n + k, n + (k + 1) % n) for k in range(n)]
    if along == "x":
        p = [(y, x, z_) for x, y, z_ in p]
    return p, q, col


def chip(w, l, h, r=0.25):
    """A body with its dot at pin 1, the upper left corner."""
    return [box(-w / 2, -l / 2, 0.02, w / 2, l / 2, h, BLACK), box(-w / 2 + 0.2, l / 2 - 0.2 - r, h, -w / 2 + 0.2 + r, l / 2 - 0.2, h + 0.02, WHITE)]


def tqfp32():
    s = chip(5.0, 5.0, 1.1)
    for k in range(8):
        t = -1.75 + 0.5 * k
        for a in (-1, 1):
            x0, x1 = sorted((a * 2.5, a * 3.5))
            s += [box(x0, t - 0.11, 0.05, x1, t + 0.11, 0.25, STEEL), box(t - 0.11, x0, 0.05, t + 0.11, x1, 0.25, STEEL)]
    return s


SHAPES = {
    # XKB: 14.0 long, 9.0 wide, 11.0 high, the axis 6.5 above the board; a hole of 6.2, a pin of 2.0
    "DC-005": [box(-10.65, -4.5, 0, -7.25, 4.5, 11.0, BLACK), box(-7.25, -4.5, 0, 2.9, 4.5, 6.5, BLACK), rod("x", 0, 6.5, -7.25, 2.9, 4.4, BLACK), box(2.9, -1.25, 0, 3.35, 1.25, 8.5, STEEL),
               rod("x", 0, 6.5, -10.7, -10.64, 3.1, DARK), rod("x", 0, 6.5, -10.75, -4, 1.0, STEEL)],
    # Kefa: two poles of 5.08, 12.2 deep with the pins 1.3 from the back, 8.4 high
    "KF2EDGR-2": [box(-2.54, -10.9, 0, 7.62, 1.3, 8.4, GREEN), box(-1.9, -10.95, 1.6, 6.98, -10.89, 7.6, DARK), rod("y", 0, 4.4, -11.0, -6, 0.6, STEEL), rod("y", 5.08, 4.4, -11.0, -6, 0.6, STEEL)],
    # Amass: 15.5 wide, 18.2 deep, 8.4 high
    "XT60PW-M": [box(-4.15, -1.8, 0, 11.35, 16.4, 8.4, YELLOW), box(-3.3, 16.39, 0.9, 10.5, 16.45, 7.5, DARK), rod("y", 0, 4.2, 10, 16.5, 1.75, GOLD), rod("y", 7.2, 4.2, 10, 16.5, 1.75, GOLD)],
    # Connfly: 14.5 over the shell's springs, 14.0 deep, 7.1 high
    "DS1095": [box(-2.75, -12.99, 0, 9.75, 1.0, 7.0, STEEL), box(-2.3, -13.04, 0.7, 9.3, -12.98, 6.3, DARK), box(-2.0, -13.06, 3.4, 9.0, -5, 5.2, WHITE)],
    "TYPE-C-31-M-12": [box(-4.47, -3.65, 0.0, 4.47, 3.65, 3.26, STEEL), box(-4.0, -3.67, 0.6, 4.0, -3.64, 2.7, BLACK)],
    "WS2812B-2020": [box(-1.1, -1.0, 0.02, 1.1, 1.0, 0.84, WHITE), box(-0.75, -0.75, 0.84, 0.75, 0.75, 0.86, CREAM)],
    "RPM0026A": chip(4.0, 3.5, 1.0), "RPA0010A": chip(3.0, 3.0, 1.0), "RPW0010A": chip(2.0, 2.0, 0.8), "YFP0012": chip(1.6, 1.2, 0.5, 0.15), "WSON-12": chip(3.0, 3.0, 0.8),
    "QFN-60_7x7": chip(7.0, 7.0, 0.9), "TQFP-32_5x5": tqfp32(),
    "AOTA-2016": [box(-1.0, -0.8, 0.02, 1.0, 0.8, 1.0, BLACK)],
    "Fuse_2410": [box(-1.6, -1.3, 0.02, 1.6, 1.3, 2.6, WHITE), box(-3.05, -1.35, 0.0, -1.6, 1.35, 2.65, STEEL), box(1.6, -1.35, 0.0, 3.05, 1.35, 2.65, STEEL)],
}
MODEL = {
    "BarrelJack_XKB_DC-005-5A-2.0_Horizontal": OURS % "DC-005",
    "Terminal_KF2EDGR_1x02_P5.08mm_Horizontal": OURS % "KF2EDGR-2",
    "XT60PW-M_Amass2025": OURS % "XT60PW-M",
    "USB_A_Connfly_DS1095": OURS % "DS1095",
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": OURS % "TYPE-C-31-M-12",
    "LED_WS2812B-2020_PLCC4_2.0x2.0mm": OURS % "WS2812B-2020",
    "Texas_RPM0026A_VQFN-HR-26_3.5x4mm_P0.5mm": OURS % "RPM0026A",
    "Texas_RPA0010A_VQFN-HR-10_3x3mm": OURS % "RPA0010A",
    "Texas_RPW0010A_VQFN-HR-10_2x2mm_P0.45mm": OURS % "RPW0010A",
    "Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm": OURS % "YFP0012",
    "WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm": OURS % "WSON-12",
    "RP2350A_QFN-60_7x7mm_P0.4mm_RPi": OURS % "QFN-60_7x7",
    "TQFP-32_5x5mm_P0.5mm": OURS % "TQFP-32_5x5",
    "L_Abracon_AOTA-B201610_RPi": OURS % "AOTA-2016",
    "Fuse_2410_6125Metric": OURS % "Fuse_2410",
    "WQFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm": STOCK % "Package_DFN_QFN.3dshapes/QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm.step",
}


def write():
    os.makedirs(OUT, exist_ok=True)
    for name, solids in SHAPES.items():
        s = ["#VRML V2.0 utf8"]
        for p, q, c in solids:
            s.append("Shape { appearance Appearance { material Material { diffuseColor %g %g %g specularColor 0.2 0.2 0.2 shininess 0.3 } }\n"
                     "geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ %s ] }\ncoordIndex [ %s ] } }"
                     % (c + (", ".join("%.5f %.5f %.5f" % tuple(v / 2.54 for v in a) for a in p), ", ".join(", ".join(map(str, f)) + ", -1" for f in q))))
        open(os.path.join(OUT, name + ".wrl"), "w").write("\n".join(s) + "\n")
    print("wrote %d plain 3D bodies" % len(SHAPES))
