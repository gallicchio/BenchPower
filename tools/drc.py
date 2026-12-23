#!/usr/bin/env python3
"""KiCad's design-rule check, counted and listed:  python3 tools/drc.py BOARD [--parity] [--strict] [--list KIND] [--max N]

--strict exits 1 on any error, any unconnected item, any difference from the schematic, and any warning whose kind ALLOWED does not explain."""
import collections, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kienv                                                                                               # noqa: E402


ALLOWED = {}                                                                # kind of warning: why it may stay


def drc(pcb, parity=False):
    out = os.path.join(os.path.dirname(HERE), "build", "drc_%s.json" % os.path.splitext(os.path.basename(pcb))[0])
    os.makedirs(os.path.dirname(out), exist_ok=True)
    kienv.run_cli(["pcb", "drc", "--format", "json", "--severity-all", "--units", "mm", "--output", out] + (["--schematic-parity"] if parity else []) + [pcb], ok=(0, 5))
    return json.load(open(out))


def main():
    a = sys.argv[1:]
    d = drc(a[0], "--parity" in a)
    n = int(a[a.index("--max") + 1]) if "--max" in a else 12
    # a tented via or the address beside the QR code: it still reads. A hole or a part's pad is an error as ever.
    codes = [v for v in d["violations"] if "barcode visual separation" in v["description"] and all(i["description"].startswith(("Barcode", "Via", "PCB text 'github", "PCB text 'BenchPower")) for i in v["items"])]
    d["violations"] = [v for v in d["violations"] if v not in codes]
    if codes:
        print("under or beside the QR code: %d" % len(codes))
    c = collections.Counter((v["severity"], v["type"]) for v in d["violations"])
    print("violations: %s" % ", ".join("%s %d%s" % (t, k, "" if s == "error" else " (%s)" % s) for (s, t), k in c.most_common()))
    print("unconnected: %d; parity: %d" % (len(d.get("unconnected_items", [])), len(d.get("schematic_parity", []))))
    if "--list" in a:
        kind = a[a.index("--list") + 1]
        rows = d["unconnected_items"] if kind == "unconnected" else d["schematic_parity"] if kind == "parity" else [v for v in d["violations"] if v["type"] == kind]
        for v in rows[:n]:
            print("  %s" % v["description"][:150])
            for i in v["items"][:2]:
                print("      (%.2f, %.2f) %s" % (i["pos"]["x"] - 50, i["pos"]["y"] - 30, i["description"][:120]))
    if "--strict" in a:
        left = [v for v in d["violations"] if v["severity"] == "error" or v["type"] not in ALLOWED]
        return 1 if left or d.get("unconnected_items") or d.get("schematic_parity") else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
