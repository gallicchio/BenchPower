"""netlist.py (BenchRF's, with this board's parts): KiCad's netlist as the emulator wants it, and faults planted in it.

The parts are known by their value, and by the pin numbers of their data sheets (parts.c). What a part is called in our own library, its
pins' names and gen/ are not looked at: those are among the things under test."""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sexp import kid, kids, parse, val                                  # noqa: E402

CHIP, PROBE, EXP, EXP9539, MON, FUSE, CONV, DATA, ADC, MUX, BUFFER, LED, BUCK5, BUCK3, HOTSWAP, LIMIT, ISO, HUB, CONTACT, NTC, BUTTON, USBC, USBA, INPUTS, QWIIC, XTAL, SOCKET3, LVBUF, BLANK = range(1, 30)
USB_PINS = ["", "A4", "A9", "B4", "B9", "A5", "B5", "A6", "B6", "A7", "B7"]
BALLS = ["", "A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4", "C1", "C2", "C3", "C4"]
KIND = [(r"RP2354A", CHIP, 61), (r"TCA6416A", EXP, 25), (r"TCA9539", EXP9539, 24), (r"INA226", MON, 10), (r"TPS259474L", FUSE, 10), (r"TPS55288", CONV, 26), (r"TS5USBC402", DATA, BALLS),
        (r"ADS131M08", ADC, 32), (r"74HC4067", MUX, 24), (r"SN74AHCT1G125", BUFFER, 5), (r"WS2812B-2020", LED, 4), (r"TPS56A37", BUCK5, 10), (r"TPS62933P", BUCK3, 8), (r"LM74800", HOTSWAP, 13),
        (r"TPS2553", LIMIT, 6), (r"ADuM3165", ISO, 20), (r"USB2514B", HUB, 37), (r"GAQY212GS", CONTACT, 4), (r"10k NTC", NTC, 2), (r"button", BUTTON, 2), (r"USB-C", USBC, USB_PINS), (r"USB-A", USBA, 5),
        (r"2x8", INPUTS, 16), (r"Qwiic", QWIIC, 4), (r"\d+MHz", XTAL, 4), (r"SH 1x3", SOCKET3, ["", "1", "2", "3", "MP"]), (r"SN74LV1T34", LVBUF, 5)]
# known, and nothing that a level at a pin depends on: clamps, the power stages' transistors, plain sockets
PLAIN = r"PESD24VF1BL|SMBJ15A|SMBJ24CA|SMF20A|SRV05-4|SS34|USBLC6-2SC6|BZT52C12|AON7544|BSC014N04LS|5\.08 2P|5\.5x2\.1|XT60"
SUPPLY_OUT = {HOTSWAP: (2, 9, 10), BUCK5: (6,), BUCK3: (5,), LIMIT: (6,), ISO: (3,), CONV: (13, 19), FUSE: (6,), CHIP: (48,)}      # the pins that make a supply


def field(node, name):
    k = kid(node, name)
    return val(k) if k else ""


def number(text):
    """'4k7', '49R9 0.1%', '100n', '10n 50V', '0R47', '4u7', '3u3', '1M1' in ohms, farads, henries."""
    m = re.match(r"(\d+)([RkMpnumK]?)(\d*)", text)
    return float("%s.%s" % (m[1], m[3] or 0)) * {"": 1, "R": 1, "k": 1e3, "K": 1e3, "M": 1e6, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3}[m[2]]


class Netlist:
    def __init__(self, path=os.path.join(ROOT, "hardware", "checks", "netlist.net")):
        tree = parse(open(path).read())[0]
        self.value = {field(c, "ref"): field(c, "value") for c in kids(kid(tree, "components"), "comp") if not re.match(r"(TP|H|FID|MK)\d", field(c, "ref"))}
        self.pins = {r: {} for r in self.value}
        for n in kids(kid(tree, "nets"), "net"):
            for d in kids(n, "node"):
                if field(d, "ref") in self.pins:
                    self.pins[field(d, "ref")][field(d, "pin")] = field(n, "name").lstrip("/")
        self.extra = []                                                 # planted: (net, net, ohms)
        self.planted = []

    # ---- faults
    def swap(self, a, b):
        """Two pins, 'U71.11' and 'U71.12', change places."""
        (r, p), (s, q) = a.split("."), b.split(".")
        self.pins[r][p], self.pins[s][q] = self.pins[s][q], self.pins[r][p]
        self.planted.append("swap %s %s" % (a, b))
        return self

    def open(self, a):
        r, p = a.split(".")
        self.pins[r][p] = "open at %s" % a
        self.planted.append("open " + a)
        return self

    def short(self, a, b, ohms=0.1):
        self.extra.append((a, b, ohms))
        self.planted.append("short %s %s" % (a, b))
        return self

    def change(self, ref, value):
        self.planted.append("%s: %s in place of %s" % (ref, value, self.value[ref]))
        self.value[ref] = value
        return self

    def move(self, a, net):
        r, p = a.split(".")
        self.pins[r][p] = net
        self.planted.append("%s on %s" % (a, net))
        return self

    def remove(self, ref):
        self.planted.append("no " + ref)
        del self.value[ref], self.pins[ref]
        return self

    # ---- what is where
    def kind(self, ref):
        for pat, k, n in KIND:
            if re.fullmatch(pat, self.value[ref]):
                return k, n
        return None, 0

    def of(self, kind):
        return sorted((r for r in self.value if self.kind(r)[0] == kind), key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0)))

    def passive(self):
        """Every resistor and coil as (net, net, ohms), every capacitor as (net, net, farads), and what is neither these nor in KIND."""
        res, cap, unknown = [], [], []
        for r, v in self.value.items():
            p = self.pins[r]
            if re.match(r"RN\d", r):
                n, each = v.split("x")
                res += [(p[str(i)], p[str(9 - i)], number(each)) for i in range(1, int(n) + 1)]
            elif re.match(r"R\d", r):
                res.append((p["1"], p["2"], number(v)))
            elif re.match(r"(L|FB)\d", r):
                res.append((p["1"], p["2"], 0.05))
            elif re.match(r"F\d", r):
                res.append((p["1"], p["2"], 0.003))
            elif re.match(r"C\d", r):
                cap.append((p["1"], p["2"], number(v)))
            elif self.kind(r)[0] is None and not re.fullmatch(PLAIN, v) and v not in ("BAT54C", "2N7002"):
                unknown.append(r)
        return res + self.extra, cap, unknown

    def devices(self):
        """Diodes as (anode, cathode, -1, drop, ohms) and transistors as (drain, source, gate, threshold, ohms), each transistor with its own diode."""
        out = []
        for r, v in self.value.items():
            p = self.pins[r]
            if v == "BAT54C":                                           # 1, 2: anodes, 3: the cathode
                out += [(p[a], p["3"], None, 0.24, 10) for a in {"1", "2"}]
            elif v == "GAQY212GS":                                      # 1 anode, 2 cathode: 1.14 V at 5 mA
                out.append((p["1"], p["2"], None, 1.10, 8))
            elif v == "2N7002":                                         # 1 gate, 2 source, 3 drain; typical: 2.1 V at 0.25 mA, 1.6 here with some microamperes
                out += [(p["3"], p["2"], p["1"], 1.6, 3), (p["2"], p["3"], None, 0.6, 3)]
        return out

    def past_shunt(self, net):
        """The net at the other end of a current-sense resistor."""
        for r, p in self.at.get(net, ()):
            if re.match(r"R\d", r) and number(self.value[r]) <= 0.05:
                return self.pins[r]["2" if p == "1" else "1"]
        return net

    def ends(self, net, skip, hops=6):
        """What a signal on this net meets: through every capacitor of 1 nF or more, up to the pins of anything else."""
        seen, todo, out = {net}, [(net, hops)], []
        while todo:
            n, h = todo.pop()
            for r, p in self.at.get(n, ()):
                if (r, p) == skip:
                    continue
                if re.match(r"C\d", r) and number(self.value[r]) >= 1e-9 and h:
                    m = self.pins[r]["2" if p == "1" else "1"]
                    if m not in seen and m != "GND":
                        seen.add(m)
                        todo.append((m, h - 1))
                else:
                    out.append((r, p))
        return out

    def index(self):
        self.at = {}
        for r, d in self.pins.items():
            for p, n in d.items():
                self.at.setdefault(n, []).append((r, p))
        return self.at
