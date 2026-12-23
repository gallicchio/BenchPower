#!/usr/bin/env python3
"""Does the silkscreen say which way round each part goes? (gen/pin_marks.py has the rules.)

    python3 tools/silk_marks.py [board]           the audit; exit 1 if a part that can be fitted turned has no mark
    python3 tools/silk_marks.py --all [board]     every part looked at, with the reason it needs no mark
    python3 tools/silk_marks.py --add [board]     a dot at pin 1 (the cathode) where there is no mark, saved in place
    python3 tools/silk_marks.py --planted         the audit of a board with one "+" at the wrong end and one chip's mark gone; exit 1 if it finds fewer
    python3 tools/silk_marks.py --dump f.json ... the shapes round each part, for a picture

The default board is hardware/BenchPower.kicad_pcb. Writes build/silk_marks.json when the
board is the shipped one.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))

if __name__ == "__main__" and "--inside" not in sys.argv:
    import kienv
    sys.exit(subprocess.call(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], cwd=ROOT))

import pcbnew                                                           # noqa: E402
import board_info as BI                                                 # noqa: E402
import pin_marks as PM                                                  # noqa: E402


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    dump = None
    if "--dump" in args:
        i = args.index("--dump")
        dump = args[i + 1]
        del args[i:i + 2]
    flags = {a for a in args if a.startswith("--")}
    paths = [a for a in args if not a.startswith("--")]
    path = paths[0] if paths else BI.PCB
    board = pcbnew.LoadBoard(path)
    if "--planted" in flags:
        before = {r["ref"] for r in PM.Survey(board, pcbnew).rows.values() if r["needs"] and r["verdict"] != "mark"}
        silk = lambda ref: [g for g in board.FindFootprintByReference(ref).GraphicalItems() if g.GetClass() == "PCB_SHAPE" and g.GetLayer() == pcbnew.F_SilkS]      # noqa: E731
        can = board.FindFootprintByReference("C3118")
        for g in silk("C3118"):
            if g.GetShape() == pcbnew.SHAPE_T_SEGMENT and g.GetLength() < pcbnew.FromMM(1.0) and 0 in (g.GetStart().x - g.GetEnd().x, g.GetStart().y - g.GetEnd().y):
                g.Rotate(can.GetPosition(), pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T))
        for g in silk("U1101"):                                         # moved off the silkscreen, not removed: after a Remove() KiCad's Python hands out broken footprints
            g.SetLayer(pcbnew.F_Fab)
        rows = PM.Survey(board, pcbnew).rows
        found = {ref: rows[ref]["verdict"] for ref in ("C3118", "U1101") if rows[ref]["verdict"] != "mark" and ref not in before}
        print("planted: a can's '+' at the wrong end and a chip without its mark; found: %s" % (found or "NEITHER"))
        return 0 if len(found) == 2 else 1
    if "--add" in flags:
        sv, added, none = PM.add(board, pcbnew)
        tiers = {0: "clear of every part", 1: "inside its own part's courtyard", 2: "under its own part's body",
                 3: "under another part's courtyard"}
        for ref, x, y, tier in added:
            print("   dot for %-6s at (%.2f, %.2f): %s" % (ref, x, y, tiers[tier]))
        for ref in none:
            print("   NO ROOM for a dot at %s" % ref)
        import jack_labels
        shown, hidden = PM.tidy_texts(board, pcbnew, keep_hidden=set(jack_labels.JACKS))
        sv = PM.Survey(board, pcbnew)
        pcbnew.SaveBoard(path, board)
        print("%d dots added, %d parts with no room; %d references printed beside their parts, %d not printed; saved %s"
              % (len(added), len(none), len(shown), len(hidden), os.path.relpath(path, ROOT)))
    else:
        sv = PM.Survey(board, pcbnew)
    rows = sv.rows
    need = [r for r in rows.values() if r["needs"]]
    bad = [r for r in need if r["verdict"] != "mark"]
    unseen = [r for r in need if r["verdict"] == "mark" and r["seen"] < PM.A_MIN]
    if "--all" in flags:
        for r in sorted(rows.values(), key=lambda r: r["ref"]):
            if not r["needs"]:
                print("   %-6s %s %-44s no mark needed: %s" % (r["ref"], r["side"], r["footprint"][:44], r["why"]))
    kinds = {}
    for r in need:
        kinds.setdefault((r["footprint"], r["verdict"], r["seen"] >= PM.A_MIN), []).append(r)
    print("parts that fit their pads turned round, by footprint:")
    for (fpn, verdict, seen), rs in sorted(kinds.items()):
        print("   %-52s %3d  %-9s %s  mark %.2f to %.2f mm2   %s" % (
            fpn[:52], len(rs), verdict, "seen when fitted" if seen else "bare board only ",
            min(r["mark"] for r in rs), max(r["mark"] for r in rs),
            " ".join(r["ref"] for r in rs[:8]) + (" ..." if len(rs) > 8 else "")))
    n_dots = sum(1 for fp in board.GetFootprints() for g in fp.GraphicalItems() if PM.is_dot(g, pcbnew))
    print("%d parts looked at: %d fit their pads one way only, %d are wired the same either way, %d need a mark"
          % (len(rows), sum(1 for r in rows.values() if r.get("why", "").startswith("its pads")),
             sum(1 for r in rows.values() if r.get("why", "").startswith("wired")), len(need)))
    print("of those %d: %d have a mark on the silkscreen at pin 1 (%d of them dots this tool added), %d of them "
          "covered once the parts are fitted; %d have NONE or one elsewhere"
          % (len(need), len(need) - len(bad), n_dots, len(unseen), len(bad)))
    for r in need:
        if r["verdict"] == "mark" and (r.get("over") or r.get("crossed")):
            print("   %-6s %s its mark is printed over by %s" % (r["ref"], r["side"], ", ".join(
                ["%s's text '%s'" % (w, t.GetShownText(False) if hasattr(t, "GetShownText") else "") for w, t in r.get("over", [])]
                + ["%s's drawing" % c for c in r.get("crossed", [])])))
    for r in bad:
        print("   %-6s %s %-40s %s (mark %.3f mm2)" % (r["ref"], r["side"], r["footprint"][:40], r["verdict"], r["mark"]))
    refs = [fp.Reference() for fp in board.GetFootprints()]
    printed = sum(1 for t in refs if t.IsVisible() and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS))
    print("references: %d printed, %d not" % (printed, len(refs) - printed))
    out = dict(board=os.path.relpath(path, ROOT), looked_at=len(rows), need=len(need), marked=len(need) - len(bad),
               references_printed=printed, references_not_printed=len(refs) - printed,
               printed_over=sorted(r["ref"] for r in need if r["verdict"] == "mark" and (r.get("over") or r.get("crossed"))),
               dots=n_dots, covered_when_fitted=sorted(r["ref"] for r in unseen), none=sorted(r["ref"] for r in bad),
               parts={r["ref"]: dict(side=r["side"], footprint=r["footprint"], pin1=r["pin1"], verdict=r.get("verdict", r["why"]),
                                     mark_mm2=round(r.get("mark", 0.0), 3), seen_mm2=round(r.get("seen", 0.0), 3))
                      for r in rows.values()})
    if os.path.abspath(path) == os.path.abspath(BI.PCB):
        json.dump(out, open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "silk_marks.json"), "w"), indent=1, sort_keys=True)
    if dump:
        shapes = {}
        for ref, r in rows.items():
            if not r["needs"]:
                continue
            fp, side = sv.fps[ref]
            s0 = sv.silk(fp, side)
            from pin_marks import _box
            box = _box(s0.BBox(), pcbnew.ToMM) if not s0.IsEmpty() else [r["p1"][0] - 2, r["p1"][1] - 2, r["p1"][0] + 2, r["p1"][1] + 2]
            box = [box[0] - 1.5, box[1] - 1.5, box[2] + 1.5, box[3] + 1.5]

            def pts(ps):
                o = []
                for i in range(ps.OutlineCount()):
                    c = ps.Outline(i)
                    o.append([[pcbnew.ToMM(c.CPoint(k).x), pcbnew.ToMM(c.CPoint(k).y)] for k in range(c.PointCount())])
                return o
            shapes[ref] = dict(side=side, footprint=r["footprint"], p1=r["p1"], verdict=r["verdict"], box=box, silk=pts(s0),
                               openings=pts(sv.openings(side, box, grow=0.0)), yards=pts(sv.bodies(side, box)),
                               dots=[[pcbnew.ToMM(g.GetCenter().x), pcbnew.ToMM(g.GetCenter().y)] for g in fp.GraphicalItems() if PM.is_dot(g, pcbnew)])
        json.dump(shapes, open(dump, "w"))
    over = [r for r in need if r["verdict"] == "mark" and r.get("over")]              # a text over a mark hides it; a neighbour's outline beside it does not
    sys.exit(1 if (bad or over) else 0)


if __name__ == "__main__":
    main()
