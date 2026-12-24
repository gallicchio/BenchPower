#!/usr/bin/env python3
"""The LED chain, the multiplexers' channels, the ADCs' inputs and the contacts as the netlist has them, against the firmware's tables.
Uses netdump.py and reads firmware/src/board_tables.[ch] as text.   python3 -B chains.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()
ROOT = os.path.join(HERE, "..", "..", "..", "..")
fc = open(os.path.join(ROOT, "firmware", "src", "board_tables.c")).read()
fh = open(os.path.join(ROOT, "firmware", "src", "board_tables.h")).read()
bad = 0
def net(ref, pin): return parts[ref]["pins"][pin][1]
def cell(ref):
    n = int(re.sub(r"\D", "", ref))
    if n < 1000: return "STATUS" if n // 100 == 3 else "?%d" % n
    k, i = n // 1000, n // 100 % 10
    return {1: "USB%d", 2: "12V%d", 3: "SUP%d"}[k] % i

# ---- the LED chain: WS2812B-2020 pins 1 DO, 2 GND, 3 DI, 4 VDD
print("== LED chain")
leds = [r for r, p in parts.items() if p["value"] == "WS2812B-2020"]
by_di = {net(r, "3"): r for r in leds}
assert len(by_di) == len(leds)
drv = [r for r, q, _ in nets["LED_0"] if r not in leds]
print("LED_0 from", drv, [(r, parts[r]["value"], netdump.show.__name__ and [parts[r]["pins"][x][1] for x in "12"]) for r in drv])
order, n = [], "LED_0"
while n in by_di:
    r = by_di[n]; order.append(r)
    assert net(r, "2") == "GND" and net(r, "4") == "5V", r
    n = parts[r]["pins"].get("1", ("", None))[1]
    if n is None or n.startswith("unconnected"): break
print(len(order), "in the chain of", len(leds), ":", " ".join("%d:%s(%s)" % (i, r, cell(r)) for i, r in enumerate(order)))
led_of = [int(x) for x in re.search(r"led_of\[N_OUTLET\] = \{([^}]*)\}", fc).group(1).split(",")]
names = ["USB%d" % i for i in range(1, 9)] + ["12V%d" % i for i in range(1, 9)] + ["SUP%d" % i for i in range(1, 5)]   # board_tables.h: USB1 = 0, OUT1 = 8, SUP1 = 16
for o, i in enumerate(led_of):
    ok = cell(order[i]) == names[o]; bad += not ok
    if not ok: print("  firmware's light of %s is %d, which is %s" % (names[o], i, cell(order[i])))
ok = cell(order[0]) == "STATUS"; bad += not ok
print("firmware led_of agrees with the chain:", "yes" if not bad else "NO")

# ---- the multiplexers: 74HC4067 PW 9..2 Y0..Y7, 23..16 Y8..Y15, 1 Z
print("== multiplexers")
YPIN = {k: str(9 - k) for k in range(8)}; YPIN.update({k: str(31 - k) for k in range(8, 16)})
enum = dict((m.group(1), int(m.group(2))) for m in re.finditer(r"\bA_(\w+) = (\d+),", fh))
for mux, u in enumerate(("U505", "U506")):
    z = net(u, "1")
    print(u, "Z:", z, [(r, q) for r, q, _ in nets[z] if r != u], "S0..S3:", [net(u, p) for p in ("10", "11", "14", "13")], "E:", net(u, "15"), "VCC:", net(u, "24"))
    for k in range(16):
        n = net(u, YPIN[k])
        want = [a for a, v in enum.items() if v == mux * 16 + k]
        ok = (want == [n]) or (not want and n == "GND"); bad += not ok
        print("   Y%-2d pin %-2s %-9s firmware %-10s %s" % (k, YPIN[k], n, want[0] if want else "-", "" if ok else "<<< DIFFERENT"))

# ---- the ADCs: PBS 29/30 32/31 1/2 4/3 5/6 8/7 9/10 12/11 = AIN0..7 P/N
print("== ADCs")
PN = [("29", "30"), ("32", "31"), ("1", "2"), ("4", "3"), ("5", "6"), ("8", "7"), ("9", "10"), ("12", "11")]
for a, (u, j) in enumerate((("U600", "J600"), ("U601", "J601"))):
    for ch, (p, n) in enumerate(PN):
        ain = net(u, p)
        rs = [(r, parts[r]["value"], [parts[r]["pins"][x][1] for x in "12" if parts[r]["pins"][x][1] != ain][0]) for r, q, _ in nets[ain] if r[0] == "R"]
        cs = [(r, parts[r]["value"]) for r, q, _ in nets[ain] if r[0] == "C"]
        top = [x for x in rs if x[2] != "GND"][0]
        hdr = [(r, q) for r, q, _ in nets[top[2]] if r[0] == "J"]
        gnd_pin = [q for q in parts[hdr[0][0]]["pins"] if int(q) == int(hdr[0][1]) + 1 and parts[hdr[0][0]]["pins"][q][1] == "GND"]
        want = "VIN%d" % (8 * a + ch + 1)
        ok = top[2] == want and hdr[0][0] == j and int(hdr[0][1]) == 2 * ch + 1 and net(u, n) == "GND" and gnd_pin; bad += not ok
        print("  %s AIN%d P pin %-2s %-6s N pin %-2s %-4s | %s | %s | %s pin %s, pin %s GND %s" % (u, ch, p, ain, n, net(u, n), rs, cs, hdr[0][0], hdr[0][1], int(hdr[0][1]) + 1, "" if ok else "<<<"))

# ---- the contacts
print("== contacts")
cl = re.search(r"contact_line\[8\] = \{([^}]*)\}", fc).group(1).replace(" ", "").split(",")
lines = dict((m.group(1), int(m.group(2))) for m in re.finditer(r"\bL_(\w+) = (\d+),", fh))
XP = {"U500": 0, "U501": 1, "U502": 2, "U503": 3, "U504": 4}
for i in range(1, 9):
    u = "U%d" % (699 + i)
    a = net(u, "1"); r = [r for r, q, _ in nets[a] if r[0] == "R"][0]
    drv = [parts[r]["pins"][x][1] for x in "12" if parts[r]["pins"][x][1] != a][0]
    xp = [(rr, q, fn) for rr, q, fn in nets[drv] if rr in XP][0]
    line = XP[xp[0]] * 16 + int(xp[2][1]) * 8 + int(xp[2][2])
    o1, o2 = net(u, "3"), net(u, "4")
    j1 = [(rr, q) for rr, q, _ in nets[o1] if rr[0] == "J"]; j2 = [(rr, q) for rr, q, _ in nets[o2] if rr[0] == "J"]
    ok = lines[cl[i - 1][2:]] == line and net(u, "2") == "GND" and j1 == [("J700", str(2 * i - 1))] and j2 == [("J700", str(2 * i))] and len(nets[o1]) == 2 and len(nets[o2]) == 2; bad += not ok
    print("  contact %d: %s anode %s via %s %s from %s (%s.%s line %d; firmware %d) cathode %s; outputs %s %s -> %s %s %s" % (i, u, a, r, parts[r]["value"], drv, xp[0], xp[2], line, lines[cl[i - 1][2:]], net(u, "2"), o1, o2, j1, j2, "" if ok else "<<<"))
print("FAULTS:", bad)
