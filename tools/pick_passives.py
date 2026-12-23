#!/usr/bin/env python3
"""Pick an order code for every resistor, capacitor and bead the model uses: Basic first, then stock.

    python3 tools/pick_passives.py      writes gen/passives.json (committed; the build reads it). A code chosen before stays, if it still fits
                                        and JLCPCB has at least LEAST of it; --again chooses all of them anew

A row is taken only if JLCPCB's own description states the value, the case, the tolerance and, for a capacitor, the
dielectric and a voltage at least the one asked for here. Prints each choice.
"""
import collections, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import blocks, find_part, jlc_api, model                                                                   # noqa: E402

# the least voltage rating by value and case: 12 V and the supplies' 20 V reach the first four
VOLT = {("100n", "0402"): 50, ("1u", "0603"): 50, ("4n7", "0402"): 50, ("1n", "0402"): 50, ("10u", "0603"): 10, ("4u7", "0603"): 16,
        ("4u7", "0402"): 6.3, ("1u", "0402"): 10}
# the least power rating, mW, where a case's usual one is not enough: the resistor in each CC wire has 20 V on it when a board shorts VBUS to CC
MILLIWATT = {("2k2", "0805"): 250}


def ohms(v):
    m = re.fullmatch(r"(\d+)([Rkm M])(\d*)", v)
    x = float("%s.%s" % (m.group(1), m.group(3) or 0)) * {"R": 1, "k": 1e3, "M": 1e6}[m.group(2)]
    return x


def words(kind, v):
    if kind == "R":
        x = ohms(v)
        for div, u in ((1e6, "MΩ"), (1e3, "kΩ"), (1, "Ω")):
            if x >= div:
                return "%g%s" % (x / div, u)
    m = re.fullmatch(r"(\d+)([pnu])(\d*)", v)
    x = float("%s.%s" % (m.group(1), m.group(3) or 0))
    return "%g%sF" % (x, {"p": "p", "n": "n", "u": "u"}[m.group(2)])


def fits(kind, v, pkg, text, volt):
    t = text.replace("µ", "u").replace("μ", "u")
    if not re.search(r"(?<![\d.])%s(?![\w])" % re.escape(words(kind, v)), t):
        return False
    if kind == "R":
        w = re.search(r"(\d+)mW", t)
        return "±1%" in t and (v, pkg) not in MILLIWATT or (w is not None and "±1%" in t and int(w[1]) >= MILLIWATT.get((v, pkg), 0))
    vs = [float(a) * (1000 if k else 1) for a, k in re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)(k?)V(?![\w])", t)]
    if not vs or min(vs) < volt:
        return False
    return ("C0G" in t or "NP0" in t) if v.endswith("p") or re.match(r"\d+p", v) else ("X7R" in t or "X5R" in t or "C0G" in t)


LEAST = 2000


def main():
    c = blocks.build(model.Circuit("x"))
    need = collections.Counter((i.type.prefix, i.type.value, i.type.footprint) for i in c.parts.values() if len(i.type.pins) == 2 and not i.type.lcsc)
    path = os.path.join(ROOT, "gen", "passives.json")
    out, was = {}, json.load(open(path)) if os.path.exists(path) and "--again" not in sys.argv else {}
    for (kind, v, pkg), n in sorted(need.items()):
        case = pkg.split()[0]                                               # "0402 wide" is a land of ours for a 0402
        if kind == "FB":
            rows, _ = find_part.best("600Ω ferrite bead 0603", n=20, must="600Ω 0603")
        else:
            volt = VOLT.get((v, case), 25 if kind == "C" else 0)
            rows = []
            for q in ("%s %s" % (words(kind, v), case), "%s %s ±1%%" % (words(kind, v), case) if kind == "R" else "%s %s %gV" % (words(kind, v), case, volt)):
                got, _ = find_part.best(q, n=400, must="")
                rows += [r for r in got if (r.get("componentSpecificationEn") or "").strip() == case and fits(kind, v, case, r.get("describe") or "", volt)]
            rows.sort(key=lambda r: (jlc_api.library_type(r) == "Extended", -(r.get("stockCount") or 0)))
        if not rows:
            print("NONE  %s %s %s" % (kind, v, pkg))
            continue
        kept = [r for r in rows if r["componentCode"] == was.get("%s %s %s" % (kind, v, pkg), {}).get("lcsc") and (r.get("stockCount") or 0) >= LEAST]
        r = (kept or rows)[0]
        out["%s %s %s" % (kind, v, pkg)] = dict(lcsc=r["componentCode"], mpn=r.get("componentModelEn"), maker=r.get("componentBrandEn"), library=jlc_api.library_type(r),
                                               says=(r.get("describe") or "")[:90])
        print("%3d %-2s %-5s %-5s %-10s %-9s %9d  %s" % (n, kind, v, pkg, r["componentCode"], jlc_api.library_type(r), r.get("stockCount") or 0, (r.get("describe") or "")[:70]))
    json.dump(out, open(path, "w"), indent=1, ensure_ascii=False, sort_keys=True)
    return 1 if len(out) < len(need) else 0


if __name__ == "__main__":
    sys.exit(main())
