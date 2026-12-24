#!/usr/bin/env python3
"""digital.py - the fast single-ended lines on the copper as laid: the ADCs' SPI and clock, SYNC, the lamps' chain, the probes' sockets with a cable.
Asked of each: does the wire stay within what its receivers stand, does an edge pass the thresholds once, and is there time left.
The controller's pads from the typical curves of its data sheet (figure 154, at 10 mA): 4 mA setting 30 ohm low and 45 high, 2 mA setting 45 and 70; 30 % either way
and edges of 1.2 to 5 ns with the slow slew rate are estimates. The other chips give no resistance: 25 to 75 ohm.
    python3 sim/spice/digital.py [2 or 4: the pads' setting, mA]"""
import sys

import numpy as np

import deck as DK

V = 3.3
PAD = {4: (30, 45), 2: (45, 70), 0: (45, 45)}                              # setting, mA: ohm low, high. 0: another chip
DRIVER = {"strong": (0.7, 1.2), "usual": (1, 2.5), "weak": (1.5, 5.0)}     # of that; ns from end to end
SETTING = 2                                                                # hal_rp2350.c, for the ADCs' wires
C_PIN = {"RP2354A": 5, "ADS131M08": 5, "SN74AHCT1G125": 4, "WS2812B-2020": 5, "SN74LV1T34": 4}     # pF. RP2350: 5 in its sheet's table; the others give none for a pin or a typical 4


def line(nets, src, ends, drv, parts=(), v=V, cable=None, pad=(45, 45), pulse=60):
    """One pulse from `src` (ref, pin) through nets and parts: {end: (peak, dip, times it passes 20 % and 80 % too often, ns to 80 % up, ns to 20 % down)}"""
    d = DK.Deck("line")
    for n in nets:
        d.copper(n, longest=3)
    for p in parts:
        d.part(p)
    k, tr = drv
    d.add("Vs s 0 PULSE(0 %g 5n %gn %gn %gn 1)" % (v, tr, tr, pulse), "Bs s %s I=V(s,%s)/(V(s) > %g ? %g : %g)" % (d.pin(*src), d.pin(*src), v / 2, k * pad[1], k * pad[0]), "Cs %s 0 5p" % d.pin(*src))
    at = {}
    for ref, pin in ends:
        at[ref] = d.pin(ref, pin)
        kind = d.comps[ref]["value"]
        d.add("Ce_%s %s 0 %gp" % (ref, at[ref], next((x for k, x in C_PIN.items() if kind.startswith(k)), 5)))
    if cable:                                                           # a debug cable's three wires, 150 mm, some 120 ohm and 6 ns/m, and 10 pF of a target behind 50 mm of its board
        a = d.pin(*cable)
        d.add("Tk %s 0 far 0 Z0=120 TD=0.9n" % a, "Tb far 0 tgt 0 Z0=60 TD=0.35n", "Cb tgt 0 10p", "Rb tgt 0 1e7")
        at["target"] = "tgt"
    o = d.tran(0.05e-9, (pulse + 80) * 1e-9, most=0.05e-9, want=[x.lower() for x in at.values()])
    t, out = o["time"] * 1e9, {}
    for k, n in at.items():
        y = o[n.lower()] / v
        up, dn = t < 5 + pulse, t > 5 + pulse
        cross = lambda m, lv: int(np.sum(np.diff((y[m] > lv).astype(int)) != 0))      # noqa: E731
        extra = max(cross(up, .2), cross(up, .8), cross(dn, .2), cross(dn, .8)) - 1
        t80 = t[up][np.argmax(y[up] > .8)] - 5 if (y[up] > .8).any() else np.inf
        t20 = t[dn][np.argmax(y[dn] < .2)] - 5 - pulse - tr if (y[dn] < .2).any() else np.inf
        out[k] = (y.max() * v, y.min() * v, extra, t80, t20)
    return out


# "extra passes" count where a wire is a clock; SWDIO is read half a period later. The lamps' sheet has no limit for what comes in: their longest hop is shown only
LINES = [  # name, nets, from, to, parts, volts, cable, limits (above the supply, under ground)
    ("SCK", ["ADC_SCK"], ("U300", 14), [("U600", 19), ("U601", 19)], (), V, None, .3),
    ("MOSI", ["ADC_MOSI"], ("U300", 15), [("U600", 21), ("U601", 21)], (), V, None, .3),
    ("CS1", ["ADC_CS1_N"], ("U300", 13), [("U600", 17)], (), V, None, .3),
    ("CS2", ["ADC_CS2_N"], ("U300", 16), [("U601", 17)], (), V, None, .3),
    ("SYNC", ["ADC_SYNC_N"], ("U300", 37), [("U600", 16), ("U601", 16)], (), V, None, .3),
    ("MCLK, 33 ohm", ["ADC_MCLK", "ADC_CK"], ("U300", 33), [("U600", 23), ("U601", 23)], ("R600",), V, None, .3),
    ("MISO of the first", ["ADC_SDO1", "ADC_MISO", "ADC_SDO2"], ("U600", 20), [("U300", 12)], ("R601", "R602"), V, None, .3),
    ("MISO of the second", ["ADC_SDO1", "ADC_MISO", "ADC_SDO2"], ("U601", 20), [("U300", 12)], ("R601", "R602"), V, None, .3),
    ("DRDY", ["ADC_DRDY_N"], ("U600", 18), [("U300", 17)], (), V, None, .3),
    ("lamps, controller", ["LED_DATA"], ("U300", 29), [("U301", 2)], (), V, None, .5),
    ("lamps, first", ["LED_5V", "LED_0"], ("U301", 4), [("D300", 3)], ("R314",), 5.1, None, .5),
    ("lamps, longest", ["LED_1"], ("D300", 1), [("D2102", 3)], (), 5.1, None, .5),
    ("probe SWCLK", ["PRB1_SWCLK", "PRB1_J_SWCLK"], ("U350", 16), [], ("R355",), V, ("J350", 1), .5),
    ("probe SWDIO", ["PRB1_SWDIO", "PRB1_J_SWDIO"], ("U350", 18), [("U351", 2)], ("R356",), V, ("J350", 3), .5),
    ("probe TX", ["PRB1_TX", "PRB1_J_TX"], ("U350", 7), [], ("R357",), V, ("J351", 1), .5)]


def main(setting=SETTING, only=""):
    bad, t = 0, {}
    print("%-20s %-7s %-7s peak V (limit)  dip V  extra passes  ns to 80 %% up, 20 %% down" % ("line", "driver", "at"))
    for name, nets, src, ends, parts, v, cable, lim in LINES:
        if only and only not in name:
            continue
        for k, drv in DRIVER.items():
            for ref, (hi, lo, extra, a, b) in line(nets, src, ends, drv, parts, v, cable, PAD[(setting if name[0] in "SMC" and src[0] == "U300" else 4) if src[0][:2] in ("U3", "U4") and src[0] != "U301" else 0]).items():
                # beyond the limit the pin's own diodes conduct: what the wire, some 60 ohm, can then drive into them. ADS131M08 and RP2350: 10 mA at most
                mA = max(hi - v - lim, -lim - lo, 0) / 60 * 1e3
                ok = (mA < 10 or "longest" in name) and (extra == 0 or "SWDIO" in name) and np.isfinite(a + b)
                t[name, k, ref] = a, b
                bad += not ok
                print("%-20s %-7s %-7s %5.2f (%.1f)     %5.2f  %d             %5.1f %5.1f %s%s" % (
                    name, k, ref, hi, v + lim, lo, extra, a, b, " %.0f mA into the pin" % mA if mA else "", "" if ok else "  <-"))
    # time: SPI mode 1 at 7.5 MHz: both sides put out at the rising edge and read at the falling one, 66.7 ns later. ADS131M08 at 2.7 V: DIN 5 ns before and
    # 10 after, DOUT at most 20 ns after the edge (6.7). The controller: 10 ns from its pad to the register (an estimate, two stages of synchroniser are off for SPI)
    half = 1e3 / 7.5 / 2
    for ref in ("U600", "U601") if not only else ():
        sck = {k: t["SCK", k, ref] for k in DRIVER}
        mosi = {k: t["MOSI", k, ref] for k in DRIVER}
        su = half + min(x[1] for x in sck.values()) - max(max(x) for x in mosi.values())
        ho = half - max(x[1] for x in sck.values()) + 0
        miso = t["MISO of the %s" % ("first" if ref == "U600" else "second"), "weak", "U300"]
        rd = half - max(x[0] for x in sck.values()) - 20 - max(miso) - 10
        print("%s: DIN %.0f ns before the edge (5), %.0f after (10); DOUT %.0f ns to spare at the controller" % (ref, su, ho, rd))
        bad += su < 5 or ho < 10 or rd < 0
    print("%d outside" % bad)
    return bad


if __name__ == "__main__":
    sys.exit(int(main(int(sys.argv[1]) if len(sys.argv) > 1 else SETTING) > 0))
