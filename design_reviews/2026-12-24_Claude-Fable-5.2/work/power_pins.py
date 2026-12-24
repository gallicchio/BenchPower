#!/usr/bin/env python3
"""Section 4, table 1: every pin of every chip that sits on a supply net, by kind of part, with the highest voltage that net can carry."""
import os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netdump
parts, nets = netdump.load()
# the highest each net can be, and why (design numbers: input cut-off 15.5 V typ, 16.2 at worst; supplies 20 V set, 21 V with the converter's tolerance and the lock test)
def klass(n):
    for pat, name, most in ((r"12V_IN$", "12 V before the switch", 24.0), (r"12V(_MID|_SW)?$", "12 V bus", 16.2), (r"5V$", "5 V rail", 5.21), (r"3V3(_ADC)?$", "3.3 V", 3.43),
                            (r"PC_5V$|PC_VBUS$", "PC's 5 V", 5.5), (r"SUP\d$|S\d_VO$", "a supply's output", 21.0), (r"S\d_VCC$", "TPS55288's VCC", 5.4),
                            (r"VBUS\d$|VBSW\d$", "a USB port's VBUS", 21.0), (r"OUT\d$|P\d_SW$", "a 12 V output", 16.2), (r"QW\d_3V3$|QW\d_V$", "Qwiic 3.3 V", 3.43)):
        if re.match(pat, n): return name, most
    return None
rows = collections.defaultdict(list)
for ref, p in parts.items():
    if not re.match(r"U\d", ref): continue
    for pin, (fn, net) in p["pins"].items():
        k = klass(net)
        if k: rows[(p["value"], re.sub(r"_[A-Z]?\d+$", "", fn), k)].append(ref)
for (val, fn, (name, most)), refs in sorted(rows.items()):
    refs = sorted(set(refs), key=netdump.KEY)
    print("%-12s %-10s %-24s %5.2f V   %d: %s" % (val, fn, name, most, len(refs), " ".join(refs[:6]) + (" ..." if len(refs) > 6 else "")))
