"""Pairs, buses, addresses and channel numbers, from the netlist to the firmware's tables:  python3 trace.py NETLIST FIRMWARE_SRC_DIR
Reads the netlist and the C files only."""
import re, sys
from net import load
P, N = load(sys.argv[1]); src = sys.argv[2]
H, C, G = (open(src + "/" + f).read() for f in ("board_tables.h", "board_tables.c", "board_pins.h"))
net = lambda r, p: P[r]["pins"][p][0]
bad = []
def ohms(v):
    m = re.match(r"(\d+)([kRM])(\d*)$", v); return float(m.group(1) + "." + (m.group(3) or "0")) * {"R": 1, "k": 1e3, "M": 1e6}[m.group(2)]
def say(ok, text):
    print(("ok   " if ok else "BAD  ") + text)
    if not ok: bad.append(text)
def through(n, ref=None):
    """The net on the far side of the one two-pin part (R, L, FB) on n."""
    out = [(r, [q for k, (q, _) in P[r]["pins"].items() if q != n]) for r, p in N[n] if len(P[r]["pins"]) == 2 and r[0] in "RLF" and r != ref]
    return [(r, q[0]) for r, q in out if q]
fn = {r: {f.rsplit("_", 1)[0]: k for k, (_, f) in P[r]["pins"].items()} for r in P}                                          # pin name -> number

print("## USB: + and - from the PC to every jack")
j = P["J100"]["pins"]
say({j[k][0] for k in ("A6", "B6")} == {net("U100", "8")} and {j[k][0] for k in ("A7", "B7")} == {net("U100", "9")}, "PC jack A6, B6 (D+) on the isolator's UD+ (8); A7, B7 (D-) on UD- (9)")
hub_up = {}
for h in [r for r in P if P[r]["value"] == "USB2514B"]:
    hub_up[net(h, "31")] = (h, "+"); hub_up[net(h, "30")] = (h, "-")
say(hub_up.get(net("U100", "12")) == ("U120", "+") and hub_up.get(net("U100", "13")) == ("U120", "-"), "isolator DD+ (12) and DD- (13) on U120's D+ (31) and D- (30)")
DN = {1: ("2", "1"), 2: ("4", "3"), 3: ("7", "6"), 4: ("9", "8")}                                                              # USB2514B p11: DP, DM of each downstream port
for h in sorted(r for r in P if P[r]["value"] == "USB2514B"):
    for k, (dp, dm) in DN.items():
        a, b = net(h, dp), net(h, dm)
        if a in hub_up or b in hub_up:
            say(hub_up.get(a, "-")[0] == hub_up.get(b, "-")[0] and hub_up[a][1] == "+" and hub_up[b][1] == "-", "%s port %d: D+ and D- to %s's upstream, + to +" % (h, k, hub_up[a][0])); continue
        sw = [r for r, _ in N[a] if P[r]["value"] == "TS5USBC402"]
        if sw:
            s = P[sw[0]]["pins"]
            up = s["C3"][0] == a and s["C4"][0] == b and s["C1"][0] == b and s["C2"][0] == a                            # D1+ D1- straight, D2+ D2- crossed
            c = [r for r, _ in N[s["A2"][0]] if r[0] == "J"][0]; w = P[c]["pins"]
            if P[c]["value"] == "USB-A": right = w["3"][0] == s["A2"][0] and w["2"][0] == s["A3"][0] and "D+ on pin 3, D- on 2"
            else: right = {w["A6"][0], w["B6"][0]} == {s["A2"][0]} and {w["A7"][0], w["B7"][0]} == {s["A3"][0]} and "D+ on A6 and B6, D- on A7 and B7"
            say(up and right, "%s port %d: %s, SEL low straight, SEL high exchanged; %s, %s" % (h, k, sw[0], c, right)); continue
        t = [q for q in (through(a) + through(b)) if q[0][0] == "R"]
        rp = [r for _, q in t for r, p in N[q] if P[r]["value"] == "RP2354A" and q != "3V3"]
        if t and all(q == "3V3" for _, q in t) and len(t) == 2:
            say(True, "%s port %d: both lines pulled to 3.3 V, the strap that turns a port off (usb2514b p12)" % (h, k)); continue
        if rp:
            r = rp[0]; say(net(r, fn[r]["USB_DP"]) == [q for _, q in through(a)][0] and net(r, fn[r]["USB_DM"]) == [q for _, q in through(b)][0], "%s port %d: %s's USB_DP and USB_DM through %s" % (h, k, r, ", ".join("%s %s" % (x, P[x]["value"]) for x, _ in t))); continue
        tied = {a, b}
        print("     %s port %d: %s" % (h, k, "not used: D+ on %s, D- on %s" % (a, b)))

print("\n## I2C: who is where, by its straps")
sel = {"GND": 0, "3V3": 1}
at = {}
for r in sorted(P, key=lambda r: (P[r]["value"], len(r), r)):
    v, q = P[r]["value"], P[r]["pins"]
    if v == "INA226":
        bus = q["4"][0][3]; code = lambda n, b: 0 if n == "GND" else 1 if n == "3V3" else 2 if n.endswith("SDA") else 3 if n.endswith("SCL") else None
        a = 0x40 + 4 * code(q["1"][0], bus) + code(q["2"][0], bus)
    elif v == "TCA6416A": bus, a = q["20"][0][3], 0x20 + sel[q["18"][0]]
    elif v == "TCA9539": bus, a = q["23"][0][3], 0x74 + sel[q["21"][0]] + 2 * sel[q["2"][0]]
    elif v == "TPS55288":
        fet = [x for x, _ in N[q["5"][0]] if x != r]; bus = net(fet[0], "3")[3]
        m = P[[x for x, _ in N[q["15"][0]] if x != r][0]]["value"]; a = {"0R": 0x74, "6k19": 0x74, "14k3": 0x75, "24k9": 0x75}[m]       # tps55288 p16 table 7-2
    else: continue
    say((bus, a) not in at, "%-6s %-9s bus %s 0x%02x" % (r, v, bus, a)); at[bus, a] = r
arr = lambda name: [(int(x, 0), int(y, 0)) + ((int(z),) if z else ()) for x, y, z in re.findall(r"\{(\d+), (0x[0-9a-f]+)(?:, (\d+))?\}", re.search(name + r"\[[^=]*= \{(.*?)\};", C, re.S).group(1))]
print("\n## The monitors: address, shunt and what they measure")
names = ["USB%d" % n for n in range(1, 9)] + ["OUT%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)] + ["5V", "12V"]
def res(v): m = re.match(r"(\d+)m", v); return int(m.group(1)) * 100 if m else None
en = {m.group(1): int(m.group(2)) for m in re.finditer(r"(L_\w+) = (\d+)", H)}
lines = lambda name: re.findall(r"L_\w+", re.search(name + r"\[[^=]*= \{(.*?)\};", C, re.S).group(1))
xp = [at.get(("AB"[b], a)) for b, a in arr("expanders")]
def line_net(sym):
    chip, k = divmod(en[sym], 16); r = xp[chip]
    return net(r, fn[r]["P%d%d" % (k // 8, k % 8)])
def reaches(a, b):
    return a == b or any(q == b for _, q in through(a))
for i, (b, a, sh) in enumerate(arr("monitors")):
    r = at.get(("AB"[b], a)); w = names[i]; out = net(r, "9"); hot = net(r, "10")
    want = {"U": "VBUS" + w[3:], "O": "OUT" + w[3:], "S": "SUP" + w[3:], "5": "5V", "1": "12V"}[w[0]]
    rs = [x for x, _ in N[out] if x[0] == "R" and {q for q, _ in P[x]["pins"].values()} == {out, hot}]
    kel = net(r, "8") == out
    ok = r and out == want and len(rs) == 1 and res(P[rs[0]]["value"]) * 10 == sh * 10 and kel
    if i < 20:
        e = lines("enable_line")[i]; g = line_net(e); al = net(r, "3")
        if w[0] == "S": f = "U3%s00" % w[3:]; pin = "4"
        else: f = [x for x, p in N[hot] if P[x]["value"] == "TPS259474L" and p == "6" and net(x, "5") in ("5V", "12V")][0]; pin = "1"
        ok = ok and reaches(g, net(f, pin)) and (al == net(f, pin) or [P[d]["pins"]["3"][0] for d, q in N[net(f, pin)] if P[d]["value"] == "BAT54C"] == [al])
        extra = "; %s through a resistor to %s.%s, the alarm %s" % (e, f, pin, "on the same pin" if al == net(f, pin) else "through a BAT54C on both fuses' enables")
    else:
        extra = "; the alarm on " + net(r, "3"); ok = ok and net(r, "3") == "ALLOFF_N"
    say(bool(ok), "%-5s %-6s %s 0x%02x, IN- on %s, shunt %s %s%s" % (w, r, "AB"[b], a, out, rs[0] if rs else None, P[rs[0]]["value"] if rs else "", extra))
for i, (b, a) in enumerate([q[:2] for q in arr("supplies")]):
    say(at.get(("AB"[b], a)) == "U3%d00" % (i + 1), "SUP%d is U3%d00, bus %s 0x%02x" % (i + 1, i + 1, "AB"[b], a))
print("\n## The USB-C ports' second fuse, its enable and its lock")
for n in range(4):
    f = [x for x, p in N["SUP%d" % (n + 1)] if P[x]["value"] == "TPS259474L" and p == "5"][0]
    ok = net(f, "6") == "VBSW%d" % (n + 5) and reaches(line_net(lines("psv_line")[n]), net(f, "1"))
    ov = net(f, "2"); q = [x for x, _ in N[ov] if P[x]["value"] == "2N7002"][0]
    low = [x for x, _ in N[net(q, "2")] if x[0] == "R"] if net(q, "2") != "GND" else []
    gate = line_net(lines("unlock_line")[n]); ok = ok and net(q, "3") == ov and gate == net(q, "1")
    say(ok, "USB%d from SUP%d: %s, enable %s, lock: %s on its gate %s (drain on OVLO, source %s)" % (n + 5, n + 1, f, lines("psv_line")[n], q, gate, net(q, "2")))
print("\n## Data switches, CC, contacts, sockets")
for n in range(8):
    s = [r for r in P if P[r]["value"] == "TS5USBC402" and any(x == "J1%d00" % (n + 1) for x, _ in N[net(r, "A2")])][0]
    say(line_net(lines("data_line")[n]) == net(s, "B4") and line_net(lines("swap_line")[n]) == net(s, "A1") == net(s, "B2"), "USB%d: %s OE on %s, SEL1 and SEL2 on %s" % (n + 1, s, lines("data_line")[n], lines("swap_line")[n]))
cc = lines("cc_line")
for n in range(4):
    for side in range(2):
        jc = net("J1%d00" % (n + 5), "AB"[side] + "5"); v = []
        ok = True
        for k in range(3):
            g = line_net(cc[n * 6 + side * 3 + k]); rr = [x for x, q in through(g) if any(z == jc for _, z in through(q, x))]; ok &= len(rr) == 1; v.append(ohms(P[rr[0]]["value"]) if rr else 0)
        ser = ohms([P[x]["value"] for x, q in through(jc) if q == jc + "_R"][0]); r = [ser + 1 / sum(1 / x for x in v[:m]) for m in (1, 2, 3)]
        ok &= all(abs(a / b - 1) < 0.05 for a, b in zip(r, (36e3, 12e3, 4.7e3)))                                        # USB Type-C, pull-ups to 3.3 V
        say(ok, "USB%d CC%d (%s5): %.1f k, %.1f k, %.2f k with one, two and three lines high" % (n + 5, side + 1, "AB"[side], *[x / 1e3 for x in r]))
for n in range(8):
    g = line_net(lines("contact_line")[n]); u = "U70%d" % n; say(reaches(g, net(u, "1")) and net(u, "3") == net("J700", str(2 * n + 1)) and net(u, "4") == net("J700", str(2 * n + 2)), "contact %d: %s, J700 pins %d and %d" % (n + 1, u, 2 * n + 1, 2 * n + 2))
say(line_net("L_EN_QW1") == net("U720", "3") and line_net("L_EN_QW2") == net("U721", "3"), "Qwiic sockets 1 and 2: U720 and U721")
print("\n## Multiplexers")
Y = lambda u: {k: P[u]["pins"][p][0] for p, (q, f) in P[u]["pins"].items() for k in [f.split("_")[0]]}
y1, y2 = Y("U505"), Y("U506"); n = 0
for m in re.finditer(r"^\s+A_(\w+) = (\d+)", H, re.M):
    k = int(m.group(2)); got = (y1 if k < 16 else y2)["Y%d" % (k % 16)]; n += 1
    if got != m.group(1): say(False, "channel %d is %s, the firmware says %s" % (k, got, m.group(1)))
say(True, "%d channels as the firmware has them" % n)
print("\n## The LEDs' chain")
d, order = [r for r in N["LED_5V"] if r[0][0] == "R"][0][0], []
cur = [q for q in through("LED_5V")][0][1]
while True:
    x = [r for r, p in N[cur] if P[r]["value"] == "WS2812B-2020" and p == "3"]
    if not x: break
    order.append(x[0]); cur = net(x[0], "1")
led = [int(v) for v in re.search(r"led_of\[[^=]*= \{(.*?)\};", C).group(1).split(",")]
def beside(o):                                                                       # the LED numbered with its block
    return {**{k: "D1%d04" % (k + 1) if k < 4 else "D1%d05" % (k + 1) for k in range(8)}, **{8 + k: "D2%d02" % (k + 1) for k in range(8)}, **{16 + k: "D3%d02" % (k + 1) for k in range(4)}}[o]
print("     the chain: " + " ".join(order))
for o in range(20):
    if order[led[o]] != beside(o): say(False, "%s: LED %d is %s, its block's is %s" % (names[o], led[o], order[led[o]], beside(o)))
say(len(order) == 21, "%d LEDs, and each outlet's number is the LED of its own block; the first is the status LED %s" % (len(order), order[0]))
print("\n## The controller's pins")
c = 0
for m in re.finditer(r"PIN_(\w+) (\d+)", G):
    got = net("U300", fn["U300"]["GPIO" + m.group(2)] if "GPIO" + m.group(2) in fn["U300"] else [k for k, (_, f) in P["U300"]["pins"].items() if f.startswith("GPIO%s_" % m.group(2))][0]); c += 1
    if got != m.group(1): say(False, "GPIO%s is %s, the firmware says %s" % (m.group(2), got, m.group(1)))
say(True, "%d GPIOs as the firmware has them" % c)
print("\n## ADCs, sockets")
for u, cs in (("U600", "ADC_CS1_N"), ("U601", "ADC_CS2_N")):
    say(net(u, "17") == cs and net(u, "19") == "ADC_SCK" and net(u, "21") == "ADC_MOSI" and any(q == "ADC_MISO" for _, q in through(net(u, "20"))), "%s: CS %s, SCK, DIN from MOSI, DOUT through its resistor to MISO; DRDY %s" % (u, cs, net(u, "18")))
hdr = {"J600": 0, "J601": 8}
for h, off in hdr.items():
    u = "U600" if off == 0 else "U601"; ok = True
    for k in range(8):
        a = net(h, str(2 * k + 1)); p = [x for x, (q, f) in P[u]["pins"].items() if f.startswith("AIN%dP" % k)][0]; ok &= any(q == net(u, p) for _, q in through(a)) and net(h, str(2 * k + 2)) == "GND"
    say(ok, "%s: pin 2k-1 to %s channel k-1 through its 1 M, pin 2k ground: inputs %d to %d" % (h, u, off + 1, off + 8))
for r in ("J300", "J350", "J400", "J301", "J351", "J401", "J720", "J721"):
    print("     %s: %s" % (r, ", ".join("%s %s" % (k, P[r]["pins"][k][0]) for k in sorted(P[r]["pins"]) if k.isdigit())))
print("\n%s" % ("Nothing is crossed." if not bad else "%d WRONG:\n  " % len(bad) + "\n  ".join(bad)))
