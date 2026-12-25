#!/usr/bin/env python3
"""Which parts of this board would have to be consigned: asks JLCPCB's parts library now, for the board file as it is now. ~/pcbs/CONSIGNMENT.md points here.

    python3 tools/consign_check.py                     for the 2 boards that are assembled; then how many boards the shelf is good for, thinnest parts first
    python3 tools/consign_check.py 5                   for 5 boards
    python3 tools/consign_check.py --check C2872261    one part (JLCPCB's code or the maker's number): on the board? how many? does JLCPCB have it?

Exit 0: nothing to consign (with --check: that part is not to be consigned). 3: something is short (with --check: STILL NEEDED). 2: could not ask, so nothing is known.
"Free" is the smaller of the stock and what other orders leave of it (canPresaleNumber); needed is the boards' count with JLCPCB's spares and its minimum. Changes nothing;
some 20 s. That it can say "short": ask it for 1000 boards."""
import argparse, collections, concurrent.futures, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "tools")]
os.environ["JLC_CACHE_SAVE_EVERY"] = "1000000"                                                             # once, at the end: four threads would write one file
import jlc_api                                                                                            # noqa: E402


def fitted():
    """{JLCPCB's code: [references]} of what the board file has fitted, and how many fitted parts have no code."""
    parts, none, passive = collections.defaultdict(list), [], json.load(open(os.path.join(ROOT, "gen", "passives.json")))
    for b in re.split(r"\n\t\(footprint ", open(os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb")).read())[1:]:
        p = dict(re.findall(r'\(property "([^"]*)" "([^"]*)"', b)); attr = re.search(r"\n\t\t\(attr ([^)]*)\)", b); attr = attr[1].split() if attr else []
        if "dnp" in attr or "exclude_from_bom" in attr:
            continue
        size = re.search(r"_(\d{4})_", b.split('"')[1])                                                     # a resistor or capacitor: its code is in gen/passives.json, as for the release
        code = p.get("LCSC") or passive.get("%s %s %s" % (re.match(r"[A-Z]+", p["Reference"])[0], p.get("Value"), size and size[1]), {}).get("lcsc")
        if code:
            parts[code].append(p["Reference"])
        else:
            none.append(p["Reference"])
    return parts, none


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("boards", nargs="?", type=int, default=2); a.add_argument("--check"); o = a.parse_args()
    parts, none = fitted()
    if len(parts) < 50:
        print("only %d codes read from the board file: this script no longer understands it" % len(parts)); return 2
    codes = [o.check.upper()] if o.check and o.check.upper() in parts else sorted(parts)
    try:
        with concurrent.futures.ThreadPoolExecutor(4) as ex:
            got = dict(zip(codes, ex.map(lambda c: jlc_api.by_code(c, refresh=True), codes)))
    except Exception as e:                                                                                # noqa: BLE001
        print("could not ask JLCPCB: %r" % e); return 2
    if o.check:
        want = o.check.upper(); codes = [c for c in codes if c == want or (got[c][0] and (got[c][0].get("componentModelEn") or "").upper().startswith(want))]
        if not codes:
            print("NOT NEEDED: %s is not on this board" % o.check); return 0
    rows = []
    for c in codes:
        p, when = got[c]; n = len(parts[c])
        if not p:
            rows.append((0, c, "?", n, 0, n * o.boards, True, "not listed")); continue
        free = min(int(p.get("stockCount") or 0), int(p["canPresaleNumber"]) if p.get("canPresaleNumber") is not None else 10 ** 9)
        need = jlc_api.order_qty(p, n * o.boards)
        rows.append(((free - int(p.get("lossNumber") or 0)) // n, c, p.get("componentModelEn") or "", n, free, need, free < need, when[:16]))
    rows.sort(); short = [r for r in rows if r[6]]
    show = rows if o.check else short + [r for r in rows if not r[6]][:8]
    for good, c, name, n, free, need, bad, when in show:
        print("%-10s %-22s %3d a board, %4d to buy, %7d free at %s: %s; the shelf is good for %d boards; %s" % (c, name[:22], n, need, free, when, "SHORT" if bad else "enough", max(0, good), ",".join(parts[c][:4]) + ("..." if n > 4 else "")))
    if none:
        print("fitted, but without a JLCPCB code: %s" % ", ".join(none))
    if o.check:
        print("STILL NEEDED for %d boards" % o.boards if short else "NOT NEEDED for %d boards: JLCPCB has enough" % o.boards)
    else:
        print("%d codes asked, for %d boards: %s" % (len(rows), o.boards, "to consign: %s" % ", ".join(r[1] for r in short) if short or none else "nothing to consign"))
    return 3 if short or none else 0


if __name__ == "__main__":
    sys.exit(main())
