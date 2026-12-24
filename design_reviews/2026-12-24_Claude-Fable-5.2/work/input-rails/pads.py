#!/usr/bin/env python3
"""pads.py FOOTPRINT.kicad_mod ...: each pad's number, type, centre and size (mm), read with a regular expression."""
import re, sys
for f in sys.argv[1:]:
    t = open(f, encoding="utf-8").read()
    print(f.split("/")[-1])
    for m in re.finditer(r'\(pad\s+"([^"]*)"\s+(\w+)\s+(\w+)(.*?)(?=\n\t\(pad|\n\t\(model|\n\t\(embedded|\n\)\s*$)', t, re.S):
        num, typ, shape, body = m.groups()
        at = re.search(r'\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)', body)
        sz = re.search(r'\(size\s+([-\d.]+)\s+([-\d.]+)\)', body)
        lay = re.search(r'\(layers\s+([^)]*)\)', body)
        print("  pad %-4s %-10s %-9s at (%7s, %7s) rot %-4s size %s x %s  %s" % (num, typ, shape, at.group(1), at.group(2), at.group(3) or "0", sz.group(1), sz.group(2), lay.group(1) if lay else ""))
