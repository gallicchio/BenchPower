#!/usr/bin/env python3
"""jlc_pins.py CODE... - the pin numbers and names of JLCPCB's own symbol of an order code (mfg/jlc_footprint_cache.json, docType 2):
whether their pad 1 is the same terminal as ours, which matching pads 'by number' takes for granted."""
import json, re, sys, os, html
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../../mfg/jlc_footprint_cache.json")))
for code in sys.argv[1:]:
    out = []
    for r in d[code]["result"]:
        if r.get("docType") != 2: continue
        s = r["svg"]
        for g in re.findall(r'<g c_partid="part_pin".*?</g>', s, flags=re.S):
            num = re.search(r'c_spicepin="([^"]*)"', g)
            texts = [html.unescape(t) for t in re.findall(r'<text[^>]*>([^<]*)</text>', g)]
            out.append((num.group(1) if num else "?", texts))
        name = re.search(r'c_para="([^"]*)"', s)
    print(code, (name.group(1).split("`")[3] if name else ""), "|", "  ".join(f"{n}:{'/'.join(t)}" for n, t in sorted(out)))
