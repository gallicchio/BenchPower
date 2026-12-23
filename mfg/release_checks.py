#!/usr/bin/env python3
"""The release's checks against JLCPCB's own records of each part (mfg/make_release.py calls them).

Ported 2026-12-08 from rev A's mfg/make_release.py (CostasLink-PYNQ-Z2), whose preview Jason read on 2026-10-17:
"Everything look correct except the SMAs". Rev B's first release builder wrote the CPL from KiCad's angles and the
rotation table alone; these put back what rev A's had:

  predictions()   the CPL correction JLCPCB's own drawing of each part predicts (mfg/footprint_check.py fits their
                  land pattern onto ours by pin number; a fit at d degrees predicts 360 - d), used where no preview
                  has read the part (jlc_rotation.cpl_rotation's `predicted`)
  datum_shift()   where JLCPCB's drawing has its origin in ours: they place THEIR origin at the CPL point
  simulate()      JLCPCB's drawing of every part of three or more pads, placed as the CPL says, onto our pads pin
                  for pin (the bottom side's check that needs no preview)
  code_check()    each LCSC code's JLCPCB record against the model: the maker's number, the value, the package, and
                  the stock for two boards (rev A's board found eight resistor codes that were other resistors)
"""
import collections
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "tools"))
import footprint_check as FC                                            # noqa: E402

BOARDS = 2                      # the order: two boards (docs/ORDER_NOTES.md)
SI = {"": 1.0, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3, "k": 1e3, "K": 1e3, "M": 1e6, "R": 1.0}
PKG = re.compile(r"(?:^|_)(0201|0402|0603|0805|1008|1206|1210|1812|2010|2512)(?:_|$)")


def to_cpl(x, y, aux):
    """Board millimetres (y down) to the CPL's frame: from the drill/place origin, y up."""
    ox, oy = aux or (0.0, 0.0)
    return x - ox, oy - y


def kicad_turn(x, y, deg):
    """KiCad's rotation of a footprint-local point: counter-clockwise on screen, y down."""
    a = math.radians(deg)
    return x * math.cos(a) + y * math.sin(a), -x * math.sin(a) + y * math.cos(a)


def datum_shift(fp, fit):
    """Where JLCPCB's drawing has its origin, relative to ours, in board mm (y down); only past DATUM_OK and when
    the fit is good. The fit is in our footprint as the file stores it (the bottom side already mirrored), so KiCad's
    own rotation carries it onto the board on either side."""
    if not fit or math.hypot(fit["dx"], fit["dy"]) <= FC.DATUM_OK or fit["worst"] > FC.LAND_OK:
        return 0.0, 0.0
    return kicad_turn(fit["dx"], fit["dy"], fp["at"][2])


def pad_spots(fp):
    return {(round(p["x"], 2), round(p["y"], 2)) for p in fp["pads"]
            if p["type"] != "np_thru_hole" and any(l.endswith(".Cu") for l in p["layers"])}


def predictions(fitted, fps, fits):
    """(code, footprint) -> (correction or None, why). By pin number only, and only with three or more pads matched:
    a two-pad part's polarity is a mark, not a pin number."""
    out = {}
    for ref, code in fitted:
        fp = fps[ref]
        key = (code, fp["short"])
        if key in out:
            continue
        cands = []
        for bottom in (False, True):
            fit = fits.get((code, bottom, fp["short"]))
            if fit and fit.get("how") == "by name" and fit.get("n", 0) >= 3 and fit["worst"] <= FC.LAND_WARN:
                cands.append(((360 - fit["deg"]) % 360, "bottom" if bottom else "top", fit))
        if not cands:
            some = fits.get((code, False, fp["short"])) or fits.get((code, True, fp["short"]))
            out[key] = (None, "two pads: polarity is a mark, not a pin number" if some and len(pad_spots(fp)) < 3
                        else "no fit by pin number (JLCPCB numbers its pads unlike ours, or has no drawing)")
        elif len({c[0] for c in cands}) > 1:
            out[key] = (None, "the top-side fit says %d and the bottom-side fit %d: they must agree"
                        % (cands[0][0], cands[1][0]))
        else:
            pred, side, fit = cands[0]
            out[key] = (pred, "JLCPCB's drawing turned %d to lie on ours (%s side, %d pads by number, worst %.2f mm)%s"
                        % (fit["deg"], side, fit["n"], fit["worst"],
                           "; the other side's fit agrees" if len(cands) == 2 else ""))
    return out


def jlc_pads_on_board(lp, row, aux):
    """Where JLCPCB puts the pads of their drawing for one CPL row, in board mm (y down). Top: their drawing turned
    counter-clockwise by the CPL's rotation. Bottom (jlc_rotation.BOTTOM_FLIP, from the Icepi Zero's preview): the
    part as drawn, turned counter-clockwise in the view from below, seen through the board (x mirrored)."""
    ox, oy = aux or (0.0, 0.0)
    X, Y = row["X"] + ox, oy - row["Y"]
    out = []
    for p in lp["pads"]:
        u, v = kicad_turn(p["x"], p["y"], row["R"])
        out.append((p["number"], X + (u if row["side"] == "top" else -u), Y + v))
    return out


def simulate(fitted, fps, fits, cpl, aux):
    """JLCPCB's drawing of each part placed as the CPL says must land on our pads, pin for pin. Returns (bad, ok)."""
    bad, ok = [], []
    for ref, code in fitted:
        fp = fps[ref]
        fit = fits.get((code, fp["layer"].startswith("B."), fp["short"]))
        if not fit or fit.get("how") != "by name" or fit.get("n", 0) < 3 or fit["worst"] > FC.LAND_WARN:
            continue
        lp, _ = FC.land_pattern(code)
        ours = collections.defaultdict(list)
        for p in fp["pads"]:
            ours[p["number"]].append(FC.to_board(p["x"], p["y"], fp["at"], fp["layer"]))
        theirs = collections.defaultdict(list)
        for num, x, y in jlc_pads_on_board(lp, cpl[ref], aux):
            theirs[num].append((x, y))
        worst, at = 0.0, ""
        for num, pts in theirs.items():
            if num not in ours:
                continue
            d = min(math.hypot(x - a, y - b) for x, y in pts for a, b in ours[num])
            if d > worst:
                worst, at = d, num
        unmoved = 0.0 if datum_shift(fp, fit) != (0.0, 0.0) else math.hypot(fit["dx"], fit["dy"])
        if worst > fit["worst"] + unmoved + 0.02:
            bad.append("%s (%s, %s side): JLCPCB's drawing placed by the CPL misses our pad %s by %.2f mm"
                       % (ref, code, cpl[ref]["side"], at, worst))
        else:
            ok.append(ref)
    return bad, ok


# ---- each code's record ---------------------------------------------------------------------------------------
def _qty(text, unit):
    out = set()
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*([pnuµmkKM]?)" + unit + r"(?![a-zA-Z])", text):
        out.add(round(float(m.group(1)) * SI[m.group(2)], 15))
    return out


def model_value(value, prefix):
    """('Ω'|'F'|'H', SI number) from the model's value, written as the schematic writes it: 2k67, 24R9, 0R, 4u7,
    0p3, 100n; None when it is not a plain number (a part name, '68R x4')."""
    unit = {"R": "Ω", "C": "F", "L": "H", "FB": "Ω"}.get(prefix)
    if not unit:
        return None
    m = re.match(r"^(\d+)([pnuµmkKMR])(\d*)$", value.strip())
    if not m:
        m2 = re.match(r"^(\d+(?:\.\d+)?)([pnuµmkKM]?)$", value.strip())
        return (unit, round(float(m2.group(1)) * SI[m2.group(2)], 15)) if m2 else None
    whole, mult, frac = m.groups()
    return unit, round(float(whole + "." + (frac or "0")) * SI[mult], 15)


def _norm(s):
    return re.sub(r"[\s\-_/]+", "", (s or "")).upper()


def code_check(rows, P):
    """rows: [(value, footprint, code, [refs])]. Returns (problems, low_stock, lines)."""
    import jlc_api
    problems, low, lines = [], [], []
    for value, fpn, code, refs in rows:
        if not code:
            continue
        part, ts = jlc_api.by_code(code)
        if not part:
            problems.append("%s (%s): JLCPCB has no record of it" % (code, ",".join(refs[:4])))
            continue
        desc = " ".join(str(part.get(k) or "") for k in ("describe", "componentModelEn", "componentSpecificationEn"))
        pre = refs[0].rstrip("0123456789")
        mv = model_value(value, pre)
        bad = []
        if mv:
            unit, number = mv
            have = _qty(desc.replace("µ", "u").replace("Ohm", "Ω").replace("ohm", "Ω"), unit)
            if unit == "Ω" and number == 0 and not have:
                have = {0.0} if re.search(r"\b0\s*Ω|jumper|zero", desc, re.I) else have
            if number not in have and (unit != "H" or have):
                bad.append("value %s, but JLCPCB's description says %r" % (value, desc[:100]))
        mpns = {_norm(P[r]["mpn"]) for r in refs if P[r]["mpn"] and P[r]["mpn"] != P[r]["value"]}     # a part named for what it is has no maker's number here
        model = _norm(part.get("componentModelEn"))
        if mpns and model not in mpns and not any(model.startswith(m) or m.startswith(model) for m in mpns):
            bad.append("the model says %s, JLCPCB's record %r" % ("/".join(sorted(mpns)), part.get("componentModelEn")))
        m = PKG.search(fpn)
        if m and m.group(1) not in desc:
            bad.append("footprint %s, JLCPCB's package %r" % (fpn, part.get("componentSpecificationEn")))
        need = BOARDS * len(refs)
        stock = int(part.get("stockCount") or 0)
        order = jlc_api.order_qty(part, need)
        if stock < order:
            low.append("%s %s (%s): %d in stock, %d to order for %d boards" % (code, value, ",".join(refs[:3]), stock,
                                                                              order, BOARDS))
        for b in bad:
            problems.append("%s on %s: %s" % (code, ",".join(refs[:4]) + (" ..." if len(refs) > 4 else ""), b))
        lines.append("%-11s %-22s %-6s %4d placed  stock %7d (%s)  %s" % (code, value[:22], jlc_api.library_type(part)[:6],
                                                                       len(refs), stock, ts[:16], "; ".join(bad) or "ok"))
    return problems, low, lines
