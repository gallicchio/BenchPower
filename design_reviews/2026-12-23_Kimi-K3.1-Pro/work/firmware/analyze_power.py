#!/usr/bin/env python3
"""Read-only power-tree arithmetic for the independently reviewed bring-up thresholds."""
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "project")
sys.path.insert(0, os.path.join(ROOT, "gen"))
import blocks
import model

circuit = blocks.build(model.Circuit("analysis"))
for label, extra in (
    ("base part currents", None),
    ("documented maximum extras", {"5V": [("21 LEDs, full white", 21 * 30)], "3V3": [("two Qwiic sockets", 500), ("eight photo-relays", 40)]}),
):
    print(label)
    tree = circuit.tree(extra)
    for rail in ("5V", "3V3", "12V", "12V_IN"):
        row = tree[rail]
        print("  %-7s own=%8.3f mA total=%8.3f mA children=%s" % (rail, row["own"], row["total"], row["feeds"]))
