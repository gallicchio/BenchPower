#!/usr/bin/env python3
"""board_vs_net.py : for the USB parts, every pad's net in the routed board (big/usb/fp.json from dump_fp.py) against KiCad's netlist; and the side and turn of each part."""
import sys, os, json, re
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(H, ".."))
import netdump as nd
parts, nets = nd.load()
fp = json.load(open(os.path.join(H, "..", "big", "usb", "fp.json")))
mine = [r for r in parts if re.fullmatch(r"J100|R10[01]|D100|U100|Y1[02468]0|U1[2468]0|U1[1-4]02|U1[5-8]03|J1[1-8]00|D1[1-4]0[23]|D1[5-8]0[34]|D53[01]|R1[5-8](1[7-9]|2[0-8])|U300|U350|U400|R30[12]|R35[12]|R40[12]|C10[0-6]|FB100|C1[2468][0-9]|C1[3579]0|R1[2468][0-9]|R19[89]", r)]
bad = n = 0
for r in sorted(mine, key=nd.KEY):
    f = fp[r]
    for p in f["pads"]:
        if not p["n"]: continue
        want = parts[r]["pins"].get(p["n"], ("", ""))[1]
        n += 1
        if want != p["net"]:
            bad += 1; print("DIFFERENT", r, p["n"], "board:", p["net"], "netlist:", want)
    if f["layer"] != "F.Cu": print(r, "is on", f["layer"])
print(len(mine), "parts,", n, "pads compared,", bad, "different")
