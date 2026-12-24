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
RAIL5_A = 8.0            # what the firmware lets the ports' limits add up to
RAIL5_TRIP = 10.0        # and above this the rail's own monitor switches everything off, in hardware. 11 A until the second review (2026-12-24): the converter's own valley limit is
                         # 10 A at the least (SLVSHC9 page 5), 10.9 A of output with the ripple, and it must not be the first to act: it hiccups, and nothing says why

# ---- the electronic fuses, TPS259474L (SLVSFC9C) -----------------------------------------------------------------------
G = "electronic fuses"
def ilm(name, amps, what):
    r = near(3334.0 / amps)
    put(G, name, r, "%s: R(ILM) %s limits at %.2f A" % (what, fmt_r(r), 3334.0 / r), "equation for ILIM: 3334 / R")
    need("R(ILM) %s in range" % name, 549 <= r <= 6650, "%s, 549 to 6650 ohm" % fmt_r(r))
    return 3334.0 / r
# The most that a limit may be set to; the firmware's table comes from here (gen/firmware_tables.py). Each fuse has to carry that much, for otherwise it trips before the monitor that
# is to say why: until Kimi's review of 2026-12-23 the fuses were compared with the outlets' ratings alone, and three of them could open up to 5 % under these.
MOST = put(G, "MOST_A", dict(USBA=2.0, USBC=3.3, OUT12=3.5, SUP=SUP_A), "the highest limits that a command may set: 2 A at USB-A, 3.3 at USB-C (a cable without a marker is made for 3), 3.5 at a 12 V output, 5 at a supply", "decided")
i12 = ilm("R_ILM_12V", 4.04, "a 12 V output")
iua = ilm("R_ILM_USBA", 2.33, "a USB-A port")
iuc = ilm("R_ILM_USBC", 3.85, "a USB-C port from the 5 V rail")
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
# The table for ILIM: 11 % low to 9 % high at 750 and at 1650 ohm. After a short circuit the fuse waits 30 us and conducts again AT this limit (7.3.5.4), which
# nothing in it latches until it is too hot: its monitor's limit lies lower, and does.
LOWEST = 5.4 * 549 / 3334                                                     # the table's lowest against the equation: 0.889 at 549 ohm, 0.891 at 750 and 1650
LEAST = {k: i * LOWEST / 1.01 for k, i in (("OUT12", i12), ("USBA", iua), ("USBC", iuc), ("USBC from its supply", isc))}      # and the resistor's 1 %
need("every fuse carries the highest limit that its outlet can be set to", all(LEAST[k] > 1.015 * MOST[k[:5].split(" ")[0]] for k in LEAST),
     ", ".join("%s %.2f A at least for %.1f" % (k, LEAST[k], MOST[k[:5].split(" ")[0]]) for k in LEAST))
need("the highest limits lie within the monitors' range", max(MOST["OUT12"] * .02, MOST["USBA"] * .02, MOST["USBC"] * .01, 6.05 * .01) < .08192 * .98, "70 mV at a 12 V output's 3.5 A, of 81.92; what is over 4.1 A there reads as 4.1")

# ---- 5 V rail, TPS56A37 (SLVSHC9) -------------------------------------------------------------------------------------
G = "5 V rail"
r5 = near((5.1 / 0.6 - 1) * 10e3)
v5 = 0.6 * (1 + r5 / 10e3)
put(G, "R_FB_5V", r5, "feedback %s over 10k: %.2f V" % (fmt_r(r5), v5), "0.6 V at FB")
L, f = 3.3e-6, 500e3
rip = v5 * (IN_V - v5) / (IN_V * L * f)
put(G, "L_5V", L, "3.3 uH: ripple %.2f A, peak %.1f A at %.0f A" % (rip, RAIL5_A + rip / 2, RAIL5_A), "equations 8, 9")
# The coils' tables have two columns, "Max." and "Typ.": the first is what every piece holds. Saturation: 30 % less inductance. Heating: 20 C ("Max.") on the two big ones, 40 on FNR4020S.
need("5 V inductor saturation", RAIL5_TRIP + rip / 2 < 12.8, "%.1f A peak where the rail's monitor trips, MWSA1004S-3R3MT 12.8 A at least (16 typical). In a short the converter's own limit acts, up to 13.8 A in the valley: %.1f A at the peak, past what every piece holds and under the typical one, for the 256 us before it hiccups" % (RAIL5_TRIP + rip / 2, 13.8 + rip))
need("the 5 V rail's monitor trips before the converter limits", RAIL5_TRIP < 10 + rip / 2 - .3, "%.1f A, and the converter from %.1f A (valley limit 10 A at the least, half the ripple)" % (RAIL5_TRIP, 10 + rip / 2))
need("5 V inductor heating", math.hypot(RAIL5_A, rip / 12 ** .5) <= 9.5, "%.1f A rms, 9.5 A for a rise of 20 C at the most" % math.hypot(RAIL5_A, rip / 12 ** .5))
RAIL5_CONT = RAIL5_A
SH5, CU5 = 5e-3, 5.9e-3          # the rail's own shunt, behind the feedback's point, and the copper from there to the farthest USB-C port and back (a reviewer's field solution, 2026-12-23: 47 mV at 8 A)
drop = USBC_A * (0.045 + 0.010) + RAIL5_CONT * (SH5 + CU5)
v5_least, v5_most = (ref * (1 + r5 / 10e3 * k) for ref, k in ((0.591, 0.999 / 1.001), (0.609, 1.001 / 0.999)))      # FB over the whole temperature range (page 5), resistors of 0.1 %
need("5 V at a USB-C port at 3 A, the rail at 8 A", v5_least - drop > 4.75, "%.3f V at worst (USB-C asks 4.75 V): %.3f V at the converter, less %.0f mV in the fuse and the port's shunt, %.0f in the rail's, %.0f in copper" % (
    v5_least - drop, v5_least, USBC_A * 55, RAIL5_CONT * SH5 * 1e3, RAIL5_CONT * CU5 * 1e3))
need("the LEDs stand the 5 V rail", v5_most < 5.3, "%.2f V at most; WS2812B-2020-V6 5.3 V" % v5_most)
def loss5(a, hot=1.4):
    d5 = v5 / IN_V
    return a * a * (19.4e-3 * d5 + 8.5e-3 * (1 - d5)) * hot + 0.5 * IN_V * a * 20e-9 * f + 0.1       # 20 ns of edges, est
put(G, "P_5V", loss5(8), "loss in the chip %.1f W at 8 A (%.0f C rise at 30 C/W)" % (loss5(8), 30 * loss5(8)), "19.4 and 8.5 mohm x1.4 hot; 20 ns of edges, est; 30 C/W on TI's board")
put(G, "RAIL5_CONT", RAIL5_CONT, "the firmware shares out 8 A: with more, a USB-C port at 3 A would have less than 4.75 V")
need("5 V converter at 8 A in a 40 C room", 40 + 30 * loss5(8) < 110, "junction about %.0f C" % (40 + 30 * loss5(8)))

# ---- 3.3 V rail, TPS62933P (SLUSEA4D) ---------------------------------------------------------------------------------
G = "3.3 V rail"
r33 = near((3.3 / 0.8 - 1) * 10e3)
v33 = 0.8 * (1 + r33 / 10e3)
put(G, "R_FB_3V3", r33, "feedback %s over 10k: %.3f V" % (fmt_r(r33), v33), "0.8 V at FB")
need("3.3 V stays under the isolator's 3.5 V", v33 * 1.03 < 3.5, "%.2f V at most" % (v33 * 1.03))
LOAD33 = [("four USB2514B, 80 + 3 x 25 mA each with every port at high speed", 620), ("three RP2354A (est 50 mA each)", 150),
          ("the isolator's bench side, 69 mA at most", 69), ("two ADS131M08, est", 12), ("monitors, switches, expanders, est", 30),
          ("eight photo-relay LEDs at 9.5 mA", 76), ("two Qwiic sockets at 250 mA", 500)]
i33 = sum(m for _, m in LOAD33) / 1000.
rip33 = 3.3 * (12 - 3.3) / (12 * 4.7e-6 * 500e3)
put(G, "I_3V3", i33, "load %.2f A at most, of 3 A" % i33, "; ".join("%s %d mA" % x for x in LOAD33))
rpg = put(G, "R_PG", 6.8e3, "PG's pull-up 6k8: %.2f mA for an output good to 0.5" % (v33 / 6.8), "TPS62933P 6.3")
need("PG pulls low", v33 * 1.03 / 6.73e3 < .52e-3, "%.2f mA, 0.3 V at 0.5 mA" % (v33 * 1.03 / 6.73))
rh = put(G, "R_HUBRST", 47e3, "each of hubs A's and C's resets hangs on PG_3V3 by 47k; the expander pulls it down")
v_pg = lambda r, lo=v33 * .97: (lo / rpg - 20e-6) / (1 / rpg + 2 / r)         # both pulled to 0 V, 10 uA into each of the other two hubs' pins
need("the other two hubs run while hubs A and C are held in reset", v_pg(rh * .99) > 2.0, "PG_3V3 falls to %.2f V, a USB2514B wants 2.0 V" % v_pg(rh * .99))
v_one = (v33 * .97 / (rpg * 1.01) - 31e-6) / (1 / (rpg * 1.01) + 1 / (rh * .99)) - 10e-6 * rh * 1.01      # one pulled down, 10 uA into each of the other three pins, 1 into PG
need("and hub C runs while A is held in reset, and A while C is", v_one > 2.0, "%.2f V at its pin (with 10k it was 1.91)" % v_one)
need("a hub's reset goes high through it", v33 * .97 - 40e-6 * rpg - 10e-6 * rh > 2.0, "%.2f V with 10 uA into each of four pins" % (v33 * .97 - 40e-6 * rpg - 10e-6 * rh))
rip33m = 3.3 * (12.6 - 3.3) / (12.6 * 4.7e-6 * .8 * 450e3)                  # a coil 20 % low, the converter at its slowest
irms = math.hypot(i33, rip33m / 12 ** .5)
need("3.3 V inductor saturation, in an overload too", 7.5 > 5.8 > i33 + rip33m / 2, "%.2f A peak at worst; the converter's own limit is 5.8 A at the most, FXL0630-4R7-M has 7.5 A at least (until Kimi's review: a coil of 2.35 A, "
     "enough for the load and not for a short)" % (i33 + rip33m / 2))
need("3.3 V inductor heating", irms < 5.5, "%.2f A rms at the very most; 20 C at 5.5 A" % irms)
vled = (2.6 - 1.5) / (200 * 1.01)
put(G, "R_RELAY", 200., "a photo-relay's LED: %.1f mA at least (an expander's 2.6 V, an LED's 1.5 V), about %.1f" % (vled * 1e3, (3.05 - 1.15) / 200 * 1e3), "TCA6416A 6.5 at 8 mA and 3 V; GAQY212GS: 5 to 30 mA")
need("a photo-relay's LED gets its maker's 5 mA", vled >= 5e-3, "%.2f mA" % (vled * 1e3))

# ---- the programmable supplies, TPS55288 (SLVSF01B) -------------------------------------------------------------------
G = "programmable supplies"
rl = near(330000 / 10.5)
put(G, "R_ILIM_SUP", rl, "inductor limit R(ILIM) %s: %.1f A average" % (fmt_r(rl), 330000 / rl), "330000 / R above 1.67 V")
SPREAD = .85 - (.85 - 4 / 5.5) * (rl - 20e3) / 40e3 - .01                     # the table's least over its typical is 14 / 16.5 A at 20 k and 4 / 5.5 at 60 k; between them a straight line (est), and the resistor's 1 %
def most_amps(v, r=1.0):
    """The average inductor limit falls below 1.67 V of output (SLVSF01B 7.3.9, equation 5); in buck the inductor's current is the output's. r: the limit's spread."""
    return min(1, 0.6 * v) * 330000 / rl * r
put(G, "I_SUP_LOW", most_amps(.8), "at 0.8 V the inductor limit allows %.1f A (%.1f A at least, est), at 1.0 V %.1f A: the full 5 A are there from 1.1 V up" % (most_amps(.8), most_amps(.8, SPREAD), most_amps(1.0)), "330000 x 0.6 V(OUT) / R below 1.67 V")
need("5 A from 1.1 V up", most_amps(1.1, SPREAD) > SUP_A * 1.02, "%.2f A at least" % most_amps(1.1, SPREAD))
put(G, "V_SUP_SHUNT", SUP_A * 10e-3, "the converter regulates before its 10 mohm shunt: the jack is %.0f mV lower at 5 A" % (SUP_A * 10), "the shunt between VOUT and the jack")
SUP_C = 6 * 22e-6 + 100e-6 + 22e-6 + 22e-6                                    # the last at its USB-C port's fuse
rbl = put(G, "R_BLEED", 4.7e3, "bleeder 4k7 and the port's 47k4: %.0f uF fall from 20 to 0.8 V in %.1f s when the enable is simply gone" % (SUP_C * 1e6, par(4.7e3, 47.4e3) * SUP_C * math.log(25)), "the capacitors as printed; at 20 V they have less")
put(G, "T_EMPTY", SUP_C * 19.2 / 40e-3, "the converter's own sink does it in %.0f ms (%.0f at most), but only with its enable high and its output off" % (SUP_C * 19.2 / .1 * 1e3, SUP_C * 19.2 / .04 * 1e3), "I(DISCHG) 40, 100, 170 mA")
need("the firmware waits long enough for it", SUP_C * 19.2 / .04 < .2, "%.0f ms of 200 (EMPTY_US in outlet.c)" % (SUP_C * 19.2 / .04 * 1e3))
eff = 0.93
il = SUP_W / eff / 11.4
d = 1 - 11.4 / SUP_VMAX
ripb = 11.4 * d / (4.7e-6 * 400e3)
put(G, "IL_SUP", il, "60 W at 20 V from 11.4 V: inductor %.1f A average, %.1f A ripple, %.1f A peak" % (il, ripb, il + ripb / 2), "est 93 % efficient")
need("supply inductor", il + ripb / 2 < 10.4 and math.hypot(il, ripb / 12 ** .5) < 7.5, "%.1f A peak and %.1f A rms; FXL1040-4R7-M: 10.4 A saturation and 7.5 A for 20 C at the least (15 and 9 typical)" % (il + ripb / 2, math.hypot(il, ripb / 12 ** .5)))
put(G, "IL_SUP_LIMIT", 330000 / rl + ripb / 2, "in an overload the chip limits the coil at %.1f A average, %.1f A peak: over the 10.4 A at which the worst piece has lost 30 %% of its inductance, under the typical 15; a pressed-powder coil loses it gently" % (330000 / rl, 330000 / rl + ripb / 2), "FXL1040, notes 4 to 6")
need("supply inductor limit clears full power", 330000 / rl > il * 1.2, "%.1f A over %.1f A" % (330000 / rl, il))
rcomp = put(G, "R_COMP", 20e3, "compensation: 20 k, 47 nF and 100 pF: a zero at %.0f Hz, a pole at %.0f kHz, and up to %.0f kHz of bandwidth into the ceramics alone" % (
    1 / (2 * math.pi * 20e3 * 47e-9), 1 / (2 * math.pi * 20e3 * 100e-12) / 1e3, .2256 * 190e-6 * 20e3 / (2 * math.pi * .055 * 230e-6) / 1e3),
    "SLVSF01B equations 19 to 26; margins with a user's capacitors: sim/spice/loops.py")
# As a buck. In boost at 20 V the crossover is lower by 1 - D, about 150 Hz, under the zero: sim/spice/loops.py has the margins there (second review, 2026-12-24)
need("compensation zero with 2200 uF on the jack", 1 / (2 * math.pi * 20e3 * 47e-9) < .0564 * 190e-6 * 20e3 / (2 * math.pi * .055 * 2350e-6), "%.0f Hz; as a buck the loop crosses at %.0f Hz and more" % (
    1 / (2 * math.pi * 20e3 * 47e-9), .0564 * 190e-6 * 20e3 / (2 * math.pi * .055 * 2350e-6)))
rgate = put(G, "R_GATE_SUP", 4.7, "4.7 ohm in the upper gate: up to 29.8 V across the lower transistor as it takes the current from its diode, 33.8 without (30 V, 36 for 100 ns); some 5 ns slower, %.2f W more at 5 A" % (.5 * 12.6 * 6 * 10e-9 * 400e3), "SLVUBO4B has 1 ohm; AON7544; sim/spice/ring.py")
csn = put(G, "C_SNUB", 1e-9, "snubber at the output's switching node, 2.2 ohm and 1 nF: %.2f W at 20 V; without it the node reaches 24.0 to 28.4 V of the 25 the chip bears, by the transistor's guessed speed" % (1e-9 * 20.4 ** 2 * 400e3), "SLVUBO4B has the places; sim/spice/ring.py")
need("the snubber's resistor bears it", csn * 20.4 ** 2 * 400e3 < .25 * .8, "%.2f W of 0.25 in a 1206" % (csn * 20.4 ** 2 * 400e3))
i5 = SUP_A + 5 * (12.6 - 5) / (12.6 * 4.7e-6 * 400e3) / 2
need("5 A at low voltage", i5 < 10.4, "%.1f A peak in buck" % i5)
sup_most = put(G, "V_SUP_MOST", 20.3, "a supply that is told 20 V gives 19.7 to 20.3 V", "SLVSF01B 6.5, VOUT_FULL")
put(G, "P_SUP", SUP_W * (1 / eff - 1), "loss %.1f W a channel at 60 W, spread over the chip, two FETs and the inductor" % (SUP_W * (1 / eff - 1)), "est")

# ---- 12 V input, LM74800-Q1 (SNOSD95C) --------------------------------------------------------------------------------
G = "12 V input"
rov = near((15.5 / 1.231 - 1) * 10e3)
put(G, "R_OVIN_TOP", rov, "cut-off divider %s over 10k: %.1f V" % (fmt_r(rov), 1.231 * (1 + rov / 10e3)), "V(OVR) 1.195, 1.231, 1.267 V")
need("a 12 V supply 10 % high is not cut off", 1.195 * (1 + rov * .98 / 10e3) > 13.2, "lowest cut-off %.1f V" % (1.195 * (1 + rov * .98 / 10e3)))
out12_most = 1.267 * (1 + rov * 1.02 / 10e3)            # gen/build_model.py checks the circuit at it, gen/jacks.py tells the bench
need("the 12 V outputs never pass 16.5 V", out12_most < 16.5, "highest cut-off %.1f V" % out12_most)
ruv = near((9.8 / 1.23 - 1) * 10e3)
put(G, "R_UVIN_TOP", ruv, "turn-on divider %s over 10k: %.1f V" % (fmt_r(ruv), 1.231 * (1 + ruv / 10e3)), "V(UVLOR) 1.231 V, falling 1.132 V")
put(G, "P_INFET", IN_A ** 2 * 1.4e-3 * 1.4, "%.2f W in each input FET at 20 A, hot" % (IN_A ** 2 * 1.4e-3 * 1.4), "BSC014N04LS 1.4 mohm, x1.4 hot, est")
put(G, "P_INSH", IN_A ** 2 * 1e-3, "%.2f W in the 1 mohm input shunt; 20 mV of 81.92" % (IN_A ** 2 * 1e-3))

# Switching on: the gate's 39 to 75 uA into 1 uF ramp the whole 12 V plane. Behind the cut-off stand 8 x 220 uF (20 % high) and 24 x 22 uF (half of it
# left at 12 V, an estimate). The MOSFET carries that current with the whole input across it, where its operating area is small: diagram 3 of its sheet
# (rev. 2.7) reads 4.6 A at 4 V, 0.51 A at 12 V and 0.42 A at 13.2 V for ever, 1.1 A at 12 V for 10 ms. 22 nF, as first drawn, gave 5.9 A for 5 ms.
# The second review (2026-12-24): where the MOSFET is stressed, at the start of the ramp, the ceramics have no bias yet and are whole; half of them was the end of the ramp.
# C203 itself (50 V, 0603) loses value as the gate rises, which makes the current larger late, where little voltage is left across the MOSFET.
c_bus, c_gate = 8 * 220e-6 * 1.2 + 24 * 22e-6, 1e-6
i_most = 75e-6 / (.9 * c_gate) * c_bus
put(G, "I_INRUSH", 55e-6 / c_gate * c_bus, "inrush %.2f A (%.2f A at the most) for %.0f ms into %.1f mF; %.1f W in the cut-off MOSFET at the start, %.2f J in all" % (
    55e-6 / c_gate * c_bus, i_most, 12e3 * c_gate / 55e-6, c_bus * 1e3, 12 * 55e-6 / c_gate * c_bus, .5 * c_bus * 144),
    "I(HGATE) 39, 55, 75 uA, SNOSD95C 6.5; its equation 2")
need("switch-on stays inside 0.6 of the MOSFET's continuous operating area at 13.2 V", i_most < .6 * .42, "%.2f A of 0.42 A, for a quarter of a second" % i_most)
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
RDN = 100e3
put(G, "R_CC_DOWN", RDN, "100k to ground behind the 2.2 k: a line with nothing on it is at 0 V when the port offers nothing")
for k, (nm, least, attached) in enumerate((("0.5 A", 1.6, (0.25, 1.5)), ("1.5 A", 1.6, (0.45, 1.5)), ("3 A", 2.6, (0.85, 2.45)))):      # table 4-36: what a source calls open; vRd that a sink must see, and less than open by 0.1 V
    rp = par(*have[:k + 1])
    opened = 3.3 * .97 * RDN / (RDN + rp)
    rd = [par(RDN, RS + r) for r in (5.1e3 * .9, 5.1e3 * 1.1)]
    on = [3.3 * f * d / (d + rp) * r / (r + RS) for f, d, r in ((.97, rd[0], 5.1e3 * .9), (1.03, rd[1], 5.1e3 * 1.1))]
    need("CC with 100k to ground, " + nm, opened > least + .1 and on[0] > attached[0] and on[1] < attached[1], "open %.2f V (over %.1f), with 5.1 k %.2f to %.2f V (%.2f to %.2f)" % (opened, least, *on, *attached))
i20 = (20 - 4.0) / RS
put(G, "R_CC_SER", RS, "20 V on a CC wire: %.1f mA into the clamp, %.0f mW in the 2.2 k (0805, a 250 mW part)" % (i20 * 1e3, i20 ** 2 * RS * 1e3))
off20 = (20 - 0.7) ** 2 / RS                       # the unit off: the clamp's diode into a rail at 0 V
need("2.2 k with 20 V on CC", off20 < .7 * .25, "%.0f mW, %.0f with the unit off, of 250 (C317266, by JLCPCB's description)" % (i20 ** 2 * RS * 1e3, off20 * 1e3))

# ---- the two I2C buses ------------------------------------------------------------------------------------------------
G = "I2C buses"
rb2 = put(G, "R_I2C", 1e3, "1k: %.2f mA for chips that are specified to 3 mA at 0.4 V; with 200 pF (est) edges of %.0f ns" % ((v33 - .4), .8473 * 1e3 * 200e-12 * 1e9), "30 to 70 %: 0.847 RC")
need("I2C edges", .8473 * rb2 * 200e-12 < 300e-9 and (v33 - .4) / rb2 <= 3e-3, "%.0f ns of the 300 that 400 kHz allows. The TPS55288's table wants 120 at up to 1 MHz, and its text says that it speaks standard mode, 1000 ns: the bench looks at the edges" % (.8473 * rb2 * 200e-12 * 1e9))

# ---- voltage inputs, ADS131M08 (SBAS950B) -----------------------------------------------------------------------------
G = "voltage inputs"
rb = 37.4e3
MCLK = put(G, "MCLK_HZ", 8.0e6, "the ADCs' clock: the controller's 48 MHz over 6")
Z_IN = put(G, "Z_ADC", 330e3 * 4.096e6 / (MCLK / 2), "the ADC's own input resistance at that clock: %.1f k" % (330 * 4.096e6 / (MCLK / 2)), "equation 4: 330 k x 4.096 MHz / f(MOD)")
eff_b = par(rb, Z_IN)
fs = 1.2 * (1e6 + eff_b) / eff_b
put(G, "R_VIN_BOT", rb, "1M over 37k4 (and the ADC's own %.0f k): full scale +-%.1f V; that is part of the divider, so each channel is calibrated" % (Z_IN / 1e3, fs), "+-1.2 V at gain 1")
z_hi = par(rb * 1.01, Z_IN * 1.3)
fs_lo = 1.2 * (.99e6 + z_hi) / z_hi
need("voltage input range", fs_lo > 35, "+-%.1f V at the least, the ADC's own resistance (330 k typical, no worst given) taken 30 %% high (est) and the resistors 1 %% off" % fs_lo)
neg = 1.6 * (1e6 + rb) / rb
put(G, "V_IN_NEG", neg, "down to -%.0f V: there its pin is 1.6 V under ground, the ADC's absolute maximum, were its own resistance not there" % neg, "SBAS950B 6.1: AGND - 1.6 V to AVDD + 0.3")
need("what an input survives", neg > 42 and 60 * rb / (1e6 + rb) < 3.2 * .97 + .3, "-%.0f V and +60 V (%.2f V at the pin). Beyond -%.0f V no more than 0.06 mA flows into the pin, of the 10 it may; but its voltage is then outside the table" % (
    neg, 60 * rb / (1e6 + rb), neg))
put(G, "C_VIN", 1e-9, "1 nF: %.1f kHz" % (1 / (2 * math.pi * par(1e6, eff_b) * 1e-9) / 1e3))
need("60 V on an input", 60 * 1e6 / (1e6 + eff_b) < 75 * .8 and 60 / 1e6 < 10e-3, "%.0f V across an 0603 resistor made for 75 (it is the limit, not the 0.06 mA into a pin good for 10)" % (60 * 1e6 / (1e6 + eff_b)))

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
