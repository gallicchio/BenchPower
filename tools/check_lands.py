#!/usr/bin/env python3
"""Does every part fit its footprint, before there is a board?

    python3 tools/check_lands.py [--refresh]      after gen/build_model.py and tools/fp_dump.py; writes docs/LAND_CHECKS.md

Two questions. PINS: has every pin of the model a pad of that number, and every numbered pad a pin? LAND: does JLCPCB's
own land pattern for the ordered part (EasyEDA's, the one its reviewer sees) lie on our copper, by pad number, and are
its holes where ours are? The comparison is mfg/footprint_check.py's, which asks the same of the finished board.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "mfg")]
import blocks, footprint_check as fc, model, sch                                                          # noqa: E402

# looked at by a person or an agent, with the reason it is right as it is: (code, tag) -> why
VIAS = "the extra positions are the thermal vias in our ground pad"
SEEN = {("C41378174", "PADS"): VIAS, ("C16251", "PADS"): VIAS,
        ("C2872261", "NET"): "EasyEDA has no pattern; ours is TI's own (SCDS375A page 23), and mfg/check_lands.py lays the balls of the outline drawing (page 22) on it",
        ("C5203998", "NET"): "EasyEDA has no pattern; an 0402 resistor",
        ("C2760081", "PADS"): "JLCPCB draws the drain as four leads and a tab and joins the sources; ours is one drain pad",
        ("C2760081", "LAND"): "the miss is the drain pad's centre, for the same reason; the source and gate leads line up"}


def main():
    c = blocks.build(model.Circuit("x"))
    F = json.load(open(os.path.join(ROOT, "build", "footprints.json")))
    passives = json.load(open(os.path.join(ROOT, "gen", "passives.json")))
    kinds = {}
    for i in c.parts.values():
        t = i.type
        code = t.lcsc or passives.get("%s %s %s" % (t.prefix, t.value, t.footprint), {}).get("lcsc", "")
        kinds.setdefault((sch.foot(t), t.value, code), []).append(i)
    bad, L = 0, []
    done = set()
    for (foot, value, code), insts in sorted(kinds.items(), key=lambda kv: kv[0]):
        pads = F[foot]["pads"]
        nums, pins = {p[0] for p in pads if p[0]}, {p.num for p in insts[0].type.pins}
        say = []
        if pins - nums:
            say.append(("PINS", "no pad for pin " + ", ".join(sorted(pins - nums))))
        if nums - pins:
            say.append(("PINS", "no pin for pad " + ", ".join(sorted(nums - pins))))
        if code and (foot, code) not in done:
            done.add((foot, code))
            k = [dict(number=p[0], type="np_thru_hole" if p[6] else ("thru_hole" if p[5] else "smd"), x=p[1], y=p[2], w=p[3], h=p[4], drill=p[5], shape=p[7], layers=["F.Cu"]) for p in pads if p[0] or p[5]]
            inst = dict(ref=value, short=foot.split(":")[1], at=[0.0, 0.0, 0.0], layer="F.Cu", pads=k)
            try:
                probs, lp, _ = fc.check(code, [inst], [(p[1], p[2], p[5]) for p in pads if p[5]], "--refresh" in sys.argv)
                say += [(t, m) for t, m in probs if t != "datum"]
            except RuntimeError as e:
                say.append(("NET", str(e)))
        for tag, m in say:
            why = SEEN.get((code, tag))
            hard = tag.isupper() and not why
            bad += hard
            L.append("%-5s %-14s %-10s %-46s %s%s" % ("ERROR" if hard else "note", value, code, foot.split(":")[1][:46], tag + ": " + m, "  [" + why + "]" if why else ""))
    fc._cache_save()
    head = "%d kinds of part on %d footprints: %d errors, %d notes" % (len(kinds), len({k[0] for k in kinds}), bad, len(L) - bad)
    print(head)
    print("\n".join(L))
    open(os.path.join(ROOT, "docs", "LAND_CHECKS.md"), "w").write("# Do the parts fit their footprints?\n\nWritten by `tools/check_lands.py`. %s.\n\n```\n%s\n```\n" % (head, "\n".join(L)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
