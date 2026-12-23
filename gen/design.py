#!/usr/bin/env python3
"""The design arithmetic: every value a data sheet's equation chooses, computed once, fitted to a stocked value, and
checked again AS FITTED. The schematic's blocks take the values from here (V["..."]); the notes, the firmware's
constants and docs/DESIGN_NUMBERS.md are written from the same results.

    python3 gen/design.py          print, check, write docs/DESIGN_NUMBERS.md and build/design.json

Standard library only, so KiCad's own Python can import it. A check that fails ends the build.
Sources are the data sheets listed in docs/DATASHEETS.md; "est" marks an estimate.
"""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

E24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0, 3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
E96 = [round(10 ** (i / 96.0), 2) for i in range(96)]
V = {}          # name -> value, ohms, farads, volts, amperes
ROWS = []       # (group, name, text, source)
BAD = []


def near(x, series=E96):
    d = 10 ** math.floor(math.log10(x))
    return min((m * k for m in series for k in (d, d * 10, d / 10)), key=lambda v: abs(math.log(v / x)))


def fmt_r(x):
    for lim, k, s in ((1e6, 1e6, "M"), (1e3, 1e3, "k"), (1, 1, "R")):
        if x >= lim:
            t = ("%.4g" % (x / k))
            return t.replace(".", s) if "." in t else t + s
    return ("%.4g" % (x * 1e3)) + "m"


def put(group, name, val, text, src=""):
    V[name] = val
    ROWS.append((group, name, text, src))
    return val


def need(what, ok, detail=""):
    if not ok:
        BAD.append("%s: %s" % (what, detail))
    ROWS.append(("checks", "ok" if ok else "FAIL", "%s: %s" % (what, detail), ""))


par = lambda *r: 1.0 / sum(1.0 / x for x in r)

# ---- Jason's figures (CLAUDE_CODE_CHAT.md, the questions under Prompt 7) ----------------------------------------------
IN_V, IN_A = 12.0, 20.0
OUT12_A, OUT12_TOTAL = 3.0, 8.0
SUP_A, SUP_W, SUP_VMAX = 5.0, 60.0, 20.0
USBC_A, USBA_A = 3.0, 1.5
RAIL5_A = 10.0

# ---- the electronic fuses, TPS259474L (SLVSFC9C) -----------------------------------------------------------------------
G = "electronic fuses"
def ilm(name, amps, what):
    r = near(3334.0 / amps)
    put(G, name, r, "%s: R(ILM) %s limits at %.2f A" % (what, fmt_r(r), 3334.0 / r), "equation for ILIM: 3334 / R")
    need("R(ILM) %s in range" % name, 549 <= r <= 6650, "%s, 549 to 6650 ohm" % fmt_r(r))
    return 3334.0 / r
i12 = ilm("R_ILM_12V", 3.9, "a 12 V output")
iua = ilm("R_ILM_USBA", 2.2, "a USB-A port")
iuc = ilm("R_ILM_USBC", 3.6, "a USB-C port from the 5 V rail")
isc = ilm("R_ILM_SUP", 5.5, "a USB-C port from its programmable supply")
OV_T, OV_LO, OV_HI = 1.20, 1.183, 1.223        # VOV(R), the table's minimum, typical and maximum
r2 = 10e3
r1 = near((5.70 / OV_T - 1) * r2)
OV_LOW, OV_HIGH = OV_LO * (1 + r1 * .99 / r2 / 1.01) - .1e-6 * r1, OV_HI * (1 + r1 * 1.01 / r2 / .99) + .1e-6 * r1
put(G, "R_OV_TOP", r1, "over-voltage lock-out divider %s over 10k: trips at %.2f V (%.2f to %.2f V)" % (
    fmt_r(r1), OV_T * (1 + r1 / r2), OV_LOW, OV_HIGH), "OVLO rising 1.20 V, 0.1 uA into the pin")
put(G, "R_OV_BOT", r2, "")
need("a locked port never passes 5.9 V", OV_HIGH < 5.9, "%.3f V at worst" % OV_HIGH)
need("a port at 5.5 V is not cut off", OV_LOW > 5.45, "lowest trip %.2f V" % OV_LOW)
need("the OVLO pin with 22 V on a locked supply", 22 / (1 + r1 / r2) < 6.5 * .8, "%.2f V; 6.5 V is the pin's absolute maximum, and the 1.5 V recommended is for setting the threshold: the bench tries it at 20 V" % (22 / (1 + r1 / r2)))
put(G, "C_DVDT", 4.7e-9, "slew 4.7 nF: %.2f V/ms, so 12 V in %.0f ms and %.2f A into 1000 uF" % (2000 / 4700., 12 / (2000 / 4700.), 2000 / 4700.), "2000 / C(pF)")
need("limit under the monitor's full scale", i12 * .02 < 0.08192 and iua * .02 < .08192 and isc * .01 < .08192,
     "%.1f, %.1f and %.1f mV of 81.92 mV" % (i12 * 20, iua * 20, isc * 10))

# ---- 5 V rail, TPS56A37 (SLVSHC9) -------------------------------------------------------------------------------------
G = "5 V rail"
r5 = near((5.1 / 0.6 - 1) * 10e3)
v5 = 0.6 * (1 + r5 / 10e3)
put(G, "R_FB_5V", r5, "feedback %s over 10k: %.2f V" % (fmt_r(r5), v5), "0.6 V at FB")
L, f = 3.3e-6, 500e3
rip = v5 * (IN_V - v5) / (IN_V * L * f)
put(G, "L_5V", L, "3.3 uH: ripple %.2f A, peak %.1f A at %.0f A" % (rip, RAIL5_A + rip / 2, RAIL5_A), "equations 8, 9")
need("5 V inductor saturation", RAIL5_A + rip / 2 < 16, "%.1f A peak, MWSA1004S-3R3MT 16 A" % (RAIL5_A + rip / 2))
need("5 V inductor heating", RAIL5_A <= 11, "10 A, rated 11 A")
RAIL5_CONT = 8.0
SH5, CU5 = 5e-3, 5.9e-3          # the rail's own shunt, behind the feedback's point, and the copper from there to the farthest USB-C port and back (a reviewer's field solution, 2026-12-23: 47 mV at 8 A)
drop = USBC_A * (0.045 + 0.010) + RAIL5_CONT * (SH5 + CU5)
v5_least, v5_most = (ref * (1 + r5 / 10e3 * k) for ref, k in ((0.591, 0.999 / 1.001), (0.609, 1.001 / 0.999)))      # FB over the whole temperature range (page 5), resistors of 0.1 %
need("5 V at a USB-C port at 3 A, the rail at 8 A", v5_least - drop > 4.75, "%.3f V at worst (USB-C asks 4.75 V): %.3f V at the converter, less %.0f mV in the fuse and the port's shunt, %.0f in the rail's, %.0f in copper" % (
    v5_least - drop, v5_least, USBC_A * 55, RAIL5_CONT * SH5 * 1e3, RAIL5_CONT * CU5 * 1e3))
need("the LEDs stand the 5 V rail", v5_most < 5.3, "%.2f V at most; WS2812B-2020-V6 5.3 V" % v5_most)
def loss5(a, hot=1.4):
    d5 = v5 / IN_V
    return a * a * (19.4e-3 * d5 + 8.5e-3 * (1 - d5)) * hot + 0.5 * IN_V * a * 20e-9 * f + 0.1       # 20 ns of edges, est
put(G, "P_5V", loss5(10), "loss in the chip %.1f W at 10 A (%.0f C rise at 30 C/W), %.1f W at 8 A (%.0f C)" % (
    loss5(10), 30 * loss5(10), loss5(8), 30 * loss5(8)), "19.4 and 8.5 mohm x1.4 hot; 20 ns of edges, est; 30 C/W on TI's board")
put(G, "RAIL5_CONT", RAIL5_CONT, "the firmware shares out 8 A continuously; 10 A for minutes, watched by a thermistor beside the chip")
need("5 V converter at 8 A in a 40 C room", 40 + 30 * loss5(8) < 110, "junction about %.0f C" % (40 + 30 * loss5(8)))

# ---- 3.3 V rail, TPS62933P (SLUSEA4D) ---------------------------------------------------------------------------------
G = "3.3 V rail"
r33 = near((3.3 / 0.8 - 1) * 10e3)
v33 = 0.8 * (1 + r33 / 10e3)
put(G, "R_FB_3V3", r33, "feedback %s over 10k: %.3f V" % (fmt_r(r33), v33), "0.8 V at FB")
need("3.3 V stays under the isolator's 3.5 V", v33 * 1.03 < 3.5, "%.2f V at most" % (v33 * 1.03))
LOAD33 = [("four USB2514B, 80 + 3 x 25 mA each with every port at high speed", 620), ("three RP2354A (est 50 mA each)", 150),
          ("the isolator's bench side, 69 mA at most", 69), ("two ADS131M08, est", 12), ("monitors, switches, expanders, est", 30),
          ("eight photo-relay LEDs at 5 mA", 40), ("two Qwiic sockets at 250 mA", 500)]
i33 = sum(m for _, m in LOAD33) / 1000.
rip33 = 3.3 * (12 - 3.3) / (12 * 4.7e-6 * 500e3)
put(G, "I_3V3", i33, "load %.2f A at most, of 3 A" % i33, "; ".join("%s %d mA" % x for x in LOAD33))
rpg = put(G, "R_PG", 10e3, "PG's pull-up 10k: %.2f mA for an output good to 0.5" % (v33 / 10), "TPS62933P 6.3")
rh = put(G, "R_HUBRST", 47e3, "each of hubs A's and C's resets hangs on PG_3V3 by 47k; the expander pulls it down")
v_pg = lambda r, lo=v33 * .97: (lo / rpg - 20e-6) / (1 / rpg + 2 / r)         # both pulled to 0 V, 10 uA into each of the other two hubs' pins
need("the other two hubs run while hubs A and C are held in reset", v_pg(rh * .99) > 2.0, "PG_3V3 falls to %.2f V, a USB2514B wants 2.0 V (with 10k it was %.2f V)" % (v_pg(rh * .99), v_pg(10e3)))
need("a hub's reset goes high through it", v33 * .97 - 40e-6 * rpg - 10e-6 * rh > 2.0, "%.2f V with 10 uA into each of four pins" % (v33 * .97 - 40e-6 * rpg - 10e-6 * rh))
need("3.3 V inductor", i33 + rip33 / 2 < 2.0, "%.2f A peak, FNR4020S4R7MT 2 A" % (i33 + rip33 / 2))

# ---- the programmable supplies, TPS55288 (SLVSF01B) -------------------------------------------------------------------
G = "programmable supplies"
rl = near(330000 / 10.5)
put(G, "R_ILIM_SUP", rl, "inductor limit R(ILIM) %s: %.1f A average" % (fmt_r(rl), 330000 / rl), "330000 / R above 1.67 V")
def most_amps(v, r=1.0):
    """The average inductor limit falls below 1.67 V of output (SLVSF01B 7.3.9, equation 5); in buck the inductor's current is the output's. r: the limit's spread, est."""
    return min(1, 0.6 * v) * 330000 / rl * r
put(G, "I_SUP_LOW", most_amps(.8), "at 0.8 V the inductor limit allows %.1f A (%.1f A at least, est), at 1.0 V %.1f A: the full 5 A are there from 1.0 V up" % (most_amps(.8), most_amps(.8, .85), most_amps(1.0)), "330000 x 0.6 V(OUT) / R below 1.67 V")
need("5 A from 1.0 V up", most_amps(1.0, .85) > SUP_A, "%.2f A at least" % most_amps(1.0, .85))
put(G, "V_SUP_SHUNT", SUP_A * 10e-3, "the converter regulates before its 10 mohm shunt: the jack is %.0f mV lower at 5 A" % (SUP_A * 10), "the shunt between VOUT and the jack")
SUP_C = 6 * 22e-6 + 100e-6 + 22e-6
rbl = put(G, "R_BLEED", 4.7e3, "bleeder 4k7 and the port's 47k4: %.0f uF fall from 20 to 0.8 V in %.1f s when the enable is simply gone" % (SUP_C * 1e6, par(4.7e3, 47.4e3) * SUP_C * math.log(25)), "the capacitors as printed; at 20 V they have less")
put(G, "T_EMPTY", SUP_C * 19.2 / 40e-3, "the converter's own sink does it in %.0f ms (%.0f at most), but only with its enable high and its output off" % (SUP_C * 19.2 / .1 * 1e3, SUP_C * 19.2 / .04 * 1e3), "I(DISCHG) 40, 100, 170 mA")
need("the firmware waits long enough for it", SUP_C * 19.2 / .04 < .2, "%.0f ms of 200 (EMPTY_US in outlet.c)" % (SUP_C * 19.2 / .04 * 1e3))
eff = 0.93
il = SUP_W / eff / 11.4
d = 1 - 11.4 / SUP_VMAX
ripb = 11.4 * d / (4.7e-6 * 400e3)
put(G, "IL_SUP", il, "60 W at 20 V from 11.4 V: inductor %.1f A average, %.1f A ripple, %.1f A peak" % (il, ripb, il + ripb / 2), "est 93 % efficient")
need("supply inductor", il + ripb / 2 < 15 and il < 9, "FXL1040-4R7-M: 15 A saturation, 9 A heating")
need("supply inductor limit clears full power", 330000 / rl > il * 1.2, "%.1f A over %.1f A" % (330000 / rl, il))
i5 = SUP_A + 5 * (12.6 - 5) / (12.6 * 4.7e-6 * 400e3) / 2
need("5 A at low voltage", i5 < 15, "%.1f A peak in buck" % i5)
put(G, "P_SUP", SUP_W * (1 / eff - 1), "loss %.1f W a channel at 60 W, spread over the chip, two FETs and the inductor" % (SUP_W * (1 / eff - 1)), "est")

# ---- 12 V input, LM74800-Q1 (SNOSD95C) --------------------------------------------------------------------------------
G = "12 V input"
rov = near((15.5 / 1.231 - 1) * 10e3)
put(G, "R_OVIN_TOP", rov, "cut-off divider %s over 10k: %.1f V" % (fmt_r(rov), 1.231 * (1 + rov / 10e3)), "V(OVR) 1.195, 1.231, 1.267 V")
need("a 12 V supply 10 % high is not cut off", 1.195 * (1 + rov * .98 / 10e3) > 13.2, "lowest cut-off %.1f V" % (1.195 * (1 + rov * .98 / 10e3)))
need("the 12 V outputs never pass 16.5 V", 1.267 * (1 + rov * 1.02 / 10e3) < 16.5, "highest cut-off %.1f V" % (1.267 * (1 + rov * 1.02 / 10e3)))
ruv = near((9.8 / 1.23 - 1) * 10e3)
put(G, "R_UVIN_TOP", ruv, "turn-on divider %s over 10k: %.1f V" % (fmt_r(ruv), 1.231 * (1 + ruv / 10e3)), "V(UVLOR) 1.231 V, falling 1.132 V")
put(G, "P_INFET", IN_A ** 2 * 1.4e-3 * 1.4, "%.2f W in each input FET at 20 A, hot" % (IN_A ** 2 * 1.4e-3 * 1.4), "BSC014N04LS 1.4 mohm, x1.4 hot, est")
put(G, "P_INSH", IN_A ** 2 * 1e-3, "%.2f W in the 1 mohm input shunt; 20 mV of 81.92" % (IN_A ** 2 * 1e-3))

# Switching on: the gate's 39 to 75 uA into 1 uF ramp the whole 12 V plane. Behind the cut-off stand 8 x 220 uF (20 % high) and 24 x 22 uF (half of it
# left at 12 V, an estimate). The MOSFET carries that current with the whole input across it, where its operating area is small: diagram 3 of its sheet
# (rev. 2.7) reads 4.6 A at 4 V, 0.51 A at 12 V and 0.42 A at 13.2 V for ever, 1.1 A at 12 V for 10 ms. 22 nF, as first drawn, gave 5.9 A for 5 ms.
c_bus, c_gate = 8 * 220e-6 * 1.2 + 24 * 22e-6 * .5, 1e-6
i_most = 75e-6 / (.9 * c_gate) * c_bus
put(G, "I_INRUSH", 55e-6 / c_gate * c_bus, "inrush %.2f A (%.2f A at the most) for %.0f ms into %.1f mF; %.1f W in the cut-off MOSFET at the start, %.2f J in all" % (
    55e-6 / c_gate * c_bus, i_most, 12e3 * c_gate / 55e-6, c_bus * 1e3, 12 * 55e-6 / c_gate * c_bus, .5 * c_bus * 144),
    "I(HGATE) 39, 55, 75 uA, SNOSD95C 6.5; its equation 2")
need("switch-on stays inside half the MOSFET's continuous operating area at 13.2 V", i_most < .5 * .42, "%.2f A of 0.42 A" % i_most)
need("and with the converters' 1.5 A from 7.9 V on, 5.3 V across it", 1.5 + i_most < 4.6 * (4 / 5.3) ** 2.01, "%.1f A of %.1f A" % (1.5 + i_most, 4.6 * (4 / 5.3) ** 2.01))

# ---- USB-C CC pull-ups to 3.3 V, behind 2.2 k in each CC wire ---------------------------------------------------------
G = "USB-C CC"
RS = 2.2e3
targets = [("0.5 A", 36e3, .20), ("1.5 A", 12e3, .05), ("3 A", 4.7e3, .05)]
have, prev = [], None
for k, (nm, tot, tol) in enumerate(targets):
    want = tot - RS
    r = near(want if prev is None else 1 / (1 / want - 1 / prev))
    have.append(r)
    prev = par(*have)
    got = prev + RS
    put(G, "R_CC%d" % (k + 1), r, "line %d: %s; lines 1 to %d high give %.2f k (%s wants %.1f k +-%d %%)" % (k + 1, fmt_r(r), k + 1, got / 1e3, nm, tot / 1e3, tol * 100),
        "USB Type-C, pull-ups to 3.3 V")
    need("CC pull-up for " + nm, abs(got / tot - 1) < tol - .012, "%.2f %% off" % (100 * (got / tot - 1)))
i20 = (20 - 4.0) / RS
put(G, "R_CC_SER", RS, "20 V on a CC wire: %.1f mA into the clamp, %.0f mW in the 2.2 k (0805, a 250 mW part)" % (i20 * 1e3, i20 ** 2 * RS * 1e3))
off20 = (20 - 0.7) ** 2 / RS                       # the unit off: the clamp's diode into a rail at 0 V
need("2.2 k with 20 V on CC", off20 < .7 * .25, "%.0f mW, %.0f with the unit off, of 250 (C317266, by JLCPCB's description)" % (i20 ** 2 * RS * 1e3, off20 * 1e3))

# ---- voltage inputs, ADS131M08 (SBAS950B) -----------------------------------------------------------------------------
G = "voltage inputs"
rb = 39.2e3
eff_b = par(rb, 330e3)
fs = 1.2 * (1e6 + eff_b) / eff_b
put(G, "R_VIN_BOT", rb, "1M over 39k2 (and the ADC's 330 k): full scale +-%.1f V; the 330 k is part of the divider, so each channel is calibrated" % fs, "+-1.2 V, 330 k at gain 1")
need("voltage input range", fs * .96 > 30, "+-%.1f V within 0.96 of full scale" % (fs * .96))
put(G, "C_VIN", 1e-9, "1 nF: %.1f kHz" % (1 / (2 * math.pi * par(1e6, eff_b) * 1e-9) / 1e3))
need("100 V on an input", 100 / 1e6 < 10e-3, "0.1 mA into a pin good for 10 mA")

# ---- the power budget -------------------------------------------------------------------------------------------------
G = "power budget"
P5 = RAIL5_A * v5
BUD = [("eight USB ports", "4 x %.1f A + 4 x %.1f A = %.0f A asked, the rail gives %.0f A" % (USBA_A, USBC_A, 4 * USBA_A + 4 * USBC_A, RAIL5_A), P5, P5 / .92),
       ("four programmable supplies", "60 W each", 4 * SUP_W, 4 * SUP_W / eff),
       ("eight 12 V outputs", "3 A each, 8 A in all", OUT12_TOTAL * 12, OUT12_TOTAL * 12),
       ("the unit itself", "3.3 V rail at its most, LEDs", i33 * 3.3 + 1.5, (i33 * 3.3) / .88 + 1.7)]
tot = sum(b[3] for b in BUD)
put(G, "P_ALL", tot, "everything at once would ask %.0f W of a %.0f W input: the firmware shares it out" % (tot, IN_V * IN_A))
need("three of the four groups' typical use fits", BUD[0][3] + BUD[2][3] + BUD[3][3] < 240, "%.0f W with the supplies idle, leaving %.0f W for them" % (
    BUD[0][3] + BUD[2][3] + BUD[3][3], 240 - BUD[0][3] - BUD[2][3] - BUD[3][3]))


def main():
    L = ["# Design numbers", "", "Written by `gen/design.py`; do not edit. Values are as fitted, not as computed. Sources: `docs/DATASHEETS.md`.", "",
         "## Power budget", "", "| Load | How much | Delivered, W | From the 12 V input, W |", "|---|---|---|---|"]
    L += ["| %s | %s | %.0f | %.0f |" % b for b in BUD] + ["| **All at once** | | | **%.0f** (the input gives %.0f) |" % (tot, IN_V * IN_A), ""]
    for g in dict.fromkeys(r[0] for r in ROWS if r[0] not in ("checks", "power budget")):
        L += ["## " + g[0].upper() + g[1:], "", "| Name | Value | Source |", "|---|---|---|"]
        L += ["| `%s` | %s | %s |" % r[1:] for r in ROWS if r[0] == g and r[2]] + [""]
    L += ["## Checks", "", "| | |", "|---|---|"] + ["| %s | %s |" % r[1:3] for r in ROWS if r[0] == "checks"] + [""]
    open(os.path.join(ROOT, "docs", "DESIGN_NUMBERS.md"), "w").write("\n".join(L))
    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    json.dump(V, open(os.path.join(ROOT, "build", "design.json"), "w"), indent=1)
    for r in ROWS:
        if r[2]:
            print("%-22s %-11s %s" % r[:3])
    print("\n%d checks, %d failed" % (sum(r[0] == "checks" for r in ROWS), len(BAD)))
    for b in BAD:
        print("FAIL", b)
    return 1 if BAD else 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
