#!/usr/bin/env python3
"""The costed parts list, block by block, written into PLAN.md between its two marks:  python3 tools/cost_table.py

One board's parts at JLCPCB's price for two boards' quantity, from the day's cache (tools/jlc_api.py asks again when it is stale). The board, assembly,
minimum quantities, duty and shipping are in mfg/release/COST.md, made with the release.
"""
import collections, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "mfg"), os.path.join(ROOT, "gen", "place")]
import jlc_api, make_release                                                                               # noqa: E402

BLOCKS = [("Four programmable supplies", r"^\D+3[1-4]\d\d$"), ("Eight 12 V outputs", r"^\D+2[1-8]\d\d$"), ("Eight USB ports", r"^\D+1[1-8]\d\d$"),
          ("Input, 5 V and 3.3 V", r"^(\D+2\d\d|TH502)$"), ("PC's side, isolator and hubs", r"^\D+(1\d\d)$"),
          ("Controller and two debug probes", r"^\D+[34]\d\d$"), ("Voltage inputs, contacts, sensors, lights, expanders", r".")]


def main():
    P = make_release.parts()
    by = collections.Counter(p["lcsc"] for p in P.values())
    unit = {}
    for code, n in by.items():
        part, _ = jlc_api.by_code(code)
        unit[code] = jlc_api.unit_price(part, jlc_api.order_qty(part, 2 * n))
    rows, seen = [], set()
    for name, rx in BLOCKS:
        refs = [r for r in P if r not in seen and re.match(rx, r)]
        seen.update(refs)
        dear = collections.Counter()
        for r in refs:
            dear[P[r]["value"]] += unit[P[r]["lcsc"]]
        n = collections.Counter(P[r]["value"] for r in refs)
        rows.append((name, len(refs), sum(dear.values()), ", ".join("%d %s $%.2f" % (n[v], v, c) for v, c in dear.most_common(4))))
    T = ["| Block | Parts | USD a board | The dearest in it |", "|---|---:|---:|---|"] + ["| %s | %d | %.2f | %s |" % r for r in rows]
    T.append("| **All** | **%d** | **%.2f** | |" % (sum(r[1] for r in rows), sum(r[2] for r in rows)))
    path = os.path.join(ROOT, "PLAN.md")
    s = open(path).read()
    a, b = "<!-- parts -->\n", "<!-- /parts -->"
    s = s[:s.index(a) + len(a)] + "\n".join(T) + "\n" + s[s.index(b):]
    open(path, "w").write(s)
    print("\n".join(T))


if __name__ == "__main__":
    main()
