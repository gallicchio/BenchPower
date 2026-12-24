#!/usr/bin/env python3
"""crosstalk.py - every pair of signal wires on the board that run side by side: what an edge on one does to the other.
For each pair the length beside each other at each gap (lines.json has the coupling of 0.15 mm tracks at 0.15, 0.30 and 0.60 mm) gives a mutual capacitance and
inductance. The victim's far end holds it or not: what holds it is taken from the netlist. Two bounds:
  slow   the wire is held by a resistor only: the capacitances' divider, falling with R C
  fast   near-end coupling of a long line, Cm/C/2 at most, for a wire that is driven.
    python3 sim/spice/crosstalk.py"""
import collections
import json
import math
import os
import re
import sys

import numpy as np

import deck as DK

# who makes edges: net, volts, ns. Everything else is a victim, and so are these.
FAST = [(r"ADC_(SCK|MOSI|CS\d_N|SYNC_N|CK|MCLK|MISO|SDO\d|DRDY_N)", 3.3, 1.5), (r"LED_\d+|LED_5V", 5.1, 2), (r"LED_DATA", 3.3, 2), (r"MUX_S\d", 3.3, 1.5), (r"I2C[AB]_S..", 3.3, 5), (r"S\d_S.._[SD].*", 3.3, 5),
        (r"QW\d_S..(_M)?", 3.3, 5), (r"PRB\d_(J_)?(SWCLK|SWDIO|SWDI|TX|RX)", 3.3, 1.5), (r"DBG_.*", 3.3, 1.5), (r"S\d_SW[12]|SW_5V|SW_3V3", 12.0, 5), (r"S\d_[HL]G|S\d_BST\d|BST_.*", 12.0, 5),
        (r"H\w*_(UP_)?D[PM]|HD\d_D[PM]|J\d_D[PM]|M_UD[PM]|P\d_UD[PM]|PRB\d_D[PM]|MCU_D[PM]|PC_D[PM]", 0.4, 0.5)]
# what an edge must not reach, volts: a reset, an enable, a comparator's input, an analogue level. VIN is the socket's side of 1 M and 1 nF: 5 V for 2 ns there are 10 uV at the ADC
QUIET = [(r"RUN_M|PRB\d_RUN|PRB_BOOT_N|BOOT_M|PRB\d_BOOT|SS_.*|ALLOFF_N|HUB._RST_N|PG_3V3|HOST_PRESENT", .5), (r"EN_.*|ENA_.*|TRIP\d|UNLOCK\d|DATA_OFF\d|SWAP\d", .4), (r"I2C.*|SWCLK_M|SWDIO_M|.*SWCLK", .5), (r"ADC_(SCK|MCLK|CK|SYNC_N|CS\d_N)", .5),
         (r"AIN\d+", .01), (r"VIN\d+", 5), (r"REF\d|ADCAP\d", .005), (r"MUX\d_OUT|.*_LVL|TEMP_.*", .05), (r"FB_.*", .01), (r"S\d_C[PZ]", .05), (r"ILM_.*|OV_.*|ITIM_.*|DVDT_.*|IN_(UV|OV)|S\d_(FSW|ILIM|MODE)|QW\d_ILIM", .05), (r".*_(XI|XO|XT)|X[IOT]_.*", .3), (r"AV_.*|1V1_.*", .05)]


def overlap(s, t):
    """Two straight tracks of one layer: (mm side by side, gap between their edges), if they are parallel within 5 degrees."""
    a, b, c, d = (np.array(x, float) for x in (s["a"], s["b"], t["a"], t["b"]))
    L, M = np.linalg.norm(b - a), np.linalg.norm(d - c)
    if L < .05 or M < .05:
        return None
    u = (b - a) / L
    if abs(np.dot(u, (d - c) / M)) < .996:
        return None
    x = sorted((np.dot(c - a, u), np.dot(d - a, u)))
    n = np.array([-u[1], u[0]])
    lo, hi = max(0, x[0]), min(L, x[1])
    return (hi - lo, abs(np.dot((c + d) / 2 - a, n)) - (s["w"] + t["w"]) / 2) if hi > lo else None


def coupling(cu, layer, gap):
    """pF/mm and nH/mm between two tracks: between the solved gaps along a straight line in the logarithm, nothing beyond 1.2 mm"""
    r = sorted((p for p in cu.pairs if p["layer"] == layer), key=lambda p: p["gap"])
    g = [p["gap"] for p in r]
    return [math.exp(np.interp(gap, g + [1.2], [math.log(p[k]) for p in r] + [math.log(r[-1][k] / 6)])) if gap < 1.2 else 0.0 for k in ("Cm_pF_mm", "Lm_nH_mm")]


def main(times=1.0):
    d = DK.Deck("")
    cu = DK.copper()
    names = [n for n in cu.nets if cu.nets[n]["tracks"] and not re.fullmatch(r"GND|PC_GND|3V3|5V|12V.*|5V_L|OUT\d|SUP\d|VBUS\d|VBSW\d|P\d_SW|S\d_VO", n)]
    fast = {n: next(((v, t) for k, v, t in FAST if re.fullmatch(k, n)), None) for n in names}
    quiet = {n: next((v for k, v in QUIET if re.fullmatch(k, n)), None) for n in names}
    grid = collections.defaultdict(list)                                # tracks by 2 mm squares, so that only neighbours are compared
    segs = [(n, t) for n in names for t in cu.nets[n]["tracks"]]
    for i, (n, t) in enumerate(segs):
        (ax, ay), (bx, by) = t["a"], t["b"]
        for s in np.linspace(0, 1, 2 + int(math.hypot(bx - ax, by - ay))):
            x, y = ax + s * (bx - ax), ay + s * (by - ay)
            for p in {(t["layer"], int(x // 2) + i1, int(y // 2) + j1) for i1 in (-1, 0, 1) for j1 in (-1, 0, 1)}:
                grid[p].append(i)
    near = {tuple(sorted((i, j))) for g in grid.values() for i in set(g) for j in set(g) if i < j}
    cm, side = collections.Counter(), collections.defaultdict(float)
    for i, j in near:
        (n, s), (m, t) = segs[i], segs[j]
        if n == m or not (fast[n] or fast[m]) or not (quiet[n] or quiet[m]):
            continue
        o = overlap(s, t)
        if o:
            c, _ = coupling(cu, s["layer"], max(o[1], .15))
            cm[tuple(sorted((n, m)))] += times * c * o[0]
            side[tuple(sorted((n, m)))] += o[0] if o[1] < .35 else 0
    rows = []
    for (a, b), c in cm.items():
        for bad, vic in ((a, b), (b, a)):
            if not fast[bad] or not quiet[vic]:
                continue
            v, tr = fast[bad]
            pins = d.nets[vic]
            hold = [DK.ohms(d.comps[r]["value"]) for r, _ in pins if re.match(r"R\d", r) and set(d.comps[r]["pins"].values()) & {"GND", "3V3", "5V", "12V", "5V_L", "PC_GND"}]
            cap = sum(DK.C_MODEL[d.comps[r]["value"]][0] for r, _ in pins if re.match(r"C\d", r) and d.comps[r]["value"] in DK.C_MODEL)
            C = d.lumped(vic) + 5e-12 * len([1 for r, _ in pins if r[0] in "UQ"]) + cap
            driven = any(r[0] == "U" for r, _ in pins) and not re.fullmatch(r"RUN_M|PRB\d_RUN|PRB_BOOT_N|ALLOFF_N|HUB._RST_N|PG_3V3|I2C.*|AIN.*|VIN.*|REF.*|ADCAP.*|.*_LVL|TEMP.*|FB_.*|ILM.*|OV_.*|ITIM.*|DVDT.*|IN_.*|TRIP\d|S\d_(C[PZ]|FSW|ILIM|MODE)|.*ILIM|SS_.*|.*BOOT.*|ENA.*", vic)
            R = 60.0 if driven else 1 / sum(1 / x for x in hold) if hold else 1e6
            free = v * c * 1e-12 / (c * 1e-12 + C)                      # nothing holds it during the edge
            held = R * c * 1e-12 * v / (tr * 1e-9)                      # a resistor carries the edge's current
            rows.append((min(free, held) / quiet[vic], min(free, held), quiet[vic], bad, vic, c, side[(a, b)], R, C))
    rows.sort(reverse=True)
    print("%-13s %-13s %8s %8s %6s   %s" % ("edge on", "reaches", "volts", "allowed", "pF", "mm beside, within 0.35; what holds it"))
    for q, x, lim, bad, vic, c, mm, R, C in rows[:25]:
        print("%-13s %-13s %8.4f %8.3f %6.2f   %5.1f; %.3g ohm, %.3g pF%s" % (bad, vic, x, lim, c, mm, R, C * 1e12, "  <-" if q > 1 else ""))
    print("%d pairs; %d beyond what is allowed" % (len(rows), sum(r[0] > 1 for r in rows)))
    return sum(r[0] > 1 for r in rows)


if __name__ == "__main__":
    sys.exit(int(main() > 0))
