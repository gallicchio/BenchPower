#!/usr/bin/env python3
"""Everything JLCPCB takes, in one folder, or nothing:  python3 mfg/make_release.py [--boards 5] [--assembled 2] [--refresh]

Writes mfg/release/:
    BenchPower_revA_gerbers.zip              gerbers and drill files
    BenchPower_revA_bom.csv                  one line per order code
    BenchPower_revA_cpl_jlcpcb_upload.csv    placements, turned and moved to the zero of JLCPCB's own drawing of each part
    BenchPower_revA_cpl_kicad_native.csv     KiCad's own numbers, for reference: do not upload
    FABRICATION_NOTES.txt                    the order form, field by field, and what to look at in the preview
    PLACEMENT_CHECKS.txt, CODE_CHECK.txt, FOOTPRINT_CHECK.txt, COST.md, BenchPower_revA_assembly.pdf

Stops, with the files written for a look, if: the board has no filled zones; DRC is not clean; a part has no order code; a code's record at
JLCPCB is not the part's value, maker's number or package; a part's land pattern wants a hole the board lacks; or JLCPCB's drawing, placed
as the list says, misses our pads. The checks and the rotations are CostasLink-FMC's (mfg/release_checks.py, jlc_rotation.py,
footprint_check.py). Prices and stock come from JLCPCB's parts API, kept a day (tools/jlc_api.py); --refresh asks again.
"""
import collections, csv, datetime, json, math, os, re, shutil, subprocess, sys, zipfile
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "tools"), os.path.join(ROOT, "gen", "place")]
import board_info as BI, floorplan as FP, footprint_check as FC, jlc_api, jlc_rotation, kienv, release_checks as RC, stack   # noqa: E402
OUT, TAG = BI.RELEASE, "%s_rev%s" % (BI.NAME, BI.REV)
LAYERS = ",".join(stack.COPPER) + ",F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"
KEY = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))                                     # noqa: E731


def parts():
    """ref -> value, code, maker's number, from the model and the passives' chosen codes."""
    import blocks, model
    chosen = json.load(open(os.path.join(ROOT, "gen", "passives.json")))
    out = {}
    for ref, i in blocks.build(model.Circuit("x")).parts.items():
        t = i.type
        p = chosen.get("%s %s %s" % (t.prefix, t.value, t.footprint), {})
        out[ref] = dict(value=t.value, lcsc=t.lcsc or p.get("lcsc", ""), mpn=(t.mpn if t.lcsc else p.get("mpn", "")), dnp=getattr(i, "dnp", False))
    return out


def gerbers():
    g = os.path.join(ROOT, "build", "gerbers")
    shutil.rmtree(g, ignore_errors=True); os.makedirs(g)
    kienv.run_cli(["pcb", "export", "gerbers", "--layers", LAYERS, "--no-protel-ext", "--subtract-soldermask", "--use-drill-file-origin", "-o", g + "/", BI.PCB])
    kienv.run_cli(["pcb", "export", "drill", "--format", "excellon", "--excellon-separate-th", "--drill-origin", "plot", "--excellon-units", "mm", "-o", g + "/", BI.PCB])
    names = sorted(os.listdir(g))
    with zipfile.ZipFile(os.path.join(OUT, TAG + "_gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for f in names:
            i = zipfile.ZipInfo(f, (2026, 1, 1, 0, 0, 0)); i.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(i, open(os.path.join(g, f), "rb").read())
    return names


def job_file(d):
    """What is wrong with the Gerber job file: its stack-up, finish and revision against gen/stack.py's."""
    got = [round(q["Thickness"], 4) for q in d["MaterialStackup"] if q["Type"] in ("Copper", "Dielectric")]
    g = d["GeneralSpecs"]
    has, want = (got, g["Finish"], g["ProjectId"]["Revision"]), ([t for _, _, t in stack.LAYERS], stack.FINISH, BI.REV)
    return [] if has == want else ["the Gerber job file says stack-up %s, finish %s, revision %s; the design %s, %s, %s" % (*has, *want)]


def job_check():
    d = json.load(open(os.path.join(ROOT, "build", "gerbers", BI.NAME + "-job.gbrjob"), encoding="utf-8"))
    bad = job_file(d)
    wrong = json.loads(json.dumps(d))                                                    # the planted fault: KiCad's own default for one layer
    next(q for q in wrong["MaterialStackup"] if q["Type"] == "Dielectric")["Thickness"] = 0.274
    return bad + ([] if job_file(wrong) else ["the job file's check does not see a wrong dielectric"])


def lands_with_holes(B):
    """The holes that a part's own footprint has under its heat pad: no lead goes into them, and they must be filled like the vias."""
    out = collections.defaultdict(list)
    for f in B["fps"]:
        k = [FC_drill(p) for p in f["pads"] if p["type"] == "thru_hole" and p["drill"] is not None and FC_drill(p) <= 0.3]
        if k:
            out[f["short"], tuple(sorted(set(k)))].append((f["ref"], len(k)))
    return out


def overhang(B):
    """Parts whose body, by its fabrication drawing, passes the board's edge: ref -> (edge, mm)."""
    r = subprocess.run(kienv.python() + ["-c", """
import pcbnew, sys, json
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; e = b.GetBoardEdgesBoundingBox(); out = {}
for f in b.GetFootprints():
    bb = None
    for g in f.GraphicalItems():
        if g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and g.GetClass() == 'PCB_SHAPE':
            q = g.GetBoundingBox(); bb = q if bb is None else (bb.Merge(q), bb)[1]
    if bb:
        for n, d in (('top', e.GetTop() - bb.GetTop()), ('bottom', bb.GetBottom() - e.GetBottom()), ('left', e.GetLeft() - bb.GetLeft()), ('right', bb.GetRight() - e.GetRight())):
            if mm(d) > 0.2: out[f.GetReference()] = [n, round(mm(d), 2)]
print('JSON' + json.dumps(out))""", BI.PCB], capture_output=True, text=True)
    return json.loads(next(x for x in r.stdout.splitlines() if x.startswith("JSON"))[4:])


# JLCPCB's fees as read off the ECP5-2ADC-2DAC board's cart (2026-10-09: 5 boards of 158 x 119 mm, six layers, JLC06161H-7628, ENIG, 2 assembled, the
# same service as here); a line that grows with the board is scaled by area. The guide (ai-pcb-design, manufacturing) has the cart itemised.
AREA = 15.8 * 11.9
FEES = dict(engineering=33.00, confirm=1.05, setup=51.50, stencil=16.54, labour=3.61, fixture=16.54, packaging=0.63, depanel=2.32)
BY_AREA = dict(board=13.20, ENIG=19.00, stackup=33.08)
MARKUP, FEEDER, PAD, SMT_BOARD, JOINT, XRAY, DUTY, SHIP = 1.0066, 2.70, 0.0017, 1.49, 0.0157, 1.65, 0.35, (45, 70)


def cost(rows, P, boards, assembled, refresh, joints):
    comp, ext, detail, short = 0.0, 0, [], []
    for (value, fp, code), refs in rows.items():
        part, ts = jlc_api.by_code(code, refresh=refresh)
        if not part:
            short.append("%s %s: not found" % (code, value)); continue
        need = len(refs) * assembled
        buy = jlc_api.order_qty(part, need)
        unit = jlc_api.unit_price(part, buy)
        lib, stock = jlc_api.library_type(part), int(part.get("stockCount") or 0)
        comp += buy * unit; ext += lib == "Extended"
        if stock < max(buy, 3 * need):
            short.append("%s %s (%s): %d in stock, %d to buy" % (code, part.get("componentModelEn"), ",".join(refs[:3]), stock, buy))
        detail.append((buy * unit, code, part.get("componentModelEn") or "", value, len(refs), buy, unit, lib, stock, ts))
    detail.sort(reverse=True)
    k = FP.W * FP.H / 100 / AREA * boards / 5
    smd, tht = joints
    L = [("PCB: engineering, six layers", FEES["engineering"])] + [("PCB: %s, %.0f x %.0f mm, %d boards" % (n, FP.W, FP.H, boards), v * k) for n, v in BY_AREA.items()] + [
        ("PCB: confirm production file", FEES["confirm"]),
        ("PCBA: setup and stencil, Standard, one side", FEES["setup"] + FEES["stencil"]),
        ("PCBA: components, %d codes for %d boards with JLCPCB's minimum quantities" % (len(rows), assembled), comp * MARKUP),
        ("PCBA: feeders, %d Extended codes" % ext, ext * FEEDER),
        ("PCBA: %d SMD pads a board" % smd, (smd * PAD + SMT_BOARD) * assembled),
        ("PCBA: %d through-hole joints a board, labour, fixture" % tht, tht * JOINT * assembled + FEES["labour"] + FEES["fixture"]),
        ("PCBA: X-ray, packaging, depanel", XRAY * assembled + FEES["packaging"] + FEES["depanel"])]
    goods = sum(v for _, v in L)
    L += [("US duty, 35 % (collected by JLCPCB)", goods * DUTY), ("shipping, $%d to $%d for about 1 kg (estimate)" % SHIP, sum(SHIP) / 2)]
    total = sum(v for _, v in L)
    asked = sorted(d[9] for d in detail if d[9])
    M = ["# What an order costs", "", "%d boards, %d assembled. An estimate: the fees are another board's cart (`mfg/make_release.py` says which), the components are" % (boards, assembled),
         "JLCPCB's prices asked %s to %s." % (asked[0][:16], asked[-1][:16]), "", "| | USD |", "|---|---:|"] + ["| %s | %.2f |" % x for x in L] + ["| **delivered** | **%.0f** |" % total, "",
         "Goods $%.0f before duty and shipping; $%.0f for each assembled board, the bare ones included." % (goods, total / assembled), "",
         "| costliest codes | part | value | per board | bought | unit | line | library | stock |", "|---|---|---|---:|---:|---:|---:|---|---:|"]
    M += ["| %s | %s | %s | %d | %d | %.3f | %.2f | %s | %d |" % (d[1], d[2], d[3], d[4], d[5], d[6], d[0], d[7], d[8]) for d in detail[:30]]
    M += ["", "Thin stock:" if short else "Every code has at least three times the need in stock."] + ["- " + s for s in short]
    open(os.path.join(OUT, "COST.md"), "w").write("\n".join(M) + "\n")
    return total, goods, ext, short


def notes(names, boards, assembled, rows, P, total, goods, ext, short, over, unchecked, moved):
    sides = collections.Counter(e for e, _ in over.values())
    most = {e: max(d for f, d in over.values() if f == e) for e in sides}
    # Parts whose rotation nothing here can compare with a drawing of JLCPCB's, or rests on one reading of it (second review, 2026-12-24): the assembler is told in words
    marked = [(c, what) for c, what in (("C2872261", "TS5USBC402YFPR, 12 balls: ball A1 at the silkscreen dot; please X-ray these"),
                                         ("C42411119", "AOTA-B201610S3R3-101-T: the part's white dot at the silkscreen dot")) if any(k[2] == c for k in rows)]
    assert len(marked) == 2, "a part that the remark names is no longer on the board"
    turned = " ".join("%s (%s)." % (" ".join(sorted(next(rs for k, rs in rows.items() if k[2] == c), key=lambda r: int(r[1:]))), what) for c, what in marked)
    form = [("PCB", [("Base Material", "FR-4", ""), ("Layers", "6 (High Precision PCB)", ">>"), ("Dimensions", "%.0f x %.0f mm" % (FP.W, FP.H), ""), ("PCB Qty", str(boards), ""),
                     ("Product Type", "Industrial/Consumer electronics", "")]),
            ("PCB Specifications", [("Different Design", "1", ""), ("Delivery Format", "Single PCB", ""), ("PCB Thickness", "1.6 mm", ""), ("PCB Color", "Green", ""), ("Silkscreen", "White", ""),
                                    ("Material Type", "the default (TG135 or TG155)", ""), ("Surface Finish", "ENIG, 1 U\"   (NOT the default OSP)", ">>")]),
            ("High-spec Options", [("Outer Copper Weight", "1 oz", ""), ("Inner Copper Weight", "0.5 oz", ""), ("Specify Stackup", "Yes: JLC06161H-7628   (NOT 'No requirement'); to its reminder that it is 1.55 mm thick: Yes", ">>"),
                                   ("Impedance Control", "+-10%   (90 ohm pairs, 0.22 mm wide and 0.15 apart, top layer over layer 2; if it adds more than $20: No requirement)", ">>"), ("Via Covering", "Epoxy Filled & Capped   (NOT Plugged or Tented: vias stand in pads; free on six layers)", ">>"),
                                   ("Min via hole size/diameter", "0.2 mm/(0.3/0.35 mm)" if any(d < 0.25 for d in VIAS) else "0.25 mm/(0.35/0.4 mm)", ">>"), ("Board Outline Tolerance", "the default, +-0.2 mm", ""), ("Confirm Production file", "Yes", ">>"),
                                   ("Mark on PCB", "Remove Mark", ">>"), ("Electrical Test", "Flying Probe Fully Test", ""), ("Gold Fingers, Castellated, Press-Fit, Edge Plating, Blind Slots, UL, Backdrill", "No", "")]),
            ("PCB Assembly", [("PCBA Type", "Standard   (NOT Economic: this stack-up is not made there)", ">>"), ("Assembly Side", "Top Side", ""), ("PCBA Qty", str(assembled) + "   (NOT all)", ">>"), ("Edge Rails/Fiducials", "Added by JLCPCB", ""),
                              ("Confirm Parts Placement", "Yes", ">>"), ("Bake Components, Conformal Coating, Function test", "No", ""), ("Depanel boards & edge rail before delivery", "Yes", ">>"),
                              ("Assembly remark", "Connectors overhang the board's edges by up to %.1f mm (%s). Please keep the rails and the tabs clear of them. %s" % (max(most.values(), default=0), ", ".join("%s %.1f mm" % x for x in sorted(most.items())), turned), ">>")])]
    N = ["%s rev %s: ORDERING FROM JLCPCB (written %s)" % (BI.NAME, BI.REV, datetime.date.today().isoformat()), "", "Lines marked >> are not the form's default.", "",
         "1. Upload %s_gerbers.zip (%d files)." % (TAG, len(names)), "2. Set the form:", ""]
    for head, fields in form:
        N += ["   " + head] + ["   %-2s %-34s %s" % (m, f, v) for f, v, m in fields] + [""]
    N += ["3. Upload %s_bom.csv (%d lines) and %s_cpl_jlcpcb_upload.csv (%d placements). Not the kicad_native one." % (TAG, len(rows), TAG, sum(map(len, rows.values()))),
          "4. In the parts list every line should be found and in stock. Thin: " + ("; ".join(short) or "none") + ".",
          "5. In 'Confirm parts placement', look at the %d kinds in PLACEMENT_CHECKS.txt that no earlier preview has shown; %d parts were moved to JLCPCB's own zero and should sit on their pads." % (len(unchecked), len(moved)),
          "   Look first at the parts that the assembly remark names: their rotation is the one thing no check here could compare with a drawing.",
          "6. The price should be near $%.0f for the goods, $%.0f delivered (COST.md); a cart far from that means a field above is set differently." % (goods, total), ""]
    N[-1:-1] = ["7. Every hole of %s mm is to be epoxy-filled and capped flat. %d of them are drilled as COMPONENT holes in the drill file, because a chip's footprint brings them, and" % (
        " and ".join("%g" % d for d in sorted({d for (_, ds) in HOLED for d in ds})), sum(n for rs in HOLED.values() for _, n in rs)),
        "   no lead goes into them: " + "; ".join("%d each under %s (%s, %s mm)" % (rs[0][1], " ".join(r for r, _ in rs), fp, "/".join("%g" % d for d in ds)) for (fp, ds), rs in HOLED.items()) + ".",
        "   Put that in the PCB remark, and look for it in the production file before confirming. Connectors' holes, 0.6 mm and more, stay open."]
    open(os.path.join(OUT, "FABRICATION_NOTES.txt"), "w").write("\n".join(N) + "\n")


VIAS, HOLED = [], {}


def main():
    a = sys.argv[1:]
    boards, assembled = (int(a[a.index(k) + 1]) if k in a else d for k, d in (("--boards", 5), ("--assembled", 2)))
    refresh = "--refresh" in a
    fail = []
    B = FC.read_board_full(BI.PCB)
    if not B["filled"]:
        sys.exit("FAILED: the board has no filled zones")
    VIAS.extend(sorted({v[3] for v in B["vias"]}))
    HOLED.update(lands_with_holes(B))
    if subprocess.run([sys.executable, os.path.join(ROOT, "tools", "drc.py"), BI.PCB, "--parity", "--strict"], capture_output=True).returncode:
        fail.append("DRC is not clean (tools/drc.py --parity --strict)")
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    names = gerbers()
    fail += job_check()
    P, fps = parts(), {f["ref"]: f for f in B["fps"]}
    fitted = [r for r in sorted(P, key=KEY) if not P[r]["dnp"]]
    lost = [r for r in fitted if r not in fps]
    if lost or not fitted:
        fail.append("not on the board: " + " ".join(lost[:20]))
    none = [r for r in fitted if not P[r]["lcsc"]]
    if none:
        fail.append("no order code: " + " ".join(none[:20]))
    by = collections.OrderedDict()                                                      # one line a code, whatever names its parts go by
    for r in fitted:
        by.setdefault(P[r]["lcsc"], []).append(r)
    rows = collections.OrderedDict((("/".join(dict.fromkeys(P[r]["value"] for r in rs)), fps[rs[0]]["short"], c), rs) for c, rs in by.items() if c)
    bom = os.path.join(OUT, TAG + "_bom.csv")
    with open(bom, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["Comment", "Designator", "Footprint", "JLCPCB Part #"])
        w.writerows([v, ",".join(rs), fp, c] for (v, fp, c), rs in rows.items())
    RC.BOARDS = assembled
    bad, low, lines = RC.code_check([(P[rs[0]]["value"], fp, c, rs) for (v, fp, c), rs in rows.items()], P)
    fail += bad
    open(os.path.join(OUT, "CODE_CHECK.txt"), "w").write("\n".join(lines + ["", "problems:"] + (bad or ["none"])) + "\n")
    _, text = FC.report(bom, pcb=BI.PCB, bom_label=os.path.relpath(bom, ROOT))
    open(os.path.join(OUT, "FOOTPRINT_CHECK.txt"), "w").write("\n".join(text) + "\n")
    fail += [x.strip() for x in text if x.startswith("       HOLE")]
    coded = [(r, P[r]["lcsc"]) for r in fitted if P[r]["lcsc"] and r in fps]
    preds = RC.predictions(coded, fps, FC.FITS)
    pos = os.path.join(ROOT, "build", "pos.csv")
    kienv.run_cli(["pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin", "-o", pos, BI.PCB])
    unchecked, moved, placed = collections.OrderedDict(), [], {}
    with open(os.path.join(OUT, TAG + "_cpl_jlcpcb_upload.csv"), "w", newline="") as f1, open(os.path.join(OUT, TAG + "_cpl_kicad_native.csv"), "w", newline="") as f2:
        w1, w2 = csv.writer(f1), csv.writer(f2)
        for w in (w1, w2):
            w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in sorted(csv.DictReader(open(pos)), key=lambda r: KEY(r["Ref"])):
            ref = r["Ref"]
            if ref not in P or P[ref]["dnp"]:
                continue
            side, code, fp = r["Side"].lower(), P[ref]["lcsc"], fps[ref]
            sx, sy = RC.datum_shift(fp, FC.FITS.get((code, side == "bottom", fp["short"])))
            if sx or sy:
                moved.append((ref, code, sx, -sy))
            rot = jlc_rotation.cpl_rotation(float(r["Rot"]), side, fp["short"], code, predicted=preds.get((code, fp["short"]), (None, ""))[0])
            X, Y = float(r["PosX"]) + sx, float(r["PosY"]) - sy
            placed[ref] = dict(X=X, Y=Y, side=side, R=rot)
            w1.writerow([ref, "%.4fmm" % X, "%.4fmm" % Y, side.capitalize(), "%g" % rot]); w2.writerow([ref, r["PosX"] + "mm", r["PosY"] + "mm", side.capitalize(), r["Rot"]])
            if not jlc_rotation.checked(fp["short"], code):
                unchecked.setdefault((fp["short"], code), []).append(ref)
    if set(placed) != set(fitted):
        fail.append("not placed: " + " ".join(sorted(set(fitted) - set(placed))[:20]))
    miss, hit = RC.simulate(coded, fps, FC.FITS, placed, B["aux"])
    fail += miss
    L = ["%s rev %s: what to look at in JLCPCB's placement preview" % (BI.NAME, BI.REV), "", "No earlier board's preview has shown these. Pin 1, or the polarity mark, should be where our silkscreen has it.", ""]
    for (fp, code), refs in unchecked.items():
        corr, conf, why = jlc_rotation.correction(fp, code)
        pred, pwhy = preds.get((code, fp), (None, ""))
        L += ["%-52s %-10s %3d: %s" % (fp, code, len(refs), " ".join(refs[:10]) + (" ..." if len(refs) > 10 else "")), "      turned %s: %s" % ((corr, why[:140]) if conf != "none" else (pred, pwhy) if pred is not None else (0, "as KiCad has it; " + pwhy))]
        if conf == "none" and pred is None and len(RC.pad_spots(fps[refs[0]])) > 2 and fp not in jlc_rotation.ROTATION_NA:
            fail.append("no rotation for %s %s (%s): read it off JLCPCB's drawing into mfg/jlc_rotation.py" % (code, fp, " ".join(refs[:4])))
    L += ["", "Moved to the zero of JLCPCB's drawing (x right, y up, mm):"] + ["  %-7s %-10s %+.3f %+.3f" % m for m in moved] + ["", "%d parts: JLCPCB's drawing, placed by the list, lands on our pads by number." % len(hit)]
    open(os.path.join(OUT, "PLACEMENT_CHECKS.txt"), "w").write("\n".join(L) + "\n")
    joints = [0, 0]
    for r in fitted:
        for p in fps[r]["pads"] if r in fps else []:
            joints[0] += p["type"] == "smd" and any(l.endswith("Paste") or l == "*.Paste" for l in p["layers"]); joints[1] += p["type"] == "thru_hole" and p["drill"] is not None and FC_drill(p) > 0.5
    total, goods, ext, short = cost(rows, P, boards, assembled, refresh, joints)
    over = overhang(B)
    notes(names, boards, assembled, rows, P, total, goods, ext, short, over, unchecked, moved)
    kienv.run_cli(["pcb", "export", "pdf", "-o", os.path.join(OUT, TAG + "_assembly.pdf"), "--layers", "F.Fab,F.Silkscreen,Edge.Cuts", "--mode-single", "--exclude-value", BI.PCB])
    FC._cache_save(); jlc_api.flush()
    print("release: %d parts, %d codes (%d Extended), %d placements, %d parts land on their pads, %d moved, %d kinds to look at; $%.0f of goods, $%.0f delivered" % (len(fitted), len(rows), ext, len(placed), len(hit), len(moved), len(unchecked), goods, total))
    for x in short:
        print("   thin: " + x)
    for x in fail:
        print("   FAIL: " + x)
    return 1 if fail else 0


def FC_drill(p):
    d = p["drill"]
    return max(d) if isinstance(d, (tuple, list)) else float(d or 0)


if __name__ == "__main__":
    sys.exit(main())
