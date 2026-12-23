"""Every supply pin of every IC against its data sheet's range:  python3 power.py NETLIST > power_table.md
The ranges and pages were read from the data sheets for this review; nothing here comes from gen/. A rail's own range is worked out from the parts in the netlist."""
import re, sys
from net import load, key
P, N = load(sys.argv[1])
def ohm(r):
    v = P[r]["value"]; m = re.match(r"^(\d*)([RkM]?)(\d*)(m?)$", v)
    return float((m.group(1) or "0") + "." + (m.group(3) or "0")) * {"R": 1, "k": 1e3, "M": 1e6, "": 1}[m.group(2)] * (1e-3 if m.group(4) else 1)
def fb(top, bot, lo, hi, tol=0.01):
    a, b = ohm(top), ohm(bot)
    return lo * (1 + a * (1 - tol) / (b * (1 + tol))), hi * (1 + a * (1 + tol) / (b * (1 - tol)))
RAIL = {"3V3": fb("R262", "R263", 0.784, 0.816), "5V": fb("R233", "R234", 0.591, 0.609), "12V": (11.4, 15.9), "PC_5V": (4.4, 5.5), "GND": (0, 0), "PC_GND": (0, 0)}
RAIL["12V_IN"] = RAIL["12V_MID"] = RAIL["12V_SW"] = (0, 24.0)
RAIL["3V3_ADC"] = (RAIL["3V3"][0] - 0.02, RAIL["3V3"][1])
for t in ("M", "P1", "P2"):
    RAIL["AV_" + t] = (RAIL["3V3"][0] - 0.01, RAIL["3V3"][1]); RAIL["1V1_" + t] = (1.05, 1.16)          # the chip's own regulator, 1.10 V by default
for n in range(1, 5):
    RAIL["SUP%d" % n] = (0.0, 20.0)
# part: pin -> (the data sheet's name, least, most, page of the PDF)
OWN = "made by the chip"
S = {
 "ADuM3165": {"1": ("VBUS1", 3.0, 5.5, "adum3165 p9 T7, p12 T12"), "3": ("VDD1", OWN, 0, "p12: LDO output, 0.1 uF"), "18": ("VDD2", 3.0, 3.6, "p9 T7"), "20": ("VBUS2", 3.0, 5.5, "p9 T7; tied to VDD2, p12")},
 "USB2514B": {**{k: ("VDD33", 3.0, 3.6, "usb2514b p39 6.2, p11") for k in ("15", "23")}, **{k: ("VDDA33", 3.0, 3.6, "p39 6.2, p11") for k in ("5", "10", "29", "36")}, "14": ("CRFILT", OWN, 0, "p14"), "34": ("PLLFILT", OWN, 0, "p14")},
 "LM74800": {"2": ("A", -60, 65, "lm7480-q1 p4 7.3"), "10": ("VS", 0, 65, "p4 7.3"), "12": ("C", 0, 65, "p4"), "9": ("OUT", 0, 65, "p4"), "11": ("CAP", OWN, 0, "p3")},
 "INA226": {"6": ("VS", 2.7, 5.5, "ina226 p3 T4-1")},
 "TPS56A37": {"8": ("VIN", 4.5, 28, "tps56a37 p4 5.3")},
 "TPS62933P": {"3": ("VIN", 3.8, 30, "tps62933 p5 8.3")},
 "RP2354A": {**{k: ("IOVDD", 1.62, 3.63, "rp2350 p1341, pins p1331") for k in ("1", "11", "20", "30", "38", "45")}, **{k: ("DVDD", 1.05, 1.16, "p1342") for k in ("6", "23", "39")}, "44": ("ADC_AVDD", 1.62, 3.63, "p1342"),
             "46": ("VREG_AVDD", 2.97, 3.63, "p1331"), "49": ("VREG_VIN", 2.7, 5.5, "p18"), "53": ("USB_OTP_VDD", 3.135, 3.63, "p1342"), "54": ("QSPI_IOVDD, the flash", 2.97, 3.6, "p1341, p1329")},
 "SN74AHCT1G125": {"5": ("VCC", 4.5, 5.5, "sn74ahct1g125 p4 5.3")},
 "SN74LV1T34": {"5": ("VCC", 1.6, 5.5, "sn74lv1t34 p5 6.3")},
 "TCA6416A": {"21": ("VCCP", 1.65, 5.5, "tca6416a p6 6.3"), "23": ("VCCI", 1.65, 5.5, "p6 6.3")},
 "TCA9539": {"24": ("VCC", 1.65, 5.5, "tca9539 p5 6.3")},
 "74HC4067": {"24": ("VCC", 2.0, 10.0, "74hc4067 p7 T5")},
 "ADS131M08": {"15": ("AVDD", 2.7, 3.6, "ads131m08 p7 6.3"), "26": ("DVDD", 1.65, 3.6, "p7 6.3"), "24": ("CAP", OWN, 0, "p5")},
 "TPS2553": {"1": ("IN", 2.5, 6.5, "tps2553 p5 6.3")},
 "TPS259474L": {"5": ("IN", 2.7, 23, "tps25947 p8 6.3")},
 "TS5USBC402": {"B1": ("VCC", 2.3, 5.5, "ts5usbc402 p4 6.3")},
 "TPS55288": {"3": ("VIN", 2.7, 36, "tps55288 p5 6.3"), "19": ("VCC", OWN, 0, "p4: 4.7 uF")},
 "WS2812B-2020": {"4": ("VDD", 3.3, 5.3, "ws2812b-2020 p3")},
}
GROUND = {"ADuM3165": ["2", "4", "7", "10", "11", "15", "16", "17", "19"], "USB2514B": ["37"], "LM74800": ["7"], "INA226": ["7"], "TPS56A37": ["3", "9"], "TPS62933P": ["4"], "RP2354A": ["47", "61"], "SN74AHCT1G125": ["3"],
          "SN74LV1T34": ["3"], "TCA6416A": ["9", "25"], "TCA9539": ["12"], "74HC4067": ["12"], "ADS131M08": ["13", "25", "28"], "TPS2553": ["2"], "TPS259474L": ["8"], "TS5USBC402": ["B3"], "TPS55288": ["9", "10", "24"], "WS2812B-2020": ["2"]}
rows, bad, seen, grounds = {}, [], set(), 0
for r in sorted(P, key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r)))):
    t = P[r]["value"]
    if r[0] == "U" and t not in S:
        if t != "GAQY212GS": bad.append("%s %s has no row here" % (r, t))
        continue
    if t not in S: continue
    seen.add(t)
    for p, (name, lo, hi, page) in S[t].items():
        net = P[r]["pins"][p][0]
        if lo == OWN:
            alone = [q for q in N[net] if q[0] != r and q[0][0] in "UQ" and not P[q[0]]["value"].startswith("2N7002")]
            ok, a, b = not alone and any(q[0][0] == "C" for q in N[net]), None, None
        else:
            a, b = RAIL.get(net, (None, None)); ok = a is not None and a >= lo - 1e-9 and b <= hi + 1e-9
            if t == "LM74800": ok = a is not None and b <= hi
            if net.startswith("SUP"): ok = b <= hi; name = "IN (stays off under 2.35 to 2.64 V, p8; the firmware refuses under 2.8 V, outlet.c outlet_on)"
        if not ok: bad.append("%s.%s %s on %s %s, allowed %s to %s" % (r, p, name, net, RAIL.get(net), lo, hi))
        k = (t, p, name, re.sub(r"_(M|P1|P2|S\d|U\d|H.)$|\d+$", "*", net) if lo == OWN or net.startswith(("AV_", "1V1_", "SUP", "S")) else net, lo, hi, page)
        rows.setdefault(k, []).append((r, a, b, ok))
    for p in GROUND[t]:
        grounds += 1
        g = P[r]["pins"][p][0]
        want = "PC_GND" if t == "ADuM3165" and int(p) <= 10 else "GND"
        if g != want: bad.append("%s.%s is a ground pin and lies on %s" % (r, p, g))
print("| IC | how many | pin | the data sheet's name | it needs (V) | page | rail | the rail (V) | verdict |\n|---|---|---|---|---|---|---|---|---|")
for (t, p, name, net, lo, hi, page), v in sorted(rows.items(), key=lambda q: (q[0][0], key(q[0][1]))):
    a, b = v[0][1], v[0][2]
    print("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (t, len(v), p, name, "made inside; a capacitor" if lo == OWN else "%g to %g" % (lo, hi), page, net, "" if a is None else "%.2f to %.2f" % (a, b), "ok" if all(x[3] for x in v) else "**NO**"))
print("\n%d supply pins of %d types, and %d ground pins. %s" % (sum(map(len, rows.values())), len(seen), grounds, "None outside its range." if not bad else "Outside:\n* " + "\n* ".join(bad)))
