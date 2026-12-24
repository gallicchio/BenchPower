#!/usr/bin/env python3
"""np.py REF...  : compact pin dump (uses ../netdump.py's loader; big nets are not expanded)."""
import sys, os
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import netdump as nd
parts, nets = nd.load()
BIG = 14
def show(ref):
    p = parts[ref]
    print("%s  %s  %s  %s %s" % (ref, p["value"], p["footprint"].split(":")[-1], p["lcsc"], p["mpn"]))
    for pin in sorted(p["pins"], key=nd.PK):
        fn, net = p["pins"][pin]
        o = [("%s.%s" % (r, q)) + ("(%s)" % parts[r]["value"] if r[0] in "RCLDFY" else "") for r, q, _ in sorted(nets[net], key=lambda x: nd.KEY(x[0])) if (r, q) != (ref, pin)]
        print("  %-4s %-16s %-18s %s" % (pin, fn, net, " ".join(o) if len(o) <= BIG else "[%d pins]" % len(o)))
if sys.argv[1] == "net":
    for n in sys.argv[2:]:
        print(n, ":", " ".join("%s.%s%s" % (r, q, "(%s)" % parts[r]["value"] if r[0] in "RCLDFY" else "") for r, q, _ in sorted(nets[n], key=lambda x: nd.KEY(x[0]))))
else:
    for r in sys.argv[1:]: show(r)
