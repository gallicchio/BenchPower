#!/usr/bin/env python3
"""q.py - query the dumped board (big/placed/board.json).  python3 -B q.py REF [REF...]  prints each footprint's pads."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
B = json.load(open(os.path.join(HERE, "..", "big", "placed", "board.json")))
FP = B["footprints"]
def show(ref):
    f = FP[ref]
    print(f"{ref} {f['value']} {f['fpid']} at ({f['x']:.3f},{f['y']:.3f}) rot {f['rot']} {f['layer']} attrs={f['attrs']} dnp={f['dnp']} crtyd={[round(v,2) for v in f['crtyd']] if f['crtyd'] else None}")
    for p in f["pads"]:
        print(f"   pad {p['num']:>4} ({p['x']:8.3f},{p['y']:8.3f}) rel({p['x']-f['x']:+7.3f},{p['y']-f['y']:+7.3f}) size {p['sx']:.3f}x{p['sy']:.3f} rot {p['rot']:.0f} drill {p['dx']:.2f}x{p['dy']:.2f} {p['shape']:<10} {p['attr']:<6} net {p['net']}")
if __name__ == "__main__":
    for r in sys.argv[1:]:
        show(r)
