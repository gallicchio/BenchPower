"""fp.py REF... : print a footprint's pads from big/usb/fp.json (made by dump_fp.py)."""
import sys, json, os
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "big", "usb", "fp.json")))
for r in sys.argv[1:]:
    f = d[r]
    print("%s %s at (%.3f, %.3f) rot %g %s" % (r, f["fp"], f["x"], f["y"], f["rot"], f["layer"]))
    for p in f["pads"]:
        print("   %-4s (%8.3f, %8.3f) rel (%+.3f, %+.3f)  %-5.2fx%-5.2f %s" % (p["n"], p["x"], p["y"], p["x"] - f["x"], p["y"] - f["y"], p["sx"], p["sy"], p["net"]))
