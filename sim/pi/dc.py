#!/usr/bin/env python3
"""The copper that carries amperes: voltage drop, and heating by IPC-2152, on the board as laid.

    python3 sim/pi/dc.py [BOARD.kicad_pcb]        writes docs/COPPER.md and build/pi/*.png; exits 1 past a limit

Each path is a resistive network (network.py): zone fills and pads as square cells, tracks as lines, vias as barrels with 18 um of
copper, at 70 C. The solver is DroneChirp-TXR's sim/pi; the cases are this board's. Limits: 30 C of rise in a pour, taken as the track
that would carry the whole current at its peak density (Brooks and Adam's fit to IPC-2152, no planes: the careful end), and where
that says more, 30 C with the pour's own loss spread by two inner planes (spread()); 1.8 A in a 0.25 mm via (the same fit, 20 C), 1.4 A in
a 0.2 mm one; and the drop each case names. Every path is solved on two grids, which must agree: until 2026-12-24 cells were joined across
gaps in the copper (network.py), and a grid of 0.4 mm said 0.89 A/mm where there are 1.17, and 106 mV where there are 129.
"""
import multiprocessing, math, os, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import geom, kienv, stack as S                                                                             # noqa: E402
from circuit import Circuit                                                                                # noqa: E402
VIA = {0.25: 1.8, 0.2: 1.4}
MIL = 0.0254
COARSER, APART = 1.5, 0.15                  # the second grid's cells, and how far its drop and its fullest via may be from the first's
# A locked USB-C port at 3.3 A from its supply: 5.25 V at the most, 2 % less by the converter, 33 mV in the supply's shunt, 182 in the port's fuse and shunt, 18 from there
# to the jack (below); USB-C asks 4.75 V there
SUP_TO_USB = 160                            # mV


def spread(B, m, amps):
    """C over the air at the warmest place, from this copper's own loss: two inner planes of 15 um alone carry the heat along the board, 10 W/m2K takes it off each side."""
    from scipy.signal import fftconvolve
    from scipy.special import k0
    kt, air, (x0, y0, x1, y1) = 390 * 2 * 15.2e-6 + 0.3 * 1.5e-3, 20, B.bbox
    ny, nx = int(y1 - y0) + 1, int(x1 - x0) + 1                                                                # cells of 1 mm
    H = np.zeros((ny, nx))
    np.add.at(H, (np.clip((m.y[m.a] - y0).astype(int), 0, ny - 1), np.clip((m.x[m.a] - x0).astype(int), 0, nx - 1)), amps ** 2 / m.gc)
    r = np.hypot(*np.mgrid[-ny + 1:ny, -nx + 1:nx]); r[ny - 1, nx - 1] = 0.3
    T = fftconvolve(np.pad(H, ((ny, ny), (nx, nx)), mode="symmetric"), k0(r / ((kt / air) ** .5 * 1e3)) / (2 * np.pi * kt), "same")      # no heat leaves by the edges
    return float(T[ny:2 * ny, nx:2 * nx].max())


def rise(amps, width, thick, hop):
    """A long track's rise by IPC-2152, or, where the way is only `hop` mm between two big pieces of copper, what a neck can rise above
    its ends when all its heat leaves through them: J^2 rho L^2 / 8 k. The smaller of the two."""
    j = amps / (width * thick) * 1e6                                                                          # A/m2
    return min(215.3 * amps ** 2 * (width / MIL) ** -1.15 / (thick / MIL), j ** 2 * S.rho(70) * (hop * 1e-3) ** 2 / (8 * 390))


def cases():
    out = lambda n: ("U2%d00" % n, "5")                                                                    # noqa: E731
    usb = lambda n: ("U1%d00" % n, "5")                                                                    # noqa: E731
    # what, net, from, [(to, A)], grid mm, most mV. The amperes add up to what the firmware's budget lets through.
    yield "12 V bus, 20 A: OUT 1 to 3 at 3, 3 and 2 A, the 5 V converter full, SUPPLY 4 at 60 W, SUPPLY 3 at 21 W", "12V", ("R205", "2"), [(out(1), 3), (out(2), 3), (out(3), 2), (("U210", "8"), 4.7), (("Q3400", "5"), 5.4), (("Q3300", "5"), 1.9)], 0.2, 120
    yield "12 V bus: SUPPLY 1 to 3 at 60 W, OUT 8 at 3 A", "12V", ("R205", "2"), [(("Q3100", "5"), 5.4), (("Q3200", "5"), 5.4), (("Q3300", "5"), 5.4), (out(8), 3)], 0.2, 120
    for net, a, b in (("12V_XT", ("J200", "2"), ("F200", "1")), ("12V_IN", ("F200", "2"), ("Q200", "1")), ("12V_MID", ("Q200", "5"), ("Q201", "5")), ("12V_SW", ("Q201", "1"), ("R205", "1"))):
        yield "input, 20 A: " + net, net, a, [(b, 20)], 0.1, 30
    yield "5 V: USB 1 to 5 at 2 A", "5V", ("R235", "2"), [(usb(n), 2) for n in range(1, 6)], 0.2, 100
    yield "5 V: USB 5 to 7 at 3.3 A", "5V", ("R235", "2"), [(usb(n), 3.3) for n in range(5, 8)], 0.2, 100
    yield "5 V, the converter's side of its shunt", "5V_L", ("L230", "2"), [(("R235", "1"), 11)], 0.1, 20
    yield "5 V, the converter's switch node", "SW_5V", ("U210", "6"), [(("L230", "1"), 11)], 0.1, 30
    for n in range(1, 5):
        yield "SUPPLY %d to USB %d, 3.3 A" % (n, n + 4), "SUP%d" % n, ("R3%d06" % n, "2"), [(("U1%d01" % (n + 4), "5"), 3.3)], 0.1, SUP_TO_USB
        for net, x, y in (("S%d_SW1", ("L3%d00", "1"), ("Q3%d01", "5")), ("S%d_SW2", ("L3%d00", "2"), ("U3%d00", "25")), ("S%d_VO", ("R3%d06", "1"), ("U3%d00", "26"))):
            yield net % n + ", 6 A", net % n, (x[0] % n, x[1]), [((y[0] % n, y[1]), 6)], 0.1, 40
        yield "SUPPLY %d to its jack, 5 A" % n, "SUP%d" % n, ("R3%d06" % n, "2"), [(("J3%d00" % n, "1"), 5)], 0.1, 60
    # every outlet, not one of a kind: the blocks are alike and what the router laid across them is not (it had parted USB 6's 5 V and OUT 8's, 2026-12-23)
    for n in range(1, 9):
        usb_c = n > 4
        amps, to = (3.3, [(("J1%d00" % n, "A4"), 1.65), (("J1%d00" % n, "A9"), 1.65)]) if usb_c else (2.0, [(("J1%d00" % n, "1"), 2.0)])
        yield "VBSW%d, %.1f A" % (n, amps), "VBSW%d" % n, ("U1%d00" % n, "6"), [(None, amps)], 0.1, 40
        if usb_c:
            yield "VBSW%d from its supply, 3.3 A" % n, "VBSW%d" % n, ("U1%d01" % n, "6"), [(None, 3.3)], 0.1, 40
        yield "VBUS%d, %.1f A" % (n, amps), "VBUS%d" % n, None, to, 0.1, 40
        yield "P%d_SW, 3.0 A" % n, "P%d_SW" % n, ("U2%d00" % n, "6"), [(None, 3.0)], 0.1, 40
        yield "OUT%d, 3.0 A" % n, "OUT%d" % n, None, [(("J2%d00" % n, "1"), 3.0)], 0.1, 40
    yield "3.3 V: 2 A to the far left", "3V3", ("L260", "2"), [(("U350", "11"), 0.3), (("U400", "11"), 0.3), (("U720", "1"), 0.5), (("U721", "1"), 0.5), (("U120", "10"), 0.4)], 0.2, 60


def end(B, net, given, other):
    """A case's end left open: the shunt or the fuse's output that the net itself has."""
    if given:
        return given
    for p in B.pads[B.net(net)]:
        v = B.fps[p["ref"]]["value"]
        if p["ref"][0] == "R" and v.endswith("0") and "m" in v or p["ref"][0] == "R" and v.startswith(("10m", "20m")):
            return p["ref"], p["num"]
    raise SystemExit("%s: no shunt on it" % net)


B = None                                                                                                    # the board; each of the solver's processes has it from the first


def one(case):
    """A case solved on two grids: its row of the table, whether it fails, and the line to print."""
    row, fail, line, fine = solved(case)
    if fine:
        coarse = solved(case[:4] + (case[4] * COARSER,) + case[5:])[3]
        for what, a, b, least in zip(("drop", "via"), fine, coarse or (0, 0), (2.0, 0.1)):                       # mV, A: under these a difference means nothing
            if abs(a - b) > max(APART * a, least):
                return row[:-1] + ("**TWO GRIDS DISAGREE**",), True, "BAD  %s: %s %.2f at %g mm and %.2f at %g" % (case[0], what, a, case[4], b, case[4] * COARSER)
    return row, fail, line


def solved(case):
    what, net, a, loads, h, most = case
    a = end(B, net, a, None)
    loads = [(end(B, net, b, None), i) for b, i in loads]
    C = Circuit(B, [B.net(net)], h=h, temp_c=70.0)
    pads = lambda e: C_pads(C, B, net, e)                                                                # noqa: E731
    try:
        v = C.solve(pads(a), [(pads(b), i) for b, i in loads])
    except RuntimeError:
        return (what, "-", "-", "NOT CONNECTED"), True, "BAD  %s: not connected to its source" % what, None
    m, I = C.models[B.net(net)], np.abs(C.edge_currents(B.net(net)))
    drop = max(-np.nanmin(v[pads(b)]) for b, _ in loads) * 1e3
    total = sum(i for _, i in loads)
    spot = lambda e: next((p["x"], p["y"]) for p in B.pads_by_ref[e[0]] if p["num"] == e[1])               # noqa: E731
    hop = max(math.dist(spot(a), spot(b)) for b, _ in loads)
    # a pour's density, averaged over 1.5 mm, or a corner of one cell would count as a neck; not under the parts' own pads
    worst = (0, "")
    for li, layer in enumerate(S.LAYERS):
        e = (m.kind == 0) & (np.array(m.elayer) == li)
        if not e.any():
            continue
        g = np.zeros((m.g.ny, m.g.nx)) if hasattr(m, "g") else None
        K = I[e] / h
        x, y = np.array(m.x)[np.array(m.a)[e]], np.array(m.y)[np.array(m.a)[e]]
        far = np.ones(len(K), bool)
        for (r, n) in [a] + [b for b, _ in loads]:
            for p in B.pads_by_ref[r]:
                if p["num"] == n:
                    far &= np.hypot(x - p["x"], y - p["y"]) > 2.0
        if not far.any():
            continue
        q = float(np.percentile(K[far], 99.9))
        j = np.nonzero(far)[0][int(np.argmin(np.abs(K[far] - q)))]
        if q <= 0:
            continue
        w = max(total / q, h)
        t = rise(total, w, S.CU_T[layer], hop)
        if t > worst[0]:
            worst = (t, "%s at (%.0f, %.0f), %.2f A/mm" % (layer, x[j], y[j], q))
    br = m.kind == 2
    via, over, where = 0.0, 0.0, ""
    if br.any():
        wd = np.array(m.width)[br]
        lim = np.array([VIA.get(round(float(d), 2), 1.8 * d / 0.25) for d in wd])
        k = int(np.argmax(I[br] / lim)); via, over = float(I[br][k]), float(I[br][k] / lim[k])
        vx, vy = np.array(m.x)[np.array(m.a)[br]], np.array(m.y)[np.array(m.a)[br]]
        where = " ".join(sorted({"(%.1f,%.1f)" % (vx[q], vy[q]) for q in np.argsort(-I[br] / lim)[:12] if I[br][q] > lim[q]}))
    real = spread(B, m, I) if worst[0] > 30 else worst[0]
    fail = drop > most or real > 30 or over > 1
    row = (what, "%.0f mV of %.0f" % (drop, most), ("%.0f C, %s" % worst if worst[1] else "-") + (" (**%.0f C** with its loss spread by two inner planes)" % real if worst[0] > 30 else ""), "%.2f A" % via if br.any() else "-", "**OVER**" if fail else "ok")
    return row, fail, "%-4s %-90s %6.1f mV of %3.0f   %4.0f C %-34s via %.2f A (%.0f %%) %s" % ("BAD" if fail else "ok", what, drop, most, worst[0], worst[1], via, 100 * over, where[:90]), (drop, via)


def main():
    pcb = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb")
    W = os.path.join(ROOT, "build", "pi"); os.makedirs(W, exist_ok=True)
    js = os.path.join(W, "board.json")
    subprocess.run(kienv.python() + [os.path.join(HERE, "extract.py"), pcb, js], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    global B
    B = geom.Board(js)
    rows, bad = [], 0
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for row, fail, line in pool.imap(one, list(cases())):
            rows.append(row); bad += fail
            print(line, flush=True)
    text = "# The copper that carries amperes\n\nWritten by `sim/pi/dc.py` from the board as laid; do not edit. Copper at 70 C. The rise is the hottest place's by IPC-2152, as if there were no planes to spread it; 30 C are allowed, and where that is passed the copper's own loss is spread by two of the inner planes. A via of 0.25 mm may carry 1.8 A, one of 0.2 mm 1.4. Every path is solved on two grids (0.1 and 0.15 mm, the distributions 0.2 and 0.3), which must agree.\n\n"
    text += "| Path | Drop | Warmest pour | Most in one via | |\n|---|---|---|---|---|\n" + "".join("| %s |\n" % " | ".join(r) for r in rows)
    if len(sys.argv) < 2:
        open(os.path.join(ROOT, "docs", "COPPER.md"), "w").write(text)
    return 1 if bad else 0


def C_pads(C, B, net, e):
    """The cells of a pad, and of the part's other pads of the same net beside it (a transistor's drain, a chip's twin pins)."""
    ps = [p for p in B.pads_by_ref[e[0]] if p["net"] == B.net(net) and (p["num"] == str(e[1]) or e[0][0] in "QU" and p["net"] == B.net(net)) and (e[0][:2] != "U3" or p["num"] not in ("12", "13") or p["num"] == str(e[1]))]     # ISP and ISN only sense
    m, o = C.models[B.net(net)], C.off[B.net(net)]
    out = []
    for p in ps:
        cells = m.cells_of_pad(p)
        k = m.node_of_pad(p)
        out += [int(c) + o for c in cells] if len(cells) else [k + o] if k is not None else []
    return sorted(set(out))


if __name__ == "__main__":
    sys.exit(main())
