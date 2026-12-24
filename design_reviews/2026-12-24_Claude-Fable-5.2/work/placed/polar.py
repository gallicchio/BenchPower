#!/usr/bin/env python3
"""polar.py - pad -> net of every polarised part on the placed board, grouped by value. python3 -B polar.py [VALUE-substring ...]"""
import sys, collections, re
from q import FP
KEY = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
want = sys.argv[1:]
groups = collections.defaultdict(list)
for r, f in FP.items():
    groups[(f["value"], f["fpid"].split(":")[-1])].append(r)
for (val, fp), refs in sorted(groups.items()):
    if want and not any(w.lower() in val.lower() or w.lower() in fp.lower() for w in want): continue
    print(f"== {val}  [{fp}]  x{len(refs)}")
    for r in sorted(refs, key=KEY):
        f = FP[r]
        nets = collections.OrderedDict()
        for p in sorted(f["pads"], key=lambda p: (len(p["num"]), p["num"])):
            nets.setdefault(p["num"], set()).add(p["net"])
        print(f"   {r:<6} rot {f['rot']:>6.1f} ({f['x']:7.2f},{f['y']:7.2f})  " + "  ".join(f"{n}={'/'.join(sorted(v))}" for n, v in nets.items()))
