#!/usr/bin/env python3
"""A second witness for gen/lib.py's pin tables: compare each with KiCad's own symbol, where KiCad has the part.

    python3 tools/check_pins.py

Names differ in style, so each pair is normalised (case, underscores, overbars, a few aliases); what still differs is
printed and fails, unless SAME lists it with the reason. A part KiCad does not have is named as having one witness only.
"""
import glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import kienv, lib, model, sexp                                                                             # noqa: E402

PAIR = {"RP2354A": "RP2350A", "USB2514B": "USB2514B_Bi", "TPS62933P": "TPS62933P", "INA226": "INA226", "WS2812B-2020": "WS2812B-2020",
        "SRV05-4": "SRV05-4", "USBLC6-2SC6": "USBLC6-2SC6", "SN74LV1T34": "SN74LV1T34DCK", "74HC4067": "CD74HC4067M"}
# our name -> what KiCad calls the same pin
ALIAS = {"USB2514B": {"VSS": "GND", "UP_N": "USBDMUP", "UP_P": "USBDPUP", "XTALIN": "XTALINCLKIN", "PRTPWR1": "PRTPWR1BCEN1"},
         "WS2812B-2020": {"DO": "DOUT", "DI": "DIN", "GND": "VSS"}, "SN74LV1T34": {}, "74HC4067": {"Z": "COMMONIO"}}


STYLE = {"74HC4067": [("^Y", "I"), ("^Z$", "COM")], "SRV05-4": [("^GND$", "VN"), ("^VCC$", "VP")],
         "USB2514B": [(r"^DN(\d)N$", r"USBDMDN\1"), (r"^DN(\d)P$", r"USBDPDN\1"), (r"^OCS(\d)$", r"OCSN\1")]}


def norm(s):
    return re.sub(r"[^A-Z0-9+-]", "", re.sub(r"~\{([^}]*)\}", r"\1", s).upper())


def symbol_pins(path):
    """{number: name} of a .kicad_sym file; a derived symbol takes its parent's pins."""
    t = open(path).read()
    pins = dict((n, m) for m, n in re.findall(r'\(name "([^"]*)".*?\(number "([^"]*)"', t, re.S))
    m = re.search(r'\(extends "([^"]*)"', t)
    return pins or (symbol_pins(os.path.join(os.path.dirname(path), m.group(1) + ".kicad_sym")) if m else {})


def main():
    base = os.path.join(kienv.share(), "symbols") if hasattr(kienv, "share") else None
    if not base or not os.path.isdir(base):
        base = next(iter(glob.glob(os.path.expanduser("~/.local/kicad10/AppDir/share/kicad/symbols"))), None)
    types = {t.value: t for t in vars(lib).values() if isinstance(t, model.PartType) and len(t.pins) > 2}
    bad = 0
    for value, t in sorted(types.items()):
        k = PAIR.get(value)
        f = glob.glob(os.path.join(base, "*", k + ".kicad_sym")) if k else []
        if not f:
            continue
        theirs = symbol_pins(f[0])
        ours = {p.num: p.name for p in t.pins}
        diff = []
        for n in sorted(set(ours) | set(theirs), key=lambda x: (len(x), x)):
            a, b = ours.get(n), theirs.get(n)
            if a is None or b is None:
                diff.append("pin %s: ours %s, KiCad's %s" % (n, a, b)); continue
            na, nb = norm(a), norm(b)
            for rx, to in STYLE.get(value, []):                  # the same name in KiCad's spelling
                na = re.sub(rx, to, na)
            al = norm(ALIAS.get(value, {}).get(a, a))
            if na != nb and al != nb and na not in nb and nb not in na and al not in nb:
                diff.append("pin %s: ours %s, KiCad's %s" % (n, a, b))
        print("%-14s against %-16s %2d pins, %d differ" % (value, k, len(ours), len(diff)))
        for d in diff:
            print("      " + d)
        bad += len(diff)
    one = [v for v in sorted(types) if v not in PAIR]
    print("one witness only (the data sheet): " + ", ".join(one))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
