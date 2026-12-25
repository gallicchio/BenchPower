#!/usr/bin/env python3
"""The release's checks against JLCPCB's own records of each part (mfg/make_release.py calls them).

Ported 2026-12-08 from rev A's mfg/make_release.py (CostasLink-PYNQ-Z2), whose preview Jason read on 2026-10-17:
"Everything look correct except the SMAs". Rev B's first release builder wrote the CPL from KiCad's angles and the
rotation table alone; these put back what rev A's had:

  predictions()   the CPL correction JLCPCB's own drawing of each part predicts (mfg/footprint_check.py fits their
                  land pattern onto ours by pin number; a fit at d degrees predicts 360 - d), used where no preview
                  has read the part (jlc_rotation.cpl_rotation's `predicted`)
  datum_shift()   where JLCPCB's drawing has its origin in ours: they place THEIR origin at the CPL point
  simulate()      JLCPCB's drawing of every part, placed as the CPL says, must lie on our pads (the bottom side's
                  check that needs no preview); blind() plants its faults in every release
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
    """Where JLCPCB's drawing has its origin, relative to ours, in board mm (y down): footprint_check.zero_of(). The fit is in our footprint as the file
    stores it (the bottom side already mirrored), so KiCad's own rotation carries it onto the board on either side."""
    zx, zy = fit["zero"] if fit else (0.0, 0.0)
    return kicad_turn(zx, zy, fp["at"][2]) if zx or zy else (0.0, 0.0)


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


MIDDLE = 0.25           # mm between the middles of the two patterns. A drain drawn longer makes 0.15 of it (AON7544), 0.5 is what must be seen of any part
OTHER_SHAPE = {"C2760081": "TDSON-8: they draw the drain's four leads, which reach 0.4 mm farther than our one drain pad; its source and gate leads lie centred on ours"}
LEAST = 0.40            # of a pad of theirs on ours. The least of a part placed right here is 0.47 (a source drawn with a bridge), then 0.67; one that misses has 0


def simulate(fitted, fps, cpl, aux):
    """JLCPCB's drawing of each part, placed as the CPL says, must lie on our pads: number for number, or place for place where there are only two
    (their polarity is a mark). It knows nothing of how the CPL was made, and it forgives nothing: until 2026-12-24 it was given the fit, allowed for every
    shift that had been found and not made, and so passed eight MOSFETs whose leads stood 0.68 mm off. Returns (bad, ok, those without a drawing)."""
    bad, ok, none = [], [], []
    for ref, code in fitted:
        fp = fps[ref]
        try:
            lp, _ = FC.land_pattern(code)
        except RuntimeError:
            lp = None
        if not lp or not lp["pads"]:
            none.append(ref)
            continue
        R = cpl[ref]["R"]
        theirs = [dict(p, x=x, y=y, rot=p["rot"] + R) for p, (_, x, y) in zip(lp["pads"], jlc_pads_on_board(lp, cpl[ref], aux))]
        ours = [dict(p, x=x, y=y) for p, (x, y) in ((p, FC.to_board(p["x"], p["y"], fp["at"], fp["layer"])) for p in fp["pads"])]
        dx, dy, there, now = FC.best_shift(theirs, ours, len(pad_spots(fp)) > 2)
        mid = [[(min(p[k] for p in q) + max(p[k] for p in q)) / 2 for k in "xy"] for q in (theirs, copper(dict(pads=ours)))]
        off = 0.0 if code in OTHER_SHAPE else math.dist(*mid)
        if now is None or now < LEAST:
            bad.append("%s (%s, %s side): JLCPCB's drawing placed by the CPL has a pad that lies %s on ours"
                       % (ref, code, cpl[ref]["side"], "nowhere" if not now else "%.0f %%" % (100 * now)))
        elif there > now + FC.GAIN:
            bad.append("%s (%s, %s side): JLCPCB's drawing would lie on our pads better %.2f mm away (%.0f %% of the worst pad, now %.0f)"
                       % (ref, code, cpl[ref]["side"], math.hypot(dx, dy), 100 * there, 100 * now))
        elif off > MIDDLE:
            bad.append("%s (%s, %s side): the middle of JLCPCB's pads, placed by the CPL, stands %.2f mm off the middle of ours" % (ref, code, cpl[ref]["side"], off))
        else:
            ok.append(ref)
    return bad, ok, none


# ---- what pad numbers cannot tell (from ECP5-white-rabbit's copy of this file, 2fe5597) ----
def marks(code):
    """The middles of the "+" and of the "-" in JLCPCB's drawing of a part, on its documentation layer (12), in mm from its origin (y down); None for one it has not."""
    try:
        lp, _ = FC.land_pattern(code)
    except RuntimeError:
        lp = None
    if not lp:
        return None, None
    ox, oy = lp["origin"]
    body = next(r["svg"].split("</style>", 1)[-1] for r in FC.svgs(code)[0] if isinstance(r.get("svg"), str) and 'c_partid="part_pad"' in r["svg"])
    level, upright = [], []
    for m in re.finditer(r"<(?:polyline|path)\b[^>]*>", body):
        a = FC._attrs(m.group(0))
        if a.get("layerid") != "12":
            continue
        q = [float(v) for v in re.findall(r"-?\d+\.?\d*", a.get("points") or a.get("d") or "")]
        xs, ys = [(v - ox) * FC.UNIT for v in q[0::2]], [(v - oy) * FC.UNIT for v in q[1::2]]
        if not xs or not ys:
            continue
        w, h, mid = max(xs) - min(xs), max(ys) - min(ys), ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
        if 0.2 < w < 2.2 and h < 0.4 * w:
            level.append(mid)
        elif 0.2 < h < 2.2 and w < 0.4 * h:
            upright.append(mid)
    plus = [p for p in level if any(math.dist(p, q) < 0.12 for q in upright)]
    minus = [p for p in level if p not in plus]
    return (plus[0] if len(plus) == 1 else None), (minus[0] if len(minus) == 1 else None)


def on_board(row, x, y, aux):
    """A point of JLCPCB's drawing, placed by one CPL row, in board mm (y down): as jlc_pads_on_board()."""
    return jlc_pads_on_board(dict(pads=[dict(number="", x=x, y=y)]), row, aux)[0][1:]


def copper(fp):
    return [p for p in fp["pads"] if p["type"] != "np_thru_hole" and any(l.endswith(".Cu") for l in p["layers"])]


def polarity(fitted, fps, cpl, aux):
    """Every two-pad part that has a direction: the "+" of JLCPCB's drawing, placed as the CPL says, over our "+" pad, and its "-" over the other. A part whose marks
    cannot be read fails until a person or an agent has looked and written what they saw into jlc_rotation.py. Returns (bad, [(ref, text)]).
    Our "+" is pad 1 of a capacitor (CP_*) and pad 2, the anode, of a diode or a lamp (D_*, LED_*), as in KiCad's own footprints."""
    import jlc_rotation
    bad, ok = [], []
    for ref, code in fitted:
        fp = fps[ref]
        pads = {p["number"]: FC.to_board(p["x"], p["y"], fp["at"], fp["layer"]) for p in copper(fp)}
        if len(pads) != 2:
            continue
        ours = "1" if fp["short"].startswith("CP_") else "2" if fp["short"].startswith(("D_", "LED_")) else None
        plus, minus = marks(code)
        if ours is None and ref[0] != "D" and not (plus or minus):
            continue                                                                            # no direction, by either library
        _, how, why = jlc_rotation.correction(fp["short"], code)
        if how == "symmetric":
            ok.append((ref, "either way round: " + why)); continue
        if ours is None:
            bad.append("%s (%s, %s): JLCPCB's drawing has a + or a -, our footprint no direction" % (ref, code, fp["short"])); continue
        if not plus and not minus:
            if code in jlc_rotation.JLC_ROTATION_BY_PART and how != "undrawn":
                ok.append((ref, "by eye: " + why)); continue
            bad.append("%s (%s, %s): it has a direction, and no + or - was found in JLCPCB's drawing: look at it and enter it in mfg/jlc_rotation.py" % (ref, code, fp["short"])); continue
        near = lambda p: min(pads, key=lambda n: math.dist(pads[n], on_board(cpl[ref], *p, aux)))                                                     # noqa: E731
        got = [near(plus) if plus else None, near(minus) if minus else None]
        if got[0] in (ours, None) and got[1] != ours:
            ok.append((ref, "JLCPCB's %s over our pad%s" % (" and ".join(s for s, g in zip(("+", "-"), got) if g), "s %s and %s" % tuple(got) if all(got) else " " + (got[0] or got[1]))))
        else:
            bad.append("%s (%s, %s): BACKWARDS: the + of JLCPCB's drawing, placed by the CPL, lies on our pad %s and its - on pad %s; our + is pad %s" % (ref, code, fp["short"], got[0], got[1], ours))
    return bad, ok


def blind(fitted, fps, cpl, aux, moved):
    """What these checks do not see of faults planted in this very CPL: every part that was moved, put back; every part 0.5 mm off; every part of three pads or more,
    and every two-pad part whose marks were read, turned round."""
    undrawn = set(simulate(fitted, fps, cpl, aux)[2])
    marked = {r for r, why in polarity(fitted, fps, cpl, aux)[1] if why.startswith("JLCPCB's")}
    back = {ref: dict(cpl[ref], X=cpl[ref]["X"] - sx, Y=cpl[ref]["Y"] - sy) for ref, _, sx, sy in moved}
    turn = {ref: dict(row, R=(row["R"] + 180) % 360) for ref, row in cpl.items()}
    out = []
    for what, wrong, check, refs in (("not moved", back, simulate, set(back)), ("0.5 mm off", {r: dict(row, X=row["X"] + 0.5) for r, row in cpl.items()}, simulate, {r for r, _ in fitted} - undrawn),
                                     ("turned round", turn, simulate, {r for r, _ in fitted if len(pad_spots(fps[r])) > 2} - undrawn), ("turned round", turn, polarity, marked)):
        seen = {b.split(" ")[0] for b in check([(r, c) for r, c in fitted if r in refs], fps, wrong, aux)[0]}
        out += ["the placement checks do not see %s %s" % (r, what) for r in sorted(refs - seen)]
    return out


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
