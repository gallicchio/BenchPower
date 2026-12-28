#!/usr/bin/env python3
"""Everything JLCPCB takes, in one folder, or nothing:  python3 mfg/make_release.py [--boards 5] [--assembled 2] [--refresh]

Writes mfg/release/:
    BenchPower_revA_gerbers.zip              gerbers and drill files, the impedance table, notes for the assembler
    BenchPower_revA_bom.csv                  one line per order code
    BenchPower_revA_cpl_jlcpcb_upload.csv    placements, turned and moved to the zero of JLCPCB's own drawing of each part
    BenchPower_revA_cpl_kicad_native.csv     KiCad's own numbers, for reference: do not upload
    FABRICATION_NOTES.txt                    the order form, row by row (mfg/order_form.py), and what to look at in the preview
    PLACEMENT_CHECKS.txt, CODE_CHECK.txt, FOOTPRINT_CHECK.txt, COST.md, BenchPower_revA_assembly.pdf

Stops, with the files written for a look, if: the board has no filled zones; DRC is not clean; a part has no order code; a code's record at
JLCPCB is not the part's value, maker's number or package; a part's land pattern wants a hole the board lacks; or JLCPCB's drawing, placed
as the list says, misses our pads; or the order notes do not follow JLCPCB's form row by row, or a remark is longer than its box
(tools/check_order_notes.py). The checks and the rotations are CostasLink-FMC's (mfg/release_checks.py, jlc_rotation.py,
footprint_check.py). Prices and stock come from JLCPCB's parts API, kept a day (tools/jlc_api.py); --refresh asks again.
"""
import collections, csv, datetime, json, math, os, re, shutil, subprocess, sys, zipfile
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen"), os.path.join(ROOT, "tools"), os.path.join(ROOT, "gen", "place")]
import board_info as BI, floorplan as FP, footprint_check as FC, jlc_api, jlc_rotation, kienv, order_form, release_checks as RC, stack   # noqa: E402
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
    return g


def pack(g, texts):
    """The zip: what gerbers() wrote, and these texts. -> the names in it"""
    for f, t in texts.items():
        open(os.path.join(g, f), "w").write(t)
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


# JLCPCB's fees as read off this board's own cart (2026-12-28: 5 boards of 200 x 150 mm, six layers, JLC06161H-7628, ENIG, 2 assembled on one side): $790.67 of goods, and
# cost() gives that. Compared with the ECP5-2ADC-2DAC's cart (2026-10-09, 158 x 119 mm, both sides): the stack-up fee is the same, so it does not grow with the board; the feeders
# are $132.33 on both, for 49 Extended codes there and 75 here, so that is a ceiling, reached at 49 or before; no fixture here, and no X-ray line (the assembly remark, which asks
# for one, is "Quote after review"). The second cart that night, with the cheaper INA226, had $0.45 for Confirm Parts Placement, where the first had $0.00. The components are the parts API's prices to the cent (jlc_api.order_qty), without a markup.
AREA = 20.0 * 15.0
FEES = dict(engineering=33.00, stackup=33.08, material=4.10, kelvin=18.66, hole=20.51, confirm=1.05, setup=25.75, stencil=8.27, labour=3.61, packaging=0.52, placement=0.45, depanel=2.32, bake=7.94)
# Duty, fee and tax: JLCPCB's page of the order submitted on 2026-12-28, eight boards of four projects in one batch: goods $3526.74, shipping $128.24, duty $1231.25, duty
# disbursement fee $30.78, sales tax $360.56. The fee is 2.5 % of the duty. Duty is 35 % and tax 10.25 % of one and the same $3518, which is $9 less than the goods; why is not
# known, and the 10.25 % is worked out from that, not read. Shipping for this board alone was never quoted: SHIP is an estimate, and has to be less than the $128 of all eight.
BY_AREA = dict(board=20.70, ENIG=20.30)
FEEDER, FEEDERS_MOST, PAD, SMT_BOARD, JOINT, DUTY, DUTY_FEE, TAX, SHIP = 2.7006, 132.33, 0.001618, 1.62, 0.01425, 0.35, 0.025, 0.1025, (60, 100)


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
        ("PCB: stack-up, TG155, 0.2 mm holes and the 4-wire test they bring", FEES["stackup"] + FEES["material"] + FEES["hole"] + FEES["kelvin"]),
        ("PCB: confirm production file", FEES["confirm"]),
        ("PCBA: setup and stencil, Standard, one side", FEES["setup"] + FEES["stencil"]),
        ("PCBA: components, %d codes for %d boards with JLCPCB's minimum quantities" % (len(rows), assembled), comp),
        ("PCBA: feeders, %d Extended codes" % ext, min(ext * FEEDER, FEEDERS_MOST)),
        ("PCBA: %d SMD pads a board" % smd, (smd * PAD + SMT_BOARD) * assembled),
        ("PCBA: %d through-hole joints a board, labour" % tht, tht * JOINT * assembled + FEES["labour"]),
        ("PCBA: packaging, confirming the placement, depanel, baking (what the assembly remark costs, JLCPCB says after its review)", FEES["packaging"] + FEES["placement"] + FEES["depanel"] + FEES["bake"])]
    goods = sum(v for _, v in L)
    L += [("US duty, 35 % (collected by JLCPCB)", goods * DUTY), ("the fee for paying the duty, 2.5 % of it", goods * DUTY * DUTY_FEE), ("sales tax, 10.25 %", goods * TAX), ("shipping, $%d to $%d for 2.6 kg, the weight in the cart (estimate)" % SHIP, sum(SHIP) / 2)]
    total = sum(v for _, v in L)
    asked = sorted(d[9] for d in detail if d[9])
    ASKED[:] = [asked[0][:16].replace("T", " ")]
    M = ["# What an order costs", "", "%d boards, %d assembled. The fees are read off this board's cart of 2026-12-28 (`mfg/make_release.py`), the components are" % (boards, assembled),
         "JLCPCB's prices asked %s to %s." % (asked[0][:16], asked[-1][:16]), "", "| | USD |", "|---|---:|"] + ["| %s | %.2f |" % x for x in L] + ["| **delivered** | **%.0f** |" % total, "",
         "Goods $%.0f before duty and shipping; $%.0f for each assembled board, the bare ones included." % (goods, total / assembled), "",
         "| costliest codes | part | value | per board | bought | unit | line | library | stock |", "|---|---|---|---:|---:|---:|---:|---|---:|"]
    M += ["| %s | %s | %s | %d | %d | %.3f | %.2f | %s | %d |" % (d[1], d[2], d[3], d[4], d[5], d[6], d[0], d[7], d[8]) for d in detail[:30]]
    M += ["", "Thin stock:" if short else "Every code has at least three times the need in stock."] + ["- " + s for s in short]
    open(os.path.join(OUT, "COST.md"), "w").write("\n".join(M) + "\n")
    return total, goods, ext, short


def pair_copper():
    """{(layer, width, is it a USB pair's): mm of track}, from the board file."""
    r = subprocess.run(kienv.python() + ["-c", """
import pcbnew, sys, json, re
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; out = {}
for t in b.GetTracks():
    if t.GetClass() == 'PCB_TRACK':
        k = '%s|%.4f|%d' % (t.GetLayerName(), mm(t.GetWidth()), bool(re.search(r'_D[PM]$', t.GetNetname())))
        out[k] = out.get(k, 0) + mm(t.GetLength())
print('JSON' + json.dumps(out))""", BI.PCB], capture_output=True, text=True)
    d = json.loads(next(x for x in r.stdout.splitlines() if x.startswith("JSON"))[4:])
    return {(k.split("|")[0], float(k.split("|")[1]), k.endswith("|1")): v for k, v in d.items()}


def order(B, rows, boards, assembled, placed, over):
    """What the order form's rows are made from: mfg/order_form.py."""
    of = lambda code: sorted(next((rs for k, rs in rows.items() if k[2] == code), []), key=KEY)                 # noqa: E731
    holes = [FC_drill(p) for f in B["fps"] for p in f["pads"] if p["type"] == "thru_hole" and p["drill"] is not None]
    b = dict(name=BI.NAME, rev=BI.REV, tag=TAG, w=FP.W, h=FP.H, boards=boards, assembled=assembled, placed=len(placed), lines=len(rows), stack=stack.NAME, thick=sum(t for _, _, t in stack.LAYERS), finish=stack.FINISH, pair=stack.PAIR,
             fine=VIAS, vias=" and ".join("%g/%g" % x for x in sorted({(v[2], v[3]) for v in B["vias"]})), holed=HOLED, open_from=min(h for h in holes if h > 0.3), over=over,
             # Parts whose rotation nothing here can compare with a drawing of JLCPCB's, or rests on one reading of it (second review, 2026-12-24): the assembler is told in words
             balls=of("C2872261"), coils=of("C42411119"), fets=of("C315567"), monitors=of("C49851"), shells=of("C165948"), codes={k[2]: rs for k, rs in rows.items()})
    assert b["balls"] and b["coils"] and b["fets"] and b["monitors"], "a part that the remark or the notes name is no longer on the board"
    return b


def notes(b, short, total, goods, unchecked, moved):
    N = ["%s rev %s: THE ORDER AT JLCPCB (written %s)" % (BI.NAME, BI.REV, datetime.date.today().isoformat()), ""] + order_form.rows(b)
    N += ["3. The parts page must find all %d lines, confirmed and in stock. Thin at %s, when the stock was last asked: %s." % (b["lines"], ASKED[0], "; ".join(short) or "none")] + order_form.monitors(b) + [
          "4. The page Component Placements: look first at %s: the leads on their pads (JLCPCB draws them from another zero, and the list is moved there)." % " ".join(b["fets"]),
          "   Then %s, and %s: their rotation is the one thing no check here could compare with a drawing. Then the" % (" ".join(b["balls"]), " ".join(b["coils"])),
          "   %d kinds in PLACEMENT_CHECKS.txt that no earlier preview has shown. %d parts were moved to JLCPCB's own zero and should sit on their pads." % (len(unchecked), len(moved)),
          "5. The price should be near $%.0f for the goods, $%.0f delivered (COST.md); a cart far from that means that a row above is set differently." % (goods, total),
          "6. When the production file comes, before confirming it: the %d holes under the chips that the PCB remark names are among the filled ones; no rail or tab stands at a connector." % (
              sum(n for rs in b["holed"].values() for _, n in rs))]
    text = "\n".join(N) + "\n"
    open(os.path.join(OUT, "FABRICATION_NOTES.txt"), "w").write(text)
    return order_form.check(text, b["zip"], b["codes"])


VIAS, HOLED, ASKED = [], {}, []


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
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    pos = os.path.join(ROOT, "build", "pos.csv")
    with ThreadPoolExecutor(4) as pool:                                                 # each reads the board file and nothing of the others'
        drc = pool.submit(subprocess.run, [sys.executable, os.path.join(ROOT, "tools", "drc.py"), BI.PCB, "--parity", "--strict"], capture_output=True)
        plots, over, copper = pool.submit(gerbers), pool.submit(overhang, B), pool.submit(pair_copper)
        spots = pool.submit(kienv.run_cli, ["pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "both", "--use-drill-file-origin", "-o", pos, BI.PCB])
        pdf = pool.submit(kienv.run_cli, ["pcb", "export", "pdf", "-o", os.path.join(OUT, TAG + "_assembly.pdf"), "--layers", "F.Fab,F.Silkscreen,Edge.Cuts", "--mode-single", "--exclude-value", BI.PCB])
        spots.result(); pdf.result()
        plots, over, copper = plots.result(), over.result(), copper.result()
    if drc.result().returncode:
        fail.append("DRC is not clean (tools/drc.py --parity --strict)")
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
    miss, hit, undrawn = RC.simulate(coded, fps, placed, B["aux"])
    back, ways = RC.polarity(coded, fps, placed, B["aux"])
    fail += miss + back + RC.blind(coded, fps, placed, B["aux"], moved)
    L = ["%s rev %s: what to look at in JLCPCB's placement preview" % (BI.NAME, BI.REV), "", "No earlier board's preview has shown these. Pin 1, or the polarity mark, should be where our silkscreen has it.", ""]
    for (fp, code), refs in unchecked.items():
        corr, conf, why = jlc_rotation.correction(fp, code)
        pred, pwhy = preds.get((code, fp), (None, ""))
        L += ["%-52s %-10s %3d: %s" % (fp, code, len(refs), " ".join(refs[:10]) + (" ..." if len(refs) > 10 else "")), "      turned %s: %s" % ((corr, why[:140]) if conf != "none" else (pred, pwhy) if pred is not None else (0, "as KiCad has it; " + pwhy))]
        if conf == "none" and pred is None and len(RC.pad_spots(fps[refs[0]])) > 2 and fp not in jlc_rotation.ROTATION_NA:
            fail.append("no rotation for %s %s (%s): read it off JLCPCB's drawing into mfg/jlc_rotation.py" % (code, fp, " ".join(refs[:4])))
    L += ["", "Moved to the zero of JLCPCB's drawing (x right, y up, mm):"] + ["  %-7s %-10s %+.3f %+.3f" % m for m in moved] + ["", "%d of %d parts: JLCPCB's drawing, placed by the list, lies on our pads, number for number (two-pad parts: place for place)." % (len(hit), len(coded))]
    L += ["%d parts with two pads and a direction: + and - of JLCPCB's drawing over ours, or read by eye." % len(ways)]
    L += ["Misses: " + x for x in miss + back] + ["JLCPCB publishes no drawing of %d, so look at them: %s" % (len(undrawn), " ".join(undrawn))]
    open(os.path.join(OUT, "PLACEMENT_CHECKS.txt"), "w").write("\n".join(L) + "\n")
    joints = [0, 0]
    for r in fitted:
        for p in fps[r]["pads"] if r in fps else []:
            joints[0] += p["type"] == "smd" and any(l.endswith("Paste") or l == "*.Paste" for l in p["layers"]); joints[1] += p["type"] == "thru_hole" and p["drill"] is not None and FC_drill(p) > 0.5
    total, goods, ext, short = cost(rows, P, boards, assembled, refresh, joints)
    b = order(B, rows, boards, assembled, placed, over)
    table, bad = order_form.impedance(b, copper)
    fail += bad
    b["zip"] = pack(plots, {"IMPEDANCE_TABLE.txt": table, "ASSEMBLY_NOTES.txt": order_form.assembly(b)})
    fail += notes(b, short, total, goods, unchecked, moved)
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
