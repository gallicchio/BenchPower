#!/usr/bin/env python3
"""The KiCad project's design rules, net classes and custom rules, for JLCPCB's six-layer process.

    python3 gen/project.py [path of a board]      writes the .kicad_pro and .kicad_dru beside it (default: hardware/)

JLCPCB's limits for multilayer boards (capabilities page): track and space 0.09 mm, via 0.15 mm hole in a 0.25 mm pad, hole
to hole 0.2 mm, copper to a routed edge 0.2 mm. Ours are stricter everywhere. After CostasLink-FMC's gen/project.py.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board_info as BI, stack                                                                             # noqa: E402

LIMITS = {"min_clearance": 0.1, "min_track_width": 0.12, "min_via_diameter": 0.35, "min_through_hole_diameter": 0.2, "min_via_annular_width": 0.075, "min_microvia_diameter": 0.3,
          "min_microvia_drill": 0.1, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.12,
          "min_copper_edge_clearance": 0.3, "min_connection": 0.0, "min_resolved_spokes": 1, "solder_mask_clearance": 0.0, "solder_mask_min_width": 0.0, "solder_mask_to_copper_clearance": 0.0}
W, S = stack.PAIR
# name, track, clearance, via diameter, via drill, pair width, pair gap
CLASSES = [("Default", 0.15, 0.127, 0.45, 0.25, 0.15, 0.15), ("USB", W, 0.127, 0.45, 0.25, W, S), ("Rail", 0.3, 0.127, 0.45, 0.25, 0.3, 0.2), ("PC", 0.2, 0.127, 0.45, 0.25, W, S), ("Contact", 0.4, 0.127, 0.45, 0.25, 0.4, 0.2)]
PATTERNS = [("USB", "*_DP"), ("USB", "*_DM"), ("PC", "PC_5V"), ("PC", "PC_VBUS"), ("PC", "PC_GND")] + [("Rail", n) for n in ("3V3", "5V", "12V", "3V3_ADC", "1V1_*")] + [("Contact", "K?A"), ("Contact", "K?B")]
BARRIER = 5.0                                           # mm between the PC's copper and everything else (5.1 at the isolator's own pads)

DRU = '''(version 1)
# Written by gen/project.py. Edit that, not this.
(rule "isolation barrier"
    (constraint clearance (min %gmm))
    (condition "A.NetName == 'PC_*' && B.NetName != 'PC_*' && !B.memberOfFootprint('J100')"))
(rule "isolation barrier, holes"
    (constraint hole_clearance (min %gmm))
    (condition "A.NetName == 'PC_*' && B.NetName != 'PC_*' && !B.memberOfFootprint('J100')"))
(rule "the bus switch's 0.4 mm balls and the 0.4 mm leads"
    (constraint clearance (min 0.1mm))
    (condition "A.intersectsCourtyard('U*') && B.intersectsCourtyard('U*') && A.Type != 'Zone' && B.Type != 'Zone'"))
''' % (BARRIER, BARRIER)


def write(pcb=None, barrier=True):
    base = os.path.splitext(pcb or BI.PCB)[0]
    pro = base + ".kicad_pro"
    d = json.load(open(pro)) if os.path.exists(pro) else {"meta": {"version": 3}}
    d["meta"]["filename"] = os.path.basename(pro)
    d.setdefault("schematic", {}).setdefault("drawing", {})["intersheets_ref_show"] = False
    ds = d.setdefault("board", {}).setdefault("design_settings", {})
    ds.setdefault("rules", {}).update(LIMITS)
    ds.setdefault("defaults", {})
    ds["track_widths"] = [0.0, 0.15, W, 0.3, 0.5]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}] + [{"diameter": a, "drill": b} for a, b in (stack.VIA, stack.VIA_FINE)]
    sev = ds.setdefault("rule_severities", {})
    for k in ("lib_footprint_issues", "lib_footprint_mismatch", "footprint_symbol_mismatch", "silk_overlap", "silk_over_copper", "silk_edge_clearance", "text_height", "text_thickness"):
        sev[k] = "ignore"
    d["net_settings"] = {"classes": [{"name": n, "track_width": tw, "clearance": cl, "via_diameter": vd, "via_drill": vr, "diff_pair_width": dw, "diff_pair_gap": dg, "diff_pair_via_gap": dg, "bus_width": 12,
                                      "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1, "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)", "wire_width": 6,
                                      "priority": 2147483647 if n == "Default" else i} for i, (n, tw, cl, vd, vr, dw, dg) in enumerate(CLASSES)],
                         "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None, "netclass_patterns": [{"netclass": c, "pattern": p} for c, p in PATTERNS]}
    json.dump(d, open(pro, "w"), indent=2)
    open(base + ".kicad_dru", "w").write(DRU if barrier else "(version 1)\n")         # the router would hold every hole 5 mm away; its boards have keep-outs instead
    return pro


if __name__ == "__main__":
    print(write(sys.argv[1] if len(sys.argv) > 1 else None))
