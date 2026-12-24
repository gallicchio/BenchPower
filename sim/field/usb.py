#!/usr/bin/env python3
"""Every 480 Mbit/s link of the board as laid, end to end, in three dimensions: 15 windows, each pair driven from the end nearer the PC.

    PY=~/.local/micromamba/envs/em/bin/python
    $PY sim/field/usb.py list                   the windows and their sizes
    $PY sim/field/usb.py solve [NAME ...] [--threads 10]       what is not solved yet; FIELD_BOARD names a frozen copy of the board
    $PY sim/field/usb.py eyes                   what the links do to a bit: chains from driver to plug (sim/field/eyes.py)

A window is one link: from pads to pads, the rectangle round its tracks and 2 mm more. Ports 1 and 2 are D+ and D- at the end nearer the PC, 3 and 4 at the other.
"""
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "em_lib")]
import board_geom, window as W                                                                             # noqa: E402
BOARD = os.environ.get("FIELD_BOARD") or os.path.join(W.ROOT, "hardware", "BenchPower.kicad_pcb")
C_CLAMP, C_PC = 0.3e-12, 2.5e-12            # PESD24VF1BL: 0.23 to 0.45 pF; USBLC6-2SC6: 3.5 pF at the most to ground, 2.5 typical
A = "U%d%02d"
LINKS = {"PC": (("J100", "A6", "A7"), ("U100", "8", "9")), "H0_UP": (("U100", "12", "13"), ("U120", "31", "30")), "HA_UP": (("U120", "4", "3"), ("U160", "31", "30")),
         "HC_UP": (("U120", "7", "6"), ("U180", "31", "30")), "HS_UP": (("U120", "2", "1"), ("U140", "31", "30"))}
for n in range(1, 9):
    hub, k, sw = ("U160", n, "U%d02" % (10 + n)) if n < 5 else ("U180", n - 4, "U%d03" % (10 + n))
    m = {1: ("2", "1"), 2: ("4", "3"), 3: ("7", "6"), 4: ("9", "8")}[k]
    LINKS["HD%d" % n] = ((hub, *m), (sw, "C2", "C1"))
    if n in (1, 5):                                                                                        # the other three of each kind are the same copper
        LINKS["J%d" % n] = ((sw, "A2", "A3"), ("J%d00" % (10 + n), "3", "2") if n < 5 else ("J%d00" % (10 + n), "A6", "A7"))
THROUGH = ("J1",)        # its plug's pins go through the board: with the first plane as the floor they would stand on it
CAPS = {"PC": {"D100": C_PC}, "J1": {"D1102": C_CLAMP, "D1103": C_CLAMP}, "J5": {"D1503": C_CLAMP, "D1504": C_CLAMP}}


def window(B, name, fine=0.05):
    (r1, p1, m1), (r2, p2, m2) = LINKS[name]
    nets = {q[2] for r, p in ((r1, p1), (r1, m1), (r2, p2), (r2, m2)) for q in B.items["pads"] if q[0] == r and q[1] == p}
    assert len(nets) == 2, (name, nets)
    xy = [(x, y) for t in B.items["tracks"] if t[1] in nets for x, y in ((t[2], t[3]), (t[4], t[5]))] + [q[7] for q in B.items["pads"] if q[2] in nets]
    x0, x1, y0, y1 = min(p[0] for p in xy) - 2, max(p[0] for p in xy) + 2, min(p[1] for p in xy) - 2, max(p[1] for p in xy) + 2
    caps = {}
    for ref, c in CAPS.get(name, {}).items():
        caps[ref] = c
    inner = any(t[1] in nets and t[0] != "F.Cu" for t in B.items["tracks"]) or any(v[4] in nets for v in B.items["vias"]) or name in THROUGH
    return W.Window(B, name, (round(max(x0, 0.3), 2), round(max(y0, 0.3), 2), round(min(x1, 199.7), 2), round(min(y1, 149.7), 2)), {1: (r1, p1), 2: (r1, m1), 3: (r2, p2), 4: (r2, m2)}, caps=caps,
                    fine=fine, floor=None if inner else "In1.Cu")


DRIVES = {"a": {1: 1, 2: -1}}                # from the other end it is the same by reciprocity, and what comes back there by losslessness (eyes.py)


def length(B, name):
    """mm of the longer leg."""
    nets = {q[2] for r, p, m in LINKS[name] for q in B.items["pads"] if q[0] == r and q[1] in (p, m)}
    return max(sum(((t[2] - t[4]) ** 2 + (t[3] - t[5]) ** 2) ** 0.5 for t in B.items["tracks"] if t[1] == n) for n in nets)


def main():
    a = sys.argv[1:]
    thr = int(a[a.index("--threads") + 1]) if "--threads" in a else 10
    names = [x for x in a[1:] if x in LINKS] or list(LINKS)
    B = board_geom.Board(BOARD)
    for name in names:
        w = window(B, name)
        if a[0] == "list":
            i = w.run(DRIVES["a"], "a", dry=True)
            print("%-6s %5.1f x %5.1f mm  %6.2f M cells %s least %s ratio %s%s" % (name, w.rect[2] - w.rect[0], w.rect[3] - w.rect[1], i["cells"] / 1e6, i["grid"], i["least"], i["ratio"], "" if w.floor else "  all layers"), flush=True)
        else:
            for label, d in DRIVES.items():
                if not os.path.exists(w.file(d, label)):
                    i = w.run(d, label, thr, ns=1.5 + 5 * 6.5e-3 * length(B, name))
                    print("%-6s %s: %.2f M cells, %d s, %.1f ns, tail %.0f dB" % (name, label, i["cells"] / 1e6, i["seconds"], i["ns"], i["tail_db"]), flush=True)


if __name__ == "__main__":
    main()
