#!/usr/bin/env python3
"""Read the reviewed KiCad netlist without changing it. Usage: netquery.py [net NAME|ref REF|dump]."""
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(__file__), "project")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from sexp import parse, kids, kid, val

DOC = parse(open(os.path.join(ROOT, "hardware/checks/netlist.net"), encoding="utf-8").read())[0]
VALUE = {val(kid(c, "ref")): val(kid(c, "value")) for c in kids(kid(DOC, "components"), "comp")}
NETS = {}
PINS = {}
for net in kids(kid(DOC, "nets"), "net"):
    name = val(kid(net, "name")).lstrip("/")
    nodes = []
    for node in kids(net, "node"):
        ref, pin = val(kid(node, "ref")), val(kid(node, "pin"))
        f = val(kid(node, "pinfunction")) if kid(node, "pinfunction") else ""
        f = re.sub(r"_\d+$", "", f)
        item = {"ref": ref, "pin": pin, "function": f, "value": VALUE.get(ref, "")}
        nodes.append(item)
        PINS.setdefault(ref, {})[pin] = {"net": name, "function": f}
    NETS[name] = nodes


def pinsort(pin):
    return (0, int(pin)) if pin.isdigit() else (1, pin)


def refsort(item):
    return (item["ref"], pinsort(item["pin"]))


def dump():
    return {"values": VALUE, "nets": NETS, "pins": PINS}


def main():
    args = sys.argv[1:]
    if not args or args[0] == "dump":
        print(json.dumps(dump(), indent=1, sort_keys=True))
    elif args[0] == "net":
        for name in args[1:]:
            print(name)
            for x in sorted(NETS.get(name, []), key=refsort):
                print("  %(ref)s.%(pin)s %(function)s (%(value)s)" % x)
    elif args[0] == "ref":
        for ref in args[1:]:
            print(ref, VALUE.get(ref))
            for pin, x in sorted(PINS.get(ref, {}).items(), key=lambda q: pinsort(q[0])):
                print("  %s.%s %s = %s" % (ref, pin, x["function"], x["net"]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
