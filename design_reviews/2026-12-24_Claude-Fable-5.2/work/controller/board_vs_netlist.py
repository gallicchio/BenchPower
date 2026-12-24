#!/usr/bin/env python3
"""board_vs_netlist.py - do the pads of the controllers' parts on the routed board carry the nets of KiCad's netlist?
Run: ~/.local/kicad10/AppDir/AppRun python3.11 board_vs_netlist.py   (reads only)"""
import importlib.util, os, re, sys
import pcbnew
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("nd", os.path.join(HERE, "..", "netdump.py")); nd = importlib.util.module_from_spec(spec); spec.loader.exec_module(nd)
parts, nets = nd.load()
B = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "..", "..", "hardware", "BenchPower.kicad_pcb"))
bad = n = 0
for ref, p in sorted(parts.items(), key=lambda kv: nd.KEY(kv[0])):
    m = re.match(r"([A-Z]+)(\d+)$", ref)
    if not (m and 300 <= int(m.group(2)) < 450): continue
    f = B.FindFootprintByReference(ref)
    if f is None: print(ref, "NOT ON BOARD"); bad += 1; continue
    onboard = {}
    for pad in f.Pads():
        onboard.setdefault(pad.GetNumber(), set()).add(pad.GetNetname().lstrip("/"))
    for pin, (fn, net) in p["pins"].items():
        n += 1
        got = onboard.get(pin)
        if got is None or got != {net}:
            if got and net.startswith("unconnected-") and all(g.startswith("unconnected-") or g == "" for g in got): continue
            print("DIFF", ref, pin, "netlist", net, "board", got); bad += 1
    if f.GetFPID().GetLibItemName().wxString() if hasattr(f.GetFPID().GetLibItemName(), "wxString") else str(f.GetFPID().GetLibItemName()) != p["footprint"].split(":")[-1]:
        print("FOOTPRINT", ref, f.GetFPID().GetLibItemName(), p["footprint"])
print(n, "pins of parts 300..449 compared,", bad, "differences")
