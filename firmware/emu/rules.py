"""rules.py: what the data sheets ask of the parts around each chip, looked up in KiCad's netlist. It is for what the simulation does not see: straps, bias
resistors, crystals, filters, the parts that set a converter's or a fuse's numbers, connectors. Written from the data sheets and not from gen/, so that
each says the same thing twice. cuts.py takes away every wire and part in turn and shows that this file or the simulation notices.

    python3 rules.py            what is wrong with the board as it is (nothing)"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL                                                    # noqa: E402

RAILS = {"3V3": 3.33, "5V": 5.1, "12V": 12.0, "PC_5V": 5.0, "PC_VBUS": 5.0}
PF, NF, UF = 1e-12, 1e-9, 1e-6


class Rules:
    def __init__(self, nl):
        nl.index()
        self.nl, self.bad = nl, []
        self.r, self.c = {}, {}
        for r, v in nl.value.items():
            p = nl.pins[r]
            if set(p) == {"1", "2"} and r[0] in "RLF" or r.startswith("FB"):
                x = NL.number(v) if r[0] == "R" else 0.0
                for a, b in (("1", "2"), ("2", "1")):
                    self.r.setdefault(p[a], []).append((x, p[b], r))
            elif r[0] == "C" and set(p) == {"1", "2"}:
                for a, b in (("1", "2"), ("2", "1")):
                    self.c.setdefault(p[a], []).append((NL.number(v) if v[-1] not in "pnu" else float(v[:-1]) * {"p": PF, "n": NF, "u": UF}[v[-1]], p[b], r))

    # ---- what is where
    def net(self, ref, pin):
        n = self.nl.pins[ref].get(str(pin))
        return None if n is None or n.startswith("unconnected") else n

    def say(self, ref, pin, what):
        self.bad.append("%s (%s) pin %s: %s" % (ref, self.nl.value[ref], pin, what))

    def ground(self, n):
        return n in ("GND", "PC_GND")

    def ohm(self, ref, pin, to, lo, hi, why):
        """A resistor from the pin to a net (ground: 'GND'), between lo and hi ohms."""
        for x, o, _ in self.r.get(self.net(ref, pin), []):
            if (self.ground(o) if to == "GND" else re.fullmatch(to, o)) and lo <= x <= hi:
                return x
        self.say(ref, pin, "no resistor of %g to %g ohm to %s: %s" % (lo, hi, to, why))

    def cap(self, ref, pin, to, lo, hi, why, least=1):
        got = [x for x, o, _ in self.c.get(self.net(ref, pin), []) if (self.ground(o) if to == "GND" else o == to)]
        if not lo <= sum(got) <= hi or len(got) < least:
            self.say(ref, pin, "%d capacitors, %.3g uF to %s, not %.3g to %.3g: %s" % (len(got), sum(got) * 1e6, to, lo * 1e6, hi * 1e6, why))

    def rail(self, ref, pin, lo, hi, why="supply"):
        """The pin is on a rail, or behind less than an ohm, of so many volts."""
        seen, todo = set(), [self.net(ref, pin)]
        while todo:
            n = todo.pop()
            if n is None or n in seen or self.ground(n):
                continue
            if n in RAILS and lo <= RAILS[n] <= hi:
                return
            seen.add(n)
            todo += [o for x, o, _ in self.r.get(n, []) if x < 1]
        self.say(ref, pin, "%s: not on a rail of %g to %g V" % (why, lo, hi))

    def gnd(self, ref, *pins):
        for p in pins:
            if not self.ground(self.net(ref, p) or ""):
                self.say(ref, p, "not on ground")

    def nc(self, ref, *pins):
        for p in pins:
            if self.net(ref, p):
                self.say(ref, p, "is to be left open")

    def meets(self, ref, pin, *who, through=0.0, why=""):
        """The pin's net, or the one behind a resistor of `through` ohms (20 %), holds a pin of one of these kinds: (kind, pins)."""
        nets = [self.net(ref, pin)]
        if through:
            nets = [o for x, o, _ in self.r.get(nets[0], []) if abs(x - through) < 0.2 * through]
        for n in nets:
            for r, p in self.nl.at.get(n, ()):
                for k, pins in who:
                    if (r, p) != (ref, str(pin)) and self.nl.kind(r)[0] == k and p in [str(x) for x in pins]:
                        return r, p
        self.say(ref, pin, "does not come to what it is for: %s" % why)

    def divider(self, ref, pin, top, lo, hi, vref, why):
        """vref (1 + R top / R bottom), volts."""
        n = self.net(ref, pin)
        a = [x for x, o, _ in self.r.get(n, []) if re.fullmatch(top, o)]
        b = [x for x, o, _ in self.r.get(n, []) if self.ground(o)]
        v = vref * (1 + a[0] / b[0]) if a and b else float("nan")
        if not lo <= v <= hi:
            self.say(ref, pin, "its divider gives %.2f V, not %.2f to %.2f: %s" % (v, lo, hi, why))

    # ---- the chips
    def hub(self, u):                                                   # USB2514B, DS00001692
        for p in (5, 10, 15, 23, 29, 36):
            self.rail(u, p, 3.0, 3.6)
        self.gnd(u, 11, 37)
        self.ohm(u, 35, "GND", 11.88e3, 12.12e3, "RBIAS, 12.0 k 1 %")
        for p in (14, 34):
            self.cap(u, p, "GND", 0.05 * UF, 0.11 * UF, "CRFILT and PLLFILT, up to 0.1 uF")
        for p, w in ((24, "CFG_SEL0"), (25, "CFG_SEL1"), (22, "NON_REM1"), (28, "NON_REM0")):
            self.ohm(u, p, "GND", 1e3, 100e3, w + " low: its own settings, every port removable")
        self.crystal(u, 33, 32, 24)
        if self.net(u, 27) not in ("3V3", "HOST_PRESENT"):
            self.say(u, 27, "VBUS_DET is neither high nor on what says that a PC is there")
        up = self.meets(u, 31, (NL.ISO, [12]), (NL.HUB, [2, 4, 7, 9]), why="D+ to the PC")
        dn = self.meets(u, 30, (NL.ISO, [13]), (NL.HUB, [1, 3, 6, 8]), why="D- to the PC")
        if up and dn and (up[0] != dn[0] or up[0] != "U100" and int(up[1]) != int(dn[1]) + 1):
            self.say(u, 31, "D+ and D- go to different ports")
        for dm in (1, 3, 6, 8):                                         # a port with both its wires on 3.3 V is off (3.2: "disabled" by strap)
            if self.rail_by(u, dm) and self.rail_by(u, dm + 1):
                continue
            a = [self.port_end(u, dm), self.port_end(u, dm + 1)]
            if None in a or a[0][0] != a[1][0] or a[0][1:] == a[1][1:]:
                self.say(u, dm, "its pair does not come to one device: %s" % a)

    def rail_by(self, u, p):
        return any(o == "3V3" and x <= 15e3 for x, o, _ in self.r.get(self.net(u, p), []))

    def port_end(self, u, p):
        n = self.net(u, p)
        want = "p" if p in (2, 4, 7, 9) else "n"
        for m in [n] + [o for x, o, _ in self.r.get(n, []) if 20 < x < 35]:
            for r, q in self.nl.at.get(m, ()):
                k = self.nl.kind(r)[0]
                if (k, q) in {(NL.HUB, "31" if want == "p" else "30"), (NL.DATA, "C2" if want == "p" else "C1"), (NL.CHIP, "52" if want == "p" else "51")} and r != u:
                    return r, want
        return None

    def crystal(self, u, xin, xout, mhz):
        a, b = self.net(u, xin), self.net(u, xout)
        far = [b] + [o for x, o, _ in self.r.get(b, []) if 100 <= x <= 2e3]
        for r, p in self.nl.at.get(a, ()):
            if self.nl.kind(r)[0] == NL.XTAL and self.net(r, 3 if p == "1" else 1) in far:
                if not self.nl.value[r].startswith("%gM" % mhz):
                    self.say(u, xin, "its crystal is of %s, not %g MHz" % (self.nl.value[r], mhz))
                self.gnd(r, 2, 4)
                for q in (1, 3):                                        # in series they make the crystal's load: 6 to 18 pF, less some 3 pF of pins and copper
                    self.cap(r, q, "GND", 6 * PF, 30 * PF, "a crystal's load")
                return
        self.say(u, xin, "no crystal between here and pin %s" % xout)

    def chip(self, u):                                                  # RP2350, RP-008373, chapters 6, 14 and "Hardware design with RP2350"
        for p in (1, 11, 20, 30, 38, 44, 45, 49, 53, 54):
            self.rail(u, p, 3.0, 3.63)
        self.gnd(u, 47, 61)
        core = self.net(u, 50)
        for p in (6, 23, 39):
            if self.net(u, p) != core:
                self.say(u, p, "DVDD is not on the core's supply")
        self.cap(u, 50, "GND", 8 * UF, 20 * UF, "two of 4.7 uF at the core, and 100 nF", 3)
        if not any(r[0] == "L" and o == self.net(u, 48) for _, o, r in self.r.get(core, [])):
            self.say(u, 48, "no coil from LX to the core")
        self.ohm(u, 46, "3V3", 30, 36, "VREG_AVDD, 33 ohm and 4.7 uF")
        self.cap(u, 46, "GND", 4 * UF, 6 * UF, "VREG_AVDD, 33 ohm and 4.7 uF")
        self.crystal(u, 21, 22, 12)
        self.ohm(u, 22, ".*", 0.8e3, 1.2e3, "XOUT, 1 k")
        for p in (51, 52):
            self.ohm(u, p, ".*", 26, 28, "USB, 27 ohm in series")
        self.meets(u, 52, (NL.HUB, [2, 4, 7, 9]), through=27, why="D+ to a hub")
        self.meets(u, 51, (NL.HUB, [1, 3, 6, 8]), through=27, why="D- to a hub")
        for p, w in ((24, "SWCLK"), (25, "SWDIO")):
            if u == "U300":
                self.ohm(u, p, ".*", 50, 200, w + " to its connector")
        if not any(r[0] != "C" for r, _ in self.nl.at.get(self.net(u, 26), ()) if r != u):
            self.say(u, 26, "nobody can pull RUN")
        self.ohm(u, 60, ".*", 500, 1.2e3, "QSPI_SS to the BOOT button or transistor, 1 k")
        self.nc(u, 55, 56, 57, 58, 59)

    def iso(self, u):                                                   # ADuM3165: VBUS1, VDD1, crystal of 24 MHz, 100 nF each
        self.rail(u, 1, 4.5, 5.5)
        self.cap(u, 1, "GND", 0.09 * UF, 10 * UF, "VBUS1", 1)
        # 0.1 uF and no more while the regulator is used: "more than 0.1 uF can disrupt start-up sequencing, less can result in too much ripple" (applications
        # information). Up to 1 uF passed here until the second review planted one (2026-12-24). Side 2 is fed with 3.3 V on both pins and may have more.
        self.cap(u, 3, "GND", 0.09 * UF, 0.11 * UF, "VDD1, its own regulator's output: 0.1 uF exactly")
        self.crystal(u, 5, 6, 24)
        self.rail(u, 18, 3.0, 3.6), self.rail(u, 20, 3.0, 3.6)
        self.gnd(u, 2, 4, 7, 10, 11, 15, 16, 17, 19)

    def fuse(self, u):                                                  # TPS259474L, SLVSFC9: ILIM = 3334 / R, 549 to 6650 ohm; OVLO 1.20 V
        amps = {"5V": None, "12V": (3.3, 4.6)}
        out = self.nl.past_shunt(self.net(u, 6))
        lo, hi = amps.get(self.net(u, 5)) or ((5.0, 6.1) if self.net(u, 5).startswith("SUP") else (2.0, 2.5) if out in ("VBUS1", "VBUS2", "VBUS3", "VBUS4") else (3.2, 4.0))
        self.ohm(u, 9, "GND", 3334 / hi, 3334 / lo, "ILM for %g to %g A" % (lo, hi))
        self.cap(u, 7, "GND", 1 * NF, 22 * NF, "dV/dt")
        self.cap(u, 10, "GND", 0.5 * NF, 10 * NF, "ITIMER")
        self.gnd(u, 4, 8)
        self.cap(u, 5, "GND", 1 * UF, 1, "at IN")
        self.ohm(u, 1, "GND", 50e3, 500e3, "off with nobody there")
        if self.net(u, 5) != "12V":
            self.divider(u, 2, self.net(u, 5), 5.55, 5.85, 1.20, "off over 5.7 V")
        else:
            self.gnd(u, 2)
        for x, o, _ in self.r.get(out, []):
            if self.ground(o) and 1e3 < x < 10e3:
                break
        else:
            self.say(u, 6, "nothing empties %s" % out)
        for v, k in (("SMF20A", "1"), ("SS34", "1")):
            if not any(self.nl.value[r] == v and p == k and self.ground(self.net(r, 2)) for r, p in self.nl.at.get(out, ())):
                self.say(u, 6, "no %s at %s" % (v, out))
        if self.net(u, 5).startswith("SUP"):                            # the lock: a transistor that shorts the comparator's divider when the firmware opens it
            q = [r for r, p in self.nl.at[self.net(u, 2)] if self.nl.value[r] == "2N7002" and p == "3" and self.ground(self.net(r, 2))]
            if not q or not any(self.nl.kind(r)[0] == NL.EXP9539 or self.nl.kind(r)[0] == NL.EXP for r, _ in self.nl.at.get(self.net(q[0], 1), ())):
                self.say(u, 2, "no transistor of the lock")

    def conv(self, u):                                                  # TPS55288, SLVSF01B
        self.rail(u, 3, 2.7, 36)
        self.ohm(u, 8, "GND", 20e3, 100e3, "FSW: 49.9 k for some 400 kHz")
        self.ohm(u, 15, "GND", 6.0e3, 25.5e3, "MODE: forced PWM or PFM, VCC by itself, address (table 7-1)")
        self.ohm(u, 17, "GND", 20e3, 100e3, "ILIM: 330000 / R amperes")
        self.cap(u, 19, "GND", 4.7 * UF, 20 * UF, "VCC, over 4.7 uF")
        self.cap(u, 22, self.net(u, 23) or "?", 0.09 * UF, 0.25 * UF, "BOOT1")
        self.cap(u, 20, self.net(u, 21) or "?", 0.09 * UF, 0.25 * UF, "BOOT2")
        self.gnd(u, 7, 9, 10, 24)
        self.nc(u, 14, 16)
        if self.net(u, 21) != self.net(u, 25) or not any(r[0] == "L" and o == self.net(u, 21) for _, o, r in self.r.get(self.net(u, 23), [])):
            self.say(u, 23, "no coil between SW1 and SW2")
        if not any(r[0] == "R" and 1 <= x <= 10 and any(0.5 * NF <= y <= 2.5 * NF and self.ground(g) for y, g, _ in self.c.get(o, [])) for x, o, r in self.r.get(self.net(u, 21), [])):
            self.say(u, 21, "no snubber: SW2 bears 25 V (sim/spice/ring.py)")
        own = {}
        for p in (1, 2, 3, 4, 8, 11, 13, 15, 17, 18, 19, 20, 21, 22, 23, 24):                       # each on a net of its own: a label on a crossing once joined 2 and 23
            if own.setdefault(self.net(u, p), p) != p:
                self.say(u, p, "on the same net as pin %d" % own[self.net(u, p)])
        z = self.ohm(u, 18, ".*_CZ", 10e3, 40e3, "COMP's resistor")
        self.cap(u, 18, "GND", 47 * PF, 220 * PF, "COMP's second pole")
        if z:
            cz = next(o for x, o, _ in self.r[self.net(u, 18)] if x == z)
            if not any(4 * NF <= x <= 100 * NF and self.ground(o) for x, o, _ in self.c.get(cz, [])):
                self.say(u, 18, "no capacitor behind COMP's resistor")
        if not (self.net(u, 11) == self.net(u, 12) == self.net(u, 26)) or self.nl.past_shunt(self.net(u, 12)) != self.net(u, 13):
            self.say(u, 12, "VOUT, ISP and ISN are not at the shunt's ends")
        self.cap(u, 26, "GND", 60 * UF, 300 * UF, "output, ceramic", 4)
        self.cap(u, 13, "GND", 100 * UF, 1000 * UF, "output, behind the shunt", 2)
        self.ohm(u, 13, "GND", 1e3, 10e3, "a bleeder")
        self.ohm(u, 4, "GND", 50e3, 500e3, "off with nobody there")
        for gate, drain, source in ((2, "12V", self.net(u, 23)), (1, self.net(u, 23), "GND")):
            wires = [self.net(u, gate)] + [o for x, o, r in self.r.get(self.net(u, gate), []) if r[0] == "R" and x <= 10]         # past a gate resistor
            if not any(self.net(r, 5) == drain and all((self.net(r, s) or "") == source for s in (1, 2, 3)) for w in wires for r, p in self.nl.at.get(w, ()) if self.nl.value[r] == "AON7544" and p == "4"):
                self.say(u, gate, "its transistor is not between %s and %s" % (drain, source))

    def buck5(self, u):                                                 # TPS56A37, SLVSHC9
        self.rail(u, 8, 4.5, 28)
        self.ohm(u, 10, "GND", 51.8e3, 52.8e3, "MODE must have 52.3 k 1 %")
        self.divider(u, 1, "12V", 6, 9, 1.18, "its turn-on")
        self.divider(u, 2, "5V_L", 5.0, 5.2, 0.6, "the 5 V rail")
        self.cap(u, 2, "5V_L", 100 * PF, 200 * PF, "feed-forward, table 7-2")
        self.cap(u, 5, "GND", 4 * NF, 200 * NF, "SS")
        self.cap(u, 7, self.net(u, 6) or "?", 0.09 * UF, 0.25 * UF, "BOOT")
        self.gnd(u, 3, 9)
        self.coil(u, 6, "5V_L")
        self.cap(u, 8, "GND", 20 * UF, 1, "at VIN")

    def buck3(self, u):                                                 # TPS62933P, SLUSEA4: RT open 500 kHz, FB 0.8 V
        self.rail(u, 3, 3.8, 30)
        self.nc(u, 1), self.gnd(u, 4)
        self.divider(u, 2, "12V", 6, 9, 1.21, "its turn-on")
        self.divider(u, 8, "3V3", 3.25, 3.40, 0.8, "the 3.3 V rail")
        self.cap(u, 6, self.net(u, 5) or "?", 0.09 * UF, 0.25 * UF, "BST")
        self.coil(u, 5, "3V3")
        self.ohm(u, 7, "3V3", 5e3, 100e3, "PG's pull-up")
        self.cap(u, 3, "GND", 10 * UF, 1, "at VIN")

    def coil(self, u, p, to):
        if not any(r[0] == "L" and o == to for _, o, r in self.r.get(self.net(u, p), [])):
            self.say(u, p, "no coil to %s" % to)

    def hotswap(self, u):                                               # LM74800-Q1, SNOSD95: UVLO 1.231 V, OV 1.231 V, CAP to VS 0.1 uF and more
        self.divider(u, 6, self.net(u, 2) or "?", 9.0, 10.8, 1.231, "turn-on")
        self.divider(u, 5, self.net(u, 4) or "?", 14.5, 16.2, 1.231, "cut-off")
        if self.net(u, 3) != self.net(u, 2):
            self.say(u, 3, "VSNS is not at the input")
        self.cap(u, 11, self.net(u, 12) or "?", 0.1 * UF, 1 * UF, "CAP, to VS")
        self.gnd(u, 7), self.nc(u, 13)
        self.cap(u, 2, "GND", 0.09 * UF, 1 * UF, "at the anode")
        if self.net(u, 12) != self.net(u, 10):
            self.say(u, 12, "VS is not at the cathode")
        for gate, s, d in ((1, self.net(u, 2), self.net(u, 10)), (8, self.net(u, 9), self.net(u, 10))):
            if not any(self.net(r, 5) == d and all(self.net(r, k) == s for k in (1, 2, 3)) for r, p in self.nl.at.get(self.net(u, gate), ()) if self.nl.value[r] == "BSC014N04LS" and p == "4"):
                self.say(u, gate, "its transistor is not between %s and %s" % (s, d))
        x = self.ohm(u, 8, ".*", 50, 500, "the slow switch-on's resistor")
        if x:
            o = next(o for y, o, _ in self.r[self.net(u, 8)] if y == x)
            if not any(100 * NF < y < 2 * UF and self.ground(g) for y, g, _ in self.c.get(o, [])):
                self.say(u, 8, "no capacitor for the slow switch-on")
        if not any(self.nl.value[r] == "BZT52C12" and p == "1" and self.net(r, 2) == self.net(u, 9) for r, p in self.nl.at.get(self.net(u, 8), ())):
            self.say(u, 8, "no zener from gate to source")
        if not any(self.nl.value[r] == "SMBJ24CA" for r, _ in self.nl.at.get(self.net(u, 2), ())):
            self.say(u, 2, "no clamp at the input")
        if not any(r[0] == "F" for _, _, r in self.r.get(self.net(u, 2), [])):
            self.say(u, 2, "no fuse before it")

    def limit(self, u):                                                 # TPS2553, SLVS841: 23.7 k to 226 k at ILIM; EN is active high
        self.rail(u, 1, 2.5, 6.5), self.gnd(u, 2)
        self.ohm(u, 5, "GND", 40e3, 226e3, "ILIM, some 300 mA")
        self.ohm(u, 3, "GND", 10e3, 500e3, "off with nobody there")
        self.cap(u, 6, "GND", 1 * UF, 150 * UF, "OUT")

    def contact(self, u):                                               # GAQY212GS: 5 to 30 mA
        self.ohm(u, 1, ".*", 150, 300, "the LED's resistor")
        self.gnd(u, 2)
        a, b = self.meets(u, 3, (NL.INPUTS, range(1, 17)), why="the contacts' socket"), self.meets(u, 4, (NL.INPUTS, range(1, 17)), why="the contacts' socket")
        if a and b and (a[0] != b[0] or {int(a[1]) + 1} != {int(b[1])} or int(a[1]) % 2 == 0):
            self.say(u, 3, "its two ends are not side by side on the socket")

    def usbc(self, j):
        if self.nl.value[j].startswith("USB-C") and self.net(j, "A4") == "PC_VBUS":
            for p in ("A5", "B5"):
                self.ohm(j, p, "GND", 4.6e3, 5.6e3, "5.1 k: a device")
        for group, w in ((("A4", "A9", "B4", "B9"), "VBUS"), (("A6", "B6"), "D+"), (("A7", "B7"), "D-")):
            if len({self.net(j, p) for p in group}) != 1 or None in [self.net(j, p) for p in group]:
                self.say(j, group[0], "the contacts of %s are not together" % w)
        self.gnd(j, "A1", "A12", "B1", "B12")

    def usba(self, j):
        self.meets(j, 3, (NL.DATA, ["A2"]), why="D+")
        self.meets(j, 2, (NL.DATA, ["A3"]), why="D-")
        self.gnd(j, 4)
        if not (self.net(j, 1) or "").startswith("VBUS"):
            self.say(j, 1, "no 5 V")

    def qwiic(self, j):                                                 # 1 ground, 2 3.3 V, 3 SDA, 4 SCL (SparkFun)
        self.gnd(j, 1)
        self.meets(j, 2, (NL.LIMIT, [6]), why="its 3.3 V")
        for p, pin in ((3, (7, 9)), (4, (8, 10))):
            self.meets(j, p, (NL.CHIP, pin), through=100, why="the controller")
            self.ohm(j, p, self.net(j, 2) or "?", 2e3, 10e3, "a pull-up")

    def button(self, s):
        if not (self.net(s, 1) and self.ground(self.net(s, 2) or "")):
            self.say(s, 1, "is not between a wire and ground")
        n = self.net(s, 1)
        near = [n] + [o for x, o, _ in self.r.get(n, []) if x <= 1e3]
        if not any(self.nl.kind(r)[0] == NL.CHIP for m in near for r, _ in self.nl.at.get(m, ())):
            self.say(s, 1, "does not come to the controller")

    def monitor(self, u):                                               # INA226, SBOS547: 1 A1, 2 A0, 3 alert, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+
        self.rail(u, 6, 2.7, 5.5), self.gnd(u, 7)
        self.meets(u, 4, (NL.CHIP, [2, 4]), why="SDA"), self.meets(u, 5, (NL.CHIP, [3, 5]), why="SCL")
        if not any(o == self.net(u, 9) and x <= 0.025 for x, o, _ in self.r.get(self.net(u, 10), [])):
            self.say(u, 10, "no shunt between IN+ and IN-")
        if self.net(u, 8) != self.net(u, 9):
            self.say(u, 8, "does not measure what leaves the shunt")
        a = self.net(u, 3)
        ends = {a} | {n for r, p in self.nl.at.get(a, ()) if self.nl.value[r].startswith("BAT54C") for n in self.nl.pins[r].values()}
        if a != "ALLOFF_N" and not any(self.nl.kind(r)[0] in (NL.FUSE, NL.CONV) for n in ends for r, _ in self.nl.at.get(n, ())):
            self.say(u, 3, "the alert switches nothing off")
        code = {"GND": 0, "3V3": 1, self.net(u, 4): 2, self.net(u, 5): 3}
        if self.net(u, 1) not in code or self.net(u, 2) not in code:
            self.say(u, 1, "an address pin is open")
            return
        me = (self.net(u, 5), code[self.net(u, 1)], code[self.net(u, 2)])
        if self.seen.setdefault(me, u) != u:
            self.say(u, 1, "has the address of %s" % self.seen[me])

    def offers(self, j):                                                # Type-C 2.x table 4-27, pull-ups to 3.3 V: 36 k 20 %, 12 k 5 %, 4.7 k 5 %; here up to three in parallel
        if self.net(j, "A4") == "PC_VBUS":
            return
        for p in ("A5", "B5"):
            s = [(x, o) for x, o, _ in self.r.get(self.net(j, p), []) if x < 10e3]
            up = sorted((x for x, o, _ in self.r.get(s[0][1], []) if o != self.net(j, p) and not self.ground(o) and any(self.nl.kind(r)[0] in (NL.EXP, NL.EXP9539) for r, _ in self.nl.at.get(o, ()))), reverse=True) if s else []
            if len(up) != 3:
                self.say(j, p, "%d pull-ups, not three" % len(up))
                continue
            if not any(80e3 < x < 120e3 and self.ground(o) for x, o, _ in self.r.get(s[0][1], [])):
                self.say(j, p, "nothing holds the line, and three inputs of an expander, while the port offers nothing")
            for n, (want, tol) in enumerate(((36e3, .2), (12e3, .05), (4.7e3, .05)), 1):
                x = s[0][0] + 1 / sum(1 / y for y in up[:n])
                if abs(x / want - 1) > tol:
                    self.say(j, p, "offer %d is %.0f ohm, not %.0f" % (n, x, want))
            if not any(any(self.nl.kind(r)[0] == NL.MUX for r, _ in self.nl.at.get(o, ())) for x, o, _ in self.r.get(self.net(j, p), []) if x > 50e3):
                self.say(j, p, "its level is not measured")

    def expander(self, u):                                              # TCA6416A (24-pin QFN), SCPS194, and TCA9539 (TSSOP), SCPS202
        nine = self.nl.kind(u)[0] == NL.EXP9539
        for p in (24,) if nine else (21, 23):
            self.rail(u, p, 1.65, 5.5)
        self.gnd(u, *((12,) if nine else (9, 25)))
        if self.net(u, 3 if nine else 24) != "ALLOFF_N":
            self.say(u, 3 if nine else 24, "the stop button does not reset it")
        self.meets(u, 23 if nine else 20, (NL.CHIP, [2, 4]), why="SDA"), self.meets(u, 22 if nine else 19, (NL.CHIP, [3, 5]), why="SCL")
        for p in (2, 21) if nine else (18,):
            if self.net(u, p) not in ("GND", "3V3"):
                self.say(u, p, "an address pin is open")

    def swap(self, u):                                                  # TS5USBC402, SCDS373: A2, A3 the plug's D+, D-; C3, C4 the first pair, C1, C2 the second, here crossed: that is the SWAP
        self.rail(u, "B1", 2.3, 5.5), self.gnd(u, "B3")
        self.meets(u, "A2", (NL.USBA, [3]), (NL.USBC, ["A6"]), why="the plug's D+")
        self.meets(u, "A3", (NL.USBA, [2]), (NL.USBC, ["A7"]), why="the plug's D-")
        dp = self.meets(u, "C3", (NL.HUB, [2, 4, 7, 9]), why="the hub's D+")
        dm = self.meets(u, "C4", (NL.HUB, [1, 3, 6, 8]), why="the hub's D-")
        if dp and dm and (dp[0] != dm[0] or int(dp[1]) != int(dm[1]) + 1):
            self.say(u, "C3", "D+ and D- are of different ports")
        if self.net(u, "C1") != self.net(u, "C4") or self.net(u, "C2") != self.net(u, "C3"):
            self.say(u, "C1", "the second pair is not the first one crossed")
        if self.net(u, "A1") != self.net(u, "B2"):
            self.say(u, "A1", "SEL1 and SEL2 are not together")
        self.ohm(u, "A1", "GND", 10e3, 220e3, "not crossed with nobody there")
        self.ohm(u, "B4", "3V3", 10e3, 220e3, "open with nobody there")

    def adc(self, u):                                                   # ADS131M08 (TQFP), SBAS950: pin table and figure "typical connections"
        self.rail(u, 15, 2.7, 3.6), self.rail(u, 26, 1.65, 3.6)
        self.gnd(u, 13, 25, 28)
        self.cap(u, 24, "GND", 0.2 * UF, 0.24 * UF, "CAP, 220 nF")
        self.cap(u, 15, "GND", 0.9 * UF, 20 * UF, "AVDD, 1 uF")
        self.cap(u, 14, "GND", 0.09 * UF, 2 * UF, "REFIN")
        self.nc(u, 22, 27)
        self.meets(u, 23, (NL.ADC, [23]), why="the clock of the other one")
        self.ohm(u, 23, "ADC_MCLK", 10, 100, "the clock's series resistor")
        for p, q in ((29, 30), (32, 31), (1, 2), (4, 3), (5, 6), (8, 7), (9, 10), (12, 11)):
            self.gnd(u, q)
            self.cap(u, p, "GND", 0.5 * NF, 100 * NF, "the input's filter")
            self.ohm(u, p, "GND", 34e3, 38.6e3, "the input's divider")            # under 1 M: 35 V must stay under the ADC's 1.2 V with its own 338 k 30 % high, and full scale under 40 V

    def mux(self, u):                                                   # 74HC4067 (QFN), 16 inputs
        self.rail(u, 24, 2, 6), self.gnd(u, 12, 15)
        for p in (2, 3, 4, 5, 6, 7, 8, 9, 16, 17, 18, 19, 20, 21, 22, 23):
            n = self.net(u, p)
            if n is None or self.ground(n):
                if n is None:
                    self.say(u, p, "an input is open")
                continue
            self.cap(u, p, "GND", 0.5 * NF, 1 * UF, "an input's filter")
            if not any(x <= 110e3 for x, _, _ in self.r.get(n, [])):
                self.say(u, p, "nothing drives this input")

    def sockets(self, u):                                               # Raspberry Pi's three-pin sockets: SWCLK, ground, SWDIO; and into the target, ground, out of it
        if u == "U300":
            ways = ((24, 1, 100), (25, 3, 100), (43, 1, 4700), (42, 3, 4700))
        else:                                                           # their debugprobe: GPIO 12 SWCLK, 13 SWDIO in, 14 SWDIO, 4 TX, 5 RX
            ways = ((16, 1, 100), (18, 3, 100), (7, 1, 100))
            for p in (17, 8):                                           # what the target drives comes through a buffer that takes 1.8 V, and rests high
                b = [r for r, q in self.nl.at.get(self.net(u, p), ()) if self.nl.value[r].startswith("SN74LV1T34") and q == "4"]
                n = self.net(b[0], 2) if b else None
                if not n or not any(self.nl.value[r].startswith("SH 1x3") and q == "3" for r, q in self.nl.at.get(n, ())):
                    self.say(u, p, "nothing from the socket")
                elif any(x <= 1e3 and o in self.nl.pins[u].values() for x, o, _ in self.r.get(n, [])):
                    # SWDIO: the chip's own pad is on this wire, and pulls it down with as little as 36 k (pad table) in reset, in the boot ROM and until
                    # debugprobe is asked for a session. 15 k leaves 2.1 V of 3.0, where the buffer asks 1.48 at the most; a board must still pull it low
                    if not any(o == "3V3" and 2.2e3 <= x <= 15e3 for x, o, _ in self.r.get(n, [])):
                        self.say(u, p, "nothing holds the socket's wire high against the chip's own pad, which pulls down with 36 k")
                elif not any(o == "3V3" and 47e3 <= x <= 220e3 for x, o, _ in self.r.get(n, [])):
                    self.say(u, p, "nothing holds the socket's wire high")
        for p, q, ohm in ways:
            n = [o for x, o, _ in self.r.get(self.net(u, p), []) if abs(x - ohm) < 1]
            j = [r for r, k in self.nl.at.get(n[0], ()) if self.nl.value[r].startswith("SH 1x3") and k == str(q)] if n else []
            if not j:
                self.say(u, p, "does not reach contact %d of a socket" % q)
            else:
                self.gnd(j[0], 2)

    def lvbuf(self, u):                                                 # SN74LV1T34 (SCLS743): at 3.3 V it takes 1.36 V for a high, which is what a 1.8 V target gives; at 5 V it wants 2 V
        self.rail(u, 5, 3.0, 3.6, "its supply sets what counts as a high")
        self.gnd(u, 3)

    def all(self):
        self.seen = {}
        for u in self.nl.of(NL.CHIP):
            self.sockets(u)
        for j in self.nl.of(NL.USBC):
            self.offers(j)
        f = {NL.MON: self.monitor, NL.EXP: self.expander, NL.EXP9539: self.expander, NL.DATA: self.swap, NL.ADC: self.adc, NL.MUX: self.mux, NL.HUB: self.hub, NL.CHIP: self.chip, NL.ISO: self.iso, NL.FUSE: self.fuse, NL.CONV: self.conv, NL.BUCK5: self.buck5, NL.BUCK3: self.buck3,
             NL.HOTSWAP: self.hotswap, NL.LIMIT: self.limit, NL.CONTACT: self.contact, NL.USBC: self.usbc, NL.USBA: self.usba, NL.QWIIC: self.qwiic, NL.BUTTON: self.button, NL.LVBUF: self.lvbuf}
        for k, rule in f.items():
            for u in self.nl.of(k):
                rule(u)
        return self.bad


if __name__ == "__main__":
    out = Rules(NL.Netlist()).all()
    print("\n".join(out) or "every rule holds")
    sys.exit(bool(out))
