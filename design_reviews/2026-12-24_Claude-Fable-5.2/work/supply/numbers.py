#!/usr/bin/env python3
"""numbers.py - the supplies' arithmetic done again, from the data sheets' equations only (no project code).
TPS55288 SLVSF01B, TPS25947 SLVSFC9C, FXL1040-4R7-M, AON7544 rev 0, RVE 100 uF 35 V."""
import math
P = lambda *a: print(*a)
# ---- straps -----------------------------------------------------------------------------------------------------------
RFSW, RILIM, RSNS = 49.9e3, 31.6e3, 10e-3
fsw = 1000 / (0.05 * RFSW + 20) * 1e6                    # equation 3, R in ohm, MHz
P("FSW 49k9: %.0f kHz (eq. 3; table: 200 kHz +-10 %% at 100 k)" % (fsw / 1e3))
ilim = 330000 / RILIM
P("ILIM 31k6: %.2f A average inductor limit above 1.67 V out (eq. 5); table spread -15 %% at 20 k, -27 %% at 60 k -> about -19 %% here: %.1f A at least (est), +15 %%: %.1f A" % (ilim, ilim * .81, ilim * 1.15))
for v in (0.8, 1.0, 1.1, 1.67):
    P("   at %.2f V out: %.2f A typical, %.2f A at least (est)" % (v, min(1, .6 * v) * ilim, min(1, .6 * v) * ilim * .80))
for r, name in ((6.19e3, "0x74 PFM internal VCC"), (24.9e3, "0x75 PFM internal VCC")):
    lo, hi = 9e-6 * r * .99, 11e-6 * r * 1.01
    P("MODE %s: %.1f to %.1f mV (9 to 11 uA, 1 %%) -> %s" % ("%.2fk" % (r / 1e3), lo * 1e3, hi * 1e3, name))
P("   windows: 40 to 80 mV between DT7 (max 0.040) and DT6 (min 0.080); 210 to 321 mV between DT5 (max 0.210) and DT4 (min 0.321)")
P("EN: 3.3 V x 100k / 110k = %.2f V, + 5 uA x 9.09k = %.0f mV; needs 1.26 V; low: the monitor's open drain, under 0.4 V" % (3.3 * 100 / 110, 5e-6 * 9090.9 * 1e3))
P("default after EN, no write: REF 0x00D2 = 282 mV, INTFB 11 = 0.0564 -> %.2f V; limit 50 mV / 10 mohm = %.1f A; OE = 0: off" % (.282 / .0564, .05 / RSNS))
# ---- inductor ---------------------------------------------------------------------------------------------------------
L = 4.7e-6
P("\ninductor FXL1040-4R7-M: 10.4 A saturation and 7.5 A heating in the column every piece holds, 20 mohm, 30 V")
for vin in (12.0,):
    for vo, io in ((0.8, 5), (5, 5), (9, 5), (11, 5), (20, 3)):
        for l, f, tag in ((L, fsw, "nominal"), (L * .8, fsw * .9, "L -20 %, f -10 %")):
            if vo < vin:
                rip = vo * (vin - vo) / (vin * l * f); idc = io
            else:
                idc = vo * io / (.93 * vin); rip = vin * (vo - vin) / (l * f * vo)
            P("   %4.1f V %d A from %.1f V, %-17s: average %.2f A, ripple %.2f A, peak %.2f A, rms %.2f A" % (vo, io, vin, tag, idc, rip, idc + rip / 2, math.hypot(idc, rip / 12 ** .5)))
vin = 11.4
idc = 60 / (.93 * vin); rip = vin * (20 - vin) / (L * .8 * fsw * .9 * 20)
P("   20 V 3 A from 11.4 V, L -20 %%, f -10 %%: average %.2f, ripple %.2f, peak %.2f A (of 10.4)" % (idc, rip, idc + rip / 2))
P("   12 V out from 12 V in is the buck-boost region: average 5 / 0.93 = %.1f A; the ripple of one buck and one boost cycle is below the 2.6 A of 20 V" % (5 / .93))
P("   in an overload: limit %.1f A average (to %.1f) + ripple/2: %.1f to %.1f A peak: OVER 10.4 A, under the typical 15" % (ilim, ilim * 1.15, ilim + 1.3, ilim * 1.15 + 1.6))
P("   minimum on-time at 0.8 V from 12.6 V: %.0f ns (130 ns at most)" % (.8 / 12.6 / fsw * 1e9))
P("   'L > 1.2 / f(MHz)' for the inner loop: %.1f uH; 4.7 uH -20 %% = %.2f uH" % (1.2 / (fsw / 1e6), 4.7 * .8))
# ---- transistors ------------------------------------------------------------------------------------------------------
qg = 10.5e-9 * 5.2 / 4.5
P("\nAON7544: Qg 7.5 (10.5) nC at 4.5 V -> %.0f nC at 5.2 V at most: 2 x %.0f nC x %.0f kHz = %.1f mA from VCC's 60 mA; boot droop %.0f mV in 100 nF" % (qg * 1e9, qg * 1e9, fsw / 1e3, 2 * qg * fsw * 1e3, qg / 100e-9 * 1e3))
P("   on all the time above 12 V out: 5.66^2 x 8.5 mohm x 1.4 = %.2f W in the upper one" % (5.66 ** 2 * 8.5e-3 * 1.4))
P("   30 V (36 V for 100 ns) against 12.6 V + ringing; the input cut-off (LM74800) is another helper's")
# ---- capacitors -------------------------------------------------------------------------------------------------------
P("\noutput: 6 x 22 uF 25 V before the shunt, 22 uF + 100 uF/35 V (0.6 ohm, 230 mA) + 22 uF after it")
irms = 3 * math.sqrt(20 / 11.4 - 1)
P("   eq. 15, 20 V 3 A from 11.4 V: %.2f A rms into the output capacitors; ceramics at 20 V about 6 x 5 uF: %.0f mohm at 400 kHz; the can behind 10 mohm + 0.6 ohm takes about %.0f mA" % (irms, 1e3 / (2 * math.pi * fsw * 30e-6), irms * (1 / (2 * math.pi * fsw * 30e-6)) / .61 * 1e3))
P("   20.3 V on 25 V ceramics (81 %%), on a 35 V can (58 %%); the chip's over-voltage threshold 22.5 to 24.5 V is under 25 V")
P("snubber 2.2 ohm + 1 nF at SW2: %.3f W at 20.3 V of 0.25 W (1206)" % (1e-9 * 20.3 ** 2 * fsw))
P("shunt 10 mohm: %.2f W at 5 A, %.2f W at the register's 6.35 A (RLM12: A 1/4 W, S 1/2 W, C 1 W: which one C188070 is, is not in the repository)" % (25 * .01, 6.35 ** 2 * .01))
P("bleeder 4k7 0805: %.0f mW at 20.3 V of 125; discharge sink 40..170 mA x 20 V = %.1f W at most, for %.0f ms at most (276 uF)" % (20.3 ** 2 / 4700 * 1e3, .17 * 20, 276e-6 * 19.2 / .04 * 1e3))
P("   bleeder alone: %.1f s from 20 to 0.8 V (4k7 || 47k4, 276 uF)" % (1 / (1 / 4700 + 1 / 47400) * 276e-6 * math.log(25)))
# ---- compensation -----------------------------------------------------------------------------------------------------
RC, CC, CP, GEA, RS = 20e3, 47e-9, 100e-12, 190e-6, .055
P("\ncompensation 20k + 47 nF, 100 pF: zero %.0f Hz, pole %.1f kHz" % (1 / (2 * math.pi * RC * CC), 1 / (2 * math.pi * RC * CP) / 1e3))
for name, ratio, vo, io, cout in (("5.3 V range, 5 V 5 A, ceramics 7 x 16 uF", .2256, 5, 5, 112e-6), ("5.3 V range, 0.8 V, 7 x 22 uF", .2256, .8, 5, 154e-6),
                                  ("10.6 V range, 9 V, 7 x 11 uF", .1128, 9, 5, 77e-6), ("15.9 V range, 15.9 V 3.77 A, 7 x 7 uF", .0752, 15.9, 3.77, 49e-6),
                                  ("20 V range, 20 V 3 A, 7 x 5.5 uF", .0564, 20, 3, 38e-6), ("20 V range, 20 V 3 A, + 2200 uF outside", .0564, 20, 3, 2350e-6)):
    d = max(0, 1 - 11.4 / vo)
    fc = RC * (1 - d) * ratio * GEA / (2 * math.pi * RS * cout)                       # equation 24 solved for fC
    s = "%-42s crossover %5.1f kHz" % (name, fc / 1e3)
    if d:
        rhpz = vo / io * (1 - d) ** 2 / (2 * math.pi * L)
        s += "; RHP zero %.0f kHz, a fifth of it %.1f kHz" % (rhpz / 1e3, rhpz / 5e3)
    else:
        s += "; buck: a tenth of the switching frequency is %.0f kHz" % (fsw / 1e4)
    P("  ", s)
# ---- the lock ---------------------------------------------------------------------------------------------------------
P("\nthe lock: R(top) 37k4, R(bottom) 10k, 1 %; OVLO rising 1.183 / 1.20 / 1.223 V, falling 1.076 / 1.09 / 1.116 V; pin +-0.1 uA; the 2N7002 off: 80 nA at 60 V")
def trip(vt, k):                                                                     # k = +1: the highest
    r1, r2 = 37.4e3 * (1 + .01 * k), 10e3 * (1 - .01 * k)
    return vt * (1 + r1 / r2) + k * .1e-6 * r1 + (80e-9 * r1 if k > 0 else 0)
P("   locked, rising: %.3f / %.3f / %.3f V; falling (on again below): %.3f / %.3f / %.3f V" % (trip(1.183, -1), 1.2 * 4.74, trip(1.223, 1), trip(1.076, -1), 1.09 * 4.74, trip(1.116, 1)))
P("   the firmware's 5.4 V + the converter's 1.5 %% = %.3f V, under the lowest rising %.3f V by %.0f mV" % (5.4 * 1.015, trip(1.183, -1), (trip(1.183, -1) - 5.4 * 1.015) * 1e3))
for v in (5.9, 20.3, 22.2, 24.5):
    P("   %.1f V on the supply, locked: %.2f V at the OVLO pin (absolute maximum 6.5 V, recommended 0.5 to 1.5 V), %.2f mA, %.1f mW in the 37k4" % (v, v / 4.74, v / 47.4, (v * 37.4 / 47.4) ** 2 / 37.4e3 * 1e3))
P("   unlocked: the 2N7002 with 3.3 V at its gate (threshold 1 to 2.5 V) carries 20.3 V / 37k4 = %.2f mA; with gfs 80 mS at 200 mA (K = 8 mA/V^2 at the least) and 0.8 V over its threshold: %.0f ohm, %.0f mV at the pin" % (
    20.3 / 37.4, 1 / (2 * .008 * .8), 20.3 / 37.4e3 / (2 * .008 * .8) * 1e3))
P("   response: 1.2 us (t OVLO) + 7.9 k x 50 pF = 0.4 us; the converter slews 10 mV/us at the most: %.0f mV more" % (10 * 1.6))
P("   fuse limit 604 ohm: %.2f A (3334 / R); table at 549 ohm 5.4 / 6.07 / 6.6 A" % (3334 / 604.))
# ---- I2C --------------------------------------------------------------------------------------------------------------
P("\nI2C: 1k to 3.3 V: %.2f mA at 0.4 V; the converter's thresholds 0.4 / 1.2 V; behind the pass transistor the pin reaches min(3.3, VCC 5.0 - Vth 2.5) = 2.5 V at the least" % ((3.3 - .4)))
# ---- the converter's own limit, at small settings ------------------------------------------------------------------------
P("\ncurrent limit: V(SNS) 48/50/52 mV and 28/30/32 mV (VISN 2 to 21 V): +-2 mV at both, so an offset: +-0.2 A at any setting (est below 30 mV)")
for a in (0.05, 0.25, 0.5, 1, 3, 5):
    P("   set %.2f A (%.1f mV): %.2f to %.2f A (est); the monitor switches off at %.2f A" % (a, a * 10, max(0, a - .2), a + .2, a * 1.2 + .05))
