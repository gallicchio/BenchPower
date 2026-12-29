#!/usr/bin/env python3
"""Writes the firmware's pins and tables from gen/pins.py and gen/design.py:  python3 gen/firmware_tables.py

firmware/src/board_pins.h, board_tables.h and board_tables.c. No pin, address or expander line is written anywhere else in C.
And firmware/test/sim_wiring.h, the simulated board's wiring, from the schematic's netlist and not from gen/pins.py: a line, an
address or a shunt that differs between the two is a test that fails.
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "tools")]
import board_info as BI, design, pins                                                                                        # noqa: E402
OUT = os.path.join(os.path.dirname(HERE), "firmware", "src")
NOTE = "/* Written by gen/firmware_tables.py from gen/pins.py. Do not edit. */\n"
BUS = {"A": 0, "B": 1}


def write(name, text, folder=OUT):
    path = os.path.join(folder, name)
    old = open(path).read() if os.path.exists(path) else None
    if old != text:
        open(path, "w").write(text); print("wrote " + os.path.relpath(path, os.path.dirname(HERE)))


def wiring():
    """The chips on the two buses, found in the netlist by their parts' names and their address pins."""
    from sexp import parse, kids, kid, val
    doc = parse(open(BI.NETLIST, encoding="utf-8").read())[0]
    value = {val(kid(c, "ref")): val(kid(c, "value")) for c in kids(kid(doc, "components"), "comp")}
    pin = {}
    for n in kids(kid(doc, "nets"), "net"):
        for x in kids(n, "node"):
            f = val(kid(x, "pinfunction")) if kid(x, "pinfunction") else ""
            pin.setdefault(val(kid(x, "ref")), {})[re.sub(r"_\d+$", "", f)] = val(kid(n, "name")).lstrip("/")
    ends = {}                                                                 # the two nets of every two-pin part
    for n in kids(kid(doc, "nets"), "net"):
        for x in kids(n, "node"):
            ends.setdefault(val(kid(x, "ref")), []).append(val(kid(n, "name")).lstrip("/"))
    # a supply's bus pins go through a transistor each: from its source to its drain is the same wire
    past = {p["S"]: p["D"] for r, p in pin.items() if value.get(r) == "2N7002" and p["D"].startswith("I2C")}

    def bus(p):
        scl, sda = [past.get(p[w], p[w]) for w in ("SCL", "SDA")]
        assert scl[:4] == sda[:4] and (scl[4:], sda[4:]) == ("_SCL", "_SDA"), (scl, sda)
        return "AB".index(scl[3])
    lines, exp, mon, sup = {}, [], {}, {}
    for ref in sorted(value, key=lambda r: (len(r), r)):
        v, p = value[ref], pin.get(ref, {})
        if v in ("TCA6416A", "TCA9539"):
            addr = 0x20 + (p["ADDR"] == "3V3") if v == "TCA6416A" else 0x74 + (p["A0"] == "3V3") + 2 * (p["A1"] == "3V3")
            for k in range(16):
                lines[p["P%d%d" % (k // 8, k % 8)]] = 16 * len(exp) + k
            exp.append((bus(p), addr))
        elif v == "INA226":
            code = [ "GND", "3V3", "SDA", "SCL"]
            a = [code.index(p[q][-3:]) for q in ("A0", "A1")]
            shunt = [r for r, e in ends.items() if r[0] == "R" and set(e) == {p["IN+"], p["IN-"]}]
            assert len(shunt) == 1, (ref, shunt)
            mon[p["VBUS"]] = (bus(p), 0x40 + a[0] + 4 * a[1], round(design_ohms(value[shunt[0]]) * 1e5))
        elif v == "TPS55288":
            mode = [value[r] for r, e in ends.items() if r[0] == "R" and p["MODE"] in e]
            sup[p["ISN"]] = (bus(p), {"6k19": 0x74, "24k9": 0x75}[mode[0]])
    nets = ["VBUS%d" % n for n in range(1, 9)] + ["OUT%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)] + ["5V", "12V"]
    en = ["EN_USB%d" % n for n in range(1, 9)] + ["EN_12V%d" % n for n in range(1, 9)] + ["EN_SUP%d" % n for n in range(1, 5)]
    h = "/* Written by gen/firmware_tables.py from the schematic's netlist, for test/board_model.c. Do not edit. */\n#pragma once\nenum {\n"
    h += "".join("    W_%s = %d,\n" % (n, k) for n, k in lines.items() if n and re.fullmatch(r"\w+", n)) + "};\n"
    h += "static const struct { unsigned char bus, addr; } w_expanders[] = {%s};\n" % ", ".join("{%d, 0x%02x}" % e for e in exp)
    h += "static const struct { unsigned char bus, addr; unsigned short shunt_10uohm; } w_monitors[] = {%s};\n" % ", ".join("{%d, 0x%02x, %d}" % mon[n] for n in nets)
    h += "static const struct { unsigned char bus, addr; } w_supplies[] = {%s};\n" % ", ".join("{%d, 0x%02x}" % sup["SUP%d" % n] for n in range(1, 5))
    h += "static const unsigned char w_enable[] = {%s};\n" % ", ".join("W_" + e for e in en)
    for name, net, ns in (("data", "DATA_OFF", range(1, 9)), ("swap", "SWAP", range(1, 9)), ("psv", "EN_PSV", range(5, 9)), ("unlock", "UNLOCK", range(5, 9)), ("contact", "CONT", range(1, 9)), ("qwiic", "EN_QW", (1, 2))):
        h += "static const unsigned char w_%s[] = {%s};\n" % (name, ", ".join("W_%s%d" % (net, n) for n in ns))
    up = {k for n, k in lines.items() if any(r[0] == "R" and n in e and set(e) & {"3V3", "PG_3V3"} for r, e in ends.items())}
    h += "/* the lines that a resistor pulls up; every other one rests low */\nstatic const unsigned char w_pulled_up[%d] = {%s};\n" % (16 * len(exp), ", ".join(str(int(k in up)) for k in range(16 * len(exp))))
    h += "static const unsigned char w_cc[4][2][3] = {%s};\n" % ", ".join("{%s}" % ", ".join("{%s}" % ", ".join("W_CC%d%s_%d" % (n, w, k) for k in (1, 2, 3)) for w in "AB") for n in range(5, 9))
    # what each jack keeps when its fuse opens: the capacitors and the resistors from its net to ground, on both sides of its shunt
    farads = lambda t: float(re.match(r"([\d.]+)\s*([pnu])", t)[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6}[re.match(r"([\d.]+)\s*([pnu])", t)[2]]
    jack = lambda n: {n} | {x for r, e in ends.items() if r[0] == "R" and n in e and value[r] in ("10m", "20m") for x in e}
    to_ground = lambda n, kind: [value[r] for r, e in ends.items() if r[0] == kind and "GND" in e and set(e) & jack(n)]
    outs = nets[:20]
    h += "/* uF and ohms from each outlet's jack to ground */\nstatic const double w_farad[] = {%s};\n" % ", ".join("%.4ge-6" % (1e6 * sum(map(farads, to_ground(n, "C")))) for n in outs)
    h += "static const double w_bleed[] = {%s};\n" % ", ".join("%.0f" % (1 / sum(1 / design_ohms(r.split()[0]) for r in to_ground(n, "R"))) for n in outs)
    rc = {r[0]: value[r] for r, e in ends.items() if r[0] in "RC" and "ALLOFF_N" in e and len(e) == 2}
    h += "/* s: the resistor and the capacitor at ALLOFF_N */\n#define ALLOFF_S %.3e\n" % (design_ohms(rc["R"]) * farads(rc["C"]))
    at = {}
    for z in (0, 1):
        r = next(r for r, p in pin.items() if value[r] == "74HC4067" and p["Z"] == "MUX%d_OUT" % (z + 1))
        at.update({pin[r]["Y%d" % k]: 16 * z + k for k in range(16) if pin[r]["Y%d" % k] != "GND"})
    h += "/* what each channel of the two multiplexers reads: port * 4 + (D+, D-, CC A, CC B), 32 + a temperature, 36 and 37 the rails, 99 ground */\n"
    what = {}
    for n in range(8):
        what.update({"DP%d_LVL" % (n + 1): 4 * n, "DM%d_LVL" % (n + 1): 4 * n + 1, "CC%dA_LVL" % (n + 1): 4 * n + 2, "CC%dB_LVL" % (n + 1): 4 * n + 3})
    what.update({"TEMP_5V": 32, "TEMP_SUP": 33, "TEMP_IN": 34, "TEMP_AIR": 35, "LVL_5V": 36, "LVL_3V3": 37})
    chan = {k: what[n] for n, k in at.items()}
    h += "static const unsigned char w_channel[32] = {%s};\n" % ", ".join(str(chan.get(k, 99)) for k in range(32))
    write("sim_wiring.h", h, os.path.join(os.path.dirname(OUT), "test"))


def design_ohms(text):
    m = re.fullmatch(r"(\d*)([mRk])(\d*)", text)
    return float("%s.%s" % (m[1] or 0, m[3] or 0)) * {"m": 1e-3, "R": 1, "k": 1e3}[m[2]]


def main():
    write("board_pins.h", NOTE + "#pragma once\n" + "".join("#define PIN_%s %d\n" % (n, g) for g, n in sorted(pins.GPIO.items())))
    lines = [(net, x, i) for x, (_, _, _, nets) in enumerate(pins.EXPANDER.values()) for i, net in enumerate(nets)]
    outlets = ["USB%d" % n for n in range(1, 9)] + ["12V%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)]
    mons = outlets + ["5V", "IN"]
    assert set(mons) == set(pins.MONITOR)
    mux = pins.MUX1 + pins.MUX2
    rb = design.V["R_VIN_BOT"]; rb = rb * design.V["Z_ADC"] / (rb + design.V["Z_ADC"])
    h = NOTE + "#pragma once\n#include <stdint.h>\n\n/* the expanders' lines: chip * 16 + line */\nenum {\n"
    h += "".join("    L_%s = %d,\n" % (net, 16 * x + i) for net, x, i in lines) + "};\n"
    rests = [sum(1 << i for net, c, i in lines if c == x and re.match(r"EN_|UNLOCK|CONT", net)) for x in range(len(pins.EXPANDER))]
    h += "/* the lines that switch something on, a bit each: a resistor holds them low, so letting go of one is its off */\n#define RESTS_LOW {%s}\n" % ", ".join("0x%04x" % m for m in rests)
    h += "#define N_EXPANDER %d\ntypedef struct { uint8_t bus, addr; } i2c_at;\nextern const i2c_at expanders[N_EXPANDER];\n\n" % len(pins.EXPANDER)
    h += "/* the outlets, and after them the two monitors that watch the whole unit */\nenum { USB1 = 0, OUT1 = 8, SUP1 = 16, N_OUTLET = 20, MON_5V = 20, MON_IN = 21, N_MONITOR = 22 };\n"
    h += "typedef struct { uint8_t bus, addr; uint16_t shunt_10uohm; } monitor_at;\nextern const monitor_at monitors[N_MONITOR];\nextern const uint8_t enable_line[N_OUTLET];\nextern const i2c_at supplies[4];\n\n"
    h += "/* the lines of each port, from USB1 (data, swap) or USB5; of each contact and Qwiic socket */\nextern const uint8_t data_line[8], swap_line[8], psv_line[4], unlock_line[4], cc_line[4][2][3], contact_line[8], qwiic_line[2];\n"
    h += "/* D+, D-, CC A and CC B of each port, and the four temperatures, as the enum below counts */\nextern const uint8_t level_at[8][4], temp_at[4];\n\n"
    h += "/* what the two multiplexers bring to the controller's ADC: mux * 16 + channel */\nenum {\n" + "".join("    A_%s = %d,\n" % (n, i) for i, n in enumerate(mux) if n) + "};\n\n"
    h += "/* the LED chain: where each outlet's light is */\nextern const uint8_t led_of[N_OUTLET];\n#define LED_STATUS %d\n#define N_LED %d\n\n" % (pins.LEDS.index("STATUS"), len(pins.LEDS))
    h += "/* the ADCs' clock, and a voltage input: 1 M over %s and the ADC's own resistance at that clock */\n#define ADC_CLOCK_HZ %d\n#define INPUT_GAIN %.5f\n#define INPUT_FULL %.1f\n" % (design.fmt_r(design.V["R_VIN_BOT"]), design.V["MCLK_HZ"], (1e6 + rb) / rb, 1.2 * (1e6 + rb) / rb)
    h += "/* the electronic fuses' own limits, A: 3334 / R(ILM) */\n#define FUSE_USBA %.2ff\n#define FUSE_USBC %.2ff\n#define FUSE_12V %.2ff\n#define FUSE_SUP %.2ff\n" % tuple(3334 / design.V[k] for k in ("R_ILM_USBA", "R_ILM_USBC", "R_ILM_12V", "R_ILM_SUP"))
    h += "/* the highest limits that a command may set, A (gen/design.py holds the fuses to them) */\n" + "".join("#define MOST_%s %.2ff\n" % x for x in design.MOST.items())
    h += "/* the 5 V rail, V: the converter's 0.6 V and its feedback divider */\n#define RAIL_VOLTS %.2ff\n" % (0.6 * (1 + design.V["R_FB_5V"] / 10e3))
    write("board_tables.h", h)
    c = NOTE + '#include "board_tables.h"\n\n'
    c += "const i2c_at expanders[N_EXPANDER] = {%s};\n" % ", ".join("{%d, 0x%02x}" % (BUS[b], a) for b, a, _, _ in pins.EXPANDER.values())
    c += "const monitor_at monitors[N_MONITOR] = {\n" + "".join("    {%d, 0x%02x, %d},%s/* %s */\n" % (BUS[b], a, round(r * 1e5), " " * 4, m) for m in mons for b, a, r in [pins.MONITOR[m]]) + "};\n"
    en = ["EN_USB%d" % n for n in range(1, 9)] + ["EN_12V%d" % n for n in range(1, 9)] + ["EN_SUP%d" % n for n in range(1, 5)]
    c += "const uint8_t enable_line[N_OUTLET] = {%s};\n" % ", ".join("L_" + e for e in en)
    for name, net, ns in (("data_line", "DATA_OFF", range(1, 9)), ("swap_line", "SWAP", range(1, 9)), ("psv_line", "EN_PSV", pins.USBC), ("unlock_line", "UNLOCK", pins.USBC), ("contact_line", "CONT", range(1, 9)), ("qwiic_line", "EN_QW", (1, 2))):
        c += "const uint8_t %s[%d] = {%s};\n" % (name, len(ns), ", ".join("L_%s%d" % (net, n) for n in ns))
    c += "const uint8_t cc_line[4][2][3] = {%s};\n" % ", ".join("{%s}" % ", ".join("{%s}" % ", ".join("L_CC%d%s_%d" % (n, w, k) for k in (1, 2, 3)) for w in "AB") for n in pins.USBC)
    c += "const uint8_t level_at[8][4] = {%s};\n" % ", ".join("{A_DP%d_LVL, A_DM%d_LVL%s}" % (n, n, ", A_CC%dA_LVL, A_CC%dB_LVL" % (n, n) if n in pins.USBC else "") for n in range(1, 9))
    c += "const uint8_t temp_at[4] = {A_TEMP_5V, A_TEMP_SUP, A_TEMP_IN, A_TEMP_AIR};\n"
    c += "const i2c_at supplies[4] = {%s};\n" % ", ".join("{%d, 0x%02x}" % (BUS[pins.SUPPLY[n][0]], pins.SUPPLY[n][1]) for n in range(1, 5))
    c += "const uint8_t led_of[N_OUTLET] = {%s};\n" % ", ".join(str(pins.LEDS.index(o)) for o in outlets)
    write("board_tables.c", c)
    wiring()


if __name__ == "__main__":
    main()
