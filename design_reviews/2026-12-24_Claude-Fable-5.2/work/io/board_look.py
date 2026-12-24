"""Run with KiCad's Python: ~/.local/kicad10/AppDir/AppRun python3.11 board_look.py
Reads hardware/BenchPower.kicad_pcb (never writes). Prints: (1) for the parts of this helper, every pad's net on the board against KiCad's netlist;
(2) the length of track of the I2C nets and others, by layer; (3) each RGB LED's nearest 100 nF on 5V; (4) where connectors' pin 1 lies."""
import os, sys, math, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump, pcbnew
parts, nets = netdump.load()
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
mm = lambda v: v / 1e6
OX, OY = 50.0, 30.0
fps = {f.GetReference(): f for f in b.GetFootprints()}
mine = [r for r, p in parts.items() if p["value"] in ("TCA6416A", "TCA9539", "74HC4067", "ADS131M08", "GAQY212GS", "WS2812B-2020", "SN74AHCT1G125", "Qwiic", "2x8", "10k NTC", "TPS2553") or r in ("D720", "FB600", "SW302")]
bad = 0
for r in sorted(mine, key=netdump.KEY):
    f = fps[r]
    seen = collections.defaultdict(set)
    for p in f.Pads():
        seen[p.GetNumber()].add(p.GetNetname().lstrip("/"))
    for pin, (fn, n) in parts[r]["pins"].items():
        got = seen.get(pin, set())
        if got != {n} and not (n.startswith("unconnected") and all(g.startswith("unconnected") or g == "" for g in got)):
            bad += 1; print("PAD/NET DIFFERENT", r, pin, n, got)
    for pin in seen:
        if pin and pin not in parts[r]["pins"] and any(seen[pin] - {""}):
            print("pad on board not in netlist:", r, pin, seen[pin])
print("pads of %d parts compared with the netlist; different: %d" % (len(mine), bad))

print("\n== where they are (mm from the board's corner), rotation, footprint")
for r in ("U500", "U501", "U502", "U503", "U504", "U505", "U506", "U600", "U601", "U301", "D300", "U700", "U707", "J600", "J601", "J700", "J720", "J721", "D720", "U720", "U721", "TH500", "TH501", "TH502", "TH503", "FB600", "SW302", "U300"):
    f = fps[r]; p = f.GetPosition()
    p1 = [q for q in f.Pads() if q.GetNumber() == "1"][0].GetPosition()
    print("  %-6s (%6.1f, %6.1f) rot %5.1f  %-55s pad 1 at (%6.2f, %6.2f)" % (r, mm(p.x) - OX, mm(p.y) - OY, f.GetOrientationDegrees(), str(f.GetFPID().GetLibItemName())[:55], mm(p1.x) - OX, mm(p1.y) - OY))

print("\n== track length by net and layer, mm (and vias)")
ln = collections.defaultdict(lambda: collections.defaultdict(float)); vias = collections.Counter(); wid = collections.defaultdict(set)
for t in b.GetTracks():
    n = t.GetNetname().lstrip("/")
    if t.GetClass() == "PCB_VIA": vias[n] += 1; continue
    ln[n][b.GetLayerName(t.GetLayer())] += mm(t.GetLength()); wid[n].add(round(mm(t.GetWidth()), 3))
for n in ("I2CA_SDA", "I2CA_SCL", "I2CB_SDA", "I2CB_SCL", "ALLOFF_N", "ADC_CK", "ADC_MCLK", "ADC_SCK", "ADC_MOSI", "ADC_MISO", "ADC_SDO1", "ADC_SDO2", "ADC_SYNC_N", "ADC_DRDY_N", "LED_0", "LED_5V", "LED_DATA", "MUX1_OUT", "MUX2_OUT", "3V3_ADC", "REF1", "REF2", "ADCAP1", "ADCAP2"):
    print("  %-11s %7.1f mm  %s  widths %s  vias %d  pads %d" % (n, sum(ln[n].values()), dict((k, round(v, 1)) for k, v in ln[n].items()), sorted(wid[n]), vias[n], len(nets[n])))
print("  LED_1..20:", " ".join("%d" % sum(ln["LED_%d" % i].values()) for i in range(1, 21)))
print("  VIN1..16 :", " ".join("%d" % sum(ln["VIN%d" % i].values()) for i in range(1, 17)))
print("  AIN1..16 :", " ".join("%.1f" % sum(ln["AIN%d" % i].values()) for i in range(1, 17)))

print("\n== each LED's nearest 100 nF between 5V and GND, mm centre to centre")
caps = [f for r, f in fps.items() if r[0] == "C" and parts[r]["value"] == "100n" and {parts[r]["pins"]["1"][1], parts[r]["pins"]["2"][1]} == {"5V", "GND"}]
out = []
for r in sorted([r for r in parts if parts[r]["value"] == "WS2812B-2020"], key=netdump.KEY):
    p = fps[r].GetPosition()
    d, c = min((math.hypot(mm(p.x - q.GetPosition().x), mm(p.y - q.GetPosition().y)), q.GetReference()) for q in caps)
    out.append("%s %s %.1f" % (r, c, d))
print("  " + "; ".join(out))

print("\n== bypass capacitors nearest to each chip's supply pins")
def nearest(ref, pin, value=None):
    f = fps[ref]; pad = [q for q in f.Pads() if q.GetNumber() == pin][0]; n = pad.GetNetname().lstrip("/"); pp = pad.GetPosition()
    best = []
    for r, g in fps.items():
        if r[0] != "C": continue
        ns = {parts[r]["pins"]["1"][1], parts[r]["pins"]["2"][1]}
        if n in ns and "GND" in ns:
            q = [x for x in g.Pads() if x.GetNetname().lstrip("/") == n][0].GetPosition()
            best.append((math.hypot(mm(pp.x - q.x), mm(pp.y - q.y)), r, parts[r]["value"]))
    best.sort()
    return "%s.%s %s: %s" % (ref, pin, n, ", ".join("%s %s %.1f mm" % (r, v, d) for d, r, v in best[:2]))
for ref, pin in (("U500", "21"), ("U500", "23"), ("U501", "21"), ("U502", "21"), ("U503", "21"), ("U504", "24"), ("U505", "24"), ("U506", "24"), ("U600", "15"), ("U600", "26"), ("U600", "24"), ("U600", "14"), ("U601", "15"), ("U601", "26"), ("U601", "24"), ("U601", "14"), ("U301", "5")):
    print("  " + nearest(ref, pin))
