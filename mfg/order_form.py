"""What to select at JLCPCB, row by row in the form's own order, and the two texts that go into the Gerber zip. mfg/make_release.py calls it.

tools/check_order_notes.py, a copy of ai-pcb-design's tools/order_form/, holds the form's order and the 200 characters that a remark's box takes; check() here
runs it over the finished text, and the release stops on any fault. Jason, 2026-12-24: "If it goes line by line, saying what should be selected, I'm less likely
to mess it up." Until then the Assembly remark had 371 characters: the box would have cut off all that it says about the parts' rotation.
"""
import contextlib, io, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import check_order_notes as CON                                                                                # noqa: E402


def remarks(b):
    """(PCB Remark, Assembly remark). Each says only what the form has no field for and somebody at JLCPCB must act on."""
    under = {n for rs in b["holed"].values() for _, n in rs}
    assert len(under) == 1, "the chips' heat pads have different numbers of holes: the PCB remark must say so"
    chips = sorted((r for rs in b["holed"].values() for r, _ in rs), key=lambda r: int(r[1:]))
    fine = " and ".join("%g" % d for d in b["fine"])
    pcb = "Fill and cap ALL plated holes of %s mm, also the %d listed as component holes: %d under each of %s. Holes of %g mm and more stay open." % (
        fine, len(chips) * min(under), min(under), " ".join(chips), b["open_from"])
    asm = "Ball A1 at silk dot, X-ray: %s. White dot at silk dot: %s. Solder USB-C shell legs. Connectors overhang to %.1f mm: no rail or tab there." % (
        " ".join(b["balls"]), " ".join(b["coils"]), max(d for _, d in b["over"].values()))
    return pcb, asm


# What takes up water from the air and bursts in the oven, by order code: moisture level 3 and up. The maker of the status lights wants the roll dried at 70 to 75 C for a day
# before it is placed, and soldered within 24 hours (their sheet, 2.2 and 2.3). The notes said "Bake Components: No" until 2026-12-26: nobody had looked the level up.
MOIST = {"C52917434": ("WS2812B-2020, the status lights", "5a")}


def bake(b):
    wet = [(MOIST[c], len(rs)) for c, rs in sorted(b["codes"].items()) if c in MOIST]
    return ("Bake Components", "Yes" if wet else "No", "No" if wet else None, "about $8: %s are moisture level %s. Their maker asks for a day at 70 C first" % (
        " and ".join("%d %s" % (n, w[0]) for w, n in wet), "/".join(w[1] for w, _ in wet)) if wet else "")


def form(b):
    """[(section, [(field, value, the form's default or None where ours is the default, why)])]"""
    no = lambda *f: [(x, "No", None, "") for x in f]                                                            # noqa: E731
    pcb, asm = remarks(b)
    paste = lambda t: "%d of %d characters: paste what stands between the quotes" % (len(t), CON.LIMIT)         # noqa: E731
    return [
        ("PCB", [
            ("Base Material", "FR-4", None, ""),
            ("Layers", "6", "2", "in the row High Precision PCB"),
            ("Dimensions", "%.0f x %.0f mm" % (b["w"], b["h"]), None, "the form reads it from the Gerbers, and shows %.0f x %.0f with the two rails that JLCPCB adds: leave that" % (b["w"], b["h"] + 10)),
            ("PCB Qty", "%d" % b["boards"], None, ""),
            ("Product Type", "Industrial/Consumer electronics", None, "")]),
        ("PCB Specifications", [
            ("Different Design", "1", None, ""),
            ("Delivery Format", "Single PCB", None, ""),
            ("PCB Thickness", "1.6mm", None, ""),
            ("PCB Color", "Green", None, ""),
            ("Silkscreen", "White", None, ""),
            ("Material Type", "FR4 TG155", None, "the form selects it by itself with 0.2 mm vias; if it shows TG135, leave that"),
            ("Surface Finish", b["finish"], "OSP", ""),
            ("Gold Thickness", '1 U"', None, "")]),
        ("High-spec Options", [
            ("Outer Copper Weight", "1 oz", None, ""),
            ("Inner Copper Weight", "0.5 oz", None, ""),
            ("Specify Layer Sequence", "No", None, "only if the form shows it"),
            ("Specify Stackup", "Yes", "No", ""),
            ("Layer Stackup", b["stack"], "No requirement", "a reminder says that it is %.4f mm thick, not 1.6: answer Yes, nothing clamps this board's edge" % b["thick"]),
            ("Impedance Control", "No requirement", None, "+-10% costs $33 (2026-12-28), and the USB pairs are drawn for 90 ohm on this stack-up. If JLCPCB asks about the zip's table: no control, build as drawn"),
            ("Impedance Test Report", "No", None, ""),
            ("Via Covering", "Epoxy Filled & Capped", None, "not Plugged, not Tented: vias stand in pads. Free on six layers"),
            ("Min via hole size/diameter", "0.2mm/(0.3/0.35mm)" if min(b["fine"]) < 0.25 else "0.25mm/(0.35/0.4mm)", "0.3mm/(0.4/0.45mm)", "ours are %s mm" % b["vias"]),
            ("Board Outline Tolerance", "+-0.2mm (Regular)", None, ""),
            ("Confirm Production file", "Yes", "No", "look there for the filled holes, and that no rail or tab stands at a connector"),
            ("Mark on PCB", "Remove Mark", None, ""),
            ("Electrical Test", "Flying Probe Fully Test", None, "")]
            + no("Gold Fingers", "Castellated Holes", "Press-Fit Hole", "Edge Plating", "Blind Slots", "UL Marking", "Backdrill", "Humidity Indicator Card") + [
            ("PCB Remark", '"%s"' % pcb, "empty", paste(pcb))]),
        ("PCB Assembly", [
            ("PCB Assembly", "On", "Off", ""),
            ("PCBA Type", "Standard", "Economic", "this stack-up is not made there"),
            ("Assembly Side", "Top Side", None, "all %d parts are on the top" % b["placed"]),
            ("PCBA Qty", "%d" % b["assembled"], "%d" % b["boards"], ""),
            ("Edge Rails/Fiducials", "Added by JLCPCB", None, ""),
            ("Confirm Parts Placement", "Yes", "No", ""),
            ("Stencil Storage", "No", None, ""),
            ("Fixture Storage", "No", None, ""),
            ("Parts Selection", "By Customer (Self-Service)", None, "")]),
        ("Advanced Options, row by row, left then right", [
            bake(b), ("Photo Confirmation", "No", None, ""),
            ("Board Cleaning", "No", None, ""), ("Conformal Coating", "No", None, ""),
            ("Packaging", "Antistatic bubble film", None, ""), ("Special stencil", "No", None, ""),
            ("Depanel boards & edge rail before delivery", "Yes", "No", "about $2: the boards come without JLCPCB's rails"), ("Solder Paste", "High temp.", None, "lead-free"),
            ("Flying Probe Test", "No", None, "the bare boards have theirs"), ("Nitrogen reflow soldering", "No", None, ""),
            ("Function test", "No", None, ""),
            ("Assembly remark", '"%s"' % asm, "No", paste(asm))]),
        ("Stencil", [("Stencil", "Off", None, "")]),
        ("NEXT: the page Bill of Materials", [
            ("BOM", b["tag"] + "_bom.csv", None, "%d lines" % b["lines"]),
            ("CPL", b["tag"] + "_cpl_jlcpcb_upload.csv", None, "%d placements. Not the _kicad_native one" % b["placed"])]),
    ]


def rows(b):
    out = ["1. Upload %s_gerbers.zip with Add gerber file (%d files in it)." % (b["tag"], len(b["zip"])), "2. Set the form from top to bottom. A line marked >> is not the form's default.", ""]
    for section, fields in form(b):
        out.append("  " + section)
        for field, value, default, why in fields:
            say = " ".join(x for x in ("NOT %s." % default if default else "", why) if x)
            head = "  %s %s %s  " % (">>" if default else "  ", field + " " + "." * (46 - len(field)), value)
            if len(value) > 60:                                         # a remark: the text alone on its line, what is said of it below
                out += [head.rstrip(), "  %53s%s" % ("", say)]
            else:
                out.append((head.ljust(85) + say).rstrip())
        out.append("")
    return out


def monitors(b):
    """Where the current monitors come from: the regular chip ran out at JLCPCB on 2026-12-26. Jason that night: "I need to consign other things, so can't I just
    consign these too? If not, switch to the more expensive grade with a note to switch back if the less expensive ones become available."
    That the placement holds for C2653835 as well was tried that night: JLCPCB's drawing of it, placed by the same list, lies on our pads at all 22 (release_checks.simulate)."""
    n = len(b["monitors"]) * b["assembled"]
    return ["   THE CURRENT MONITOR, INA226AIDGSR (C49851): %d are needed, all from one source, because JLCPCB does not add shelf stock to sent-in parts. On the day of the order:" % n,
            "   a. JLCPCB has %d of C49851 free again: take them from its shelf. Nothing has to be sent." % n,
            "   b. It has not, and ours have arrived there: choose them for this line from the parts that you sent in (~/pcbs/CONSIGNMENT.md has the lot).",
            "   c. It has not, and JLCPCB refuses to take ours: choose INA226AQDGSRQ1 (C2653835) for this line, the same chip in its automotive grade, about $165 more.",
            "      Go back to C49851 for the next order as soon as it is in stock. The board, the placement and the firmware are the same for all three."]


def dry(text, codes):
    """A part that has to be dried before the oven, and a form that does not ask for it."""
    said = (re.findall(r"Bake Components \.+ (\w+)", text) + ["nothing"])[0]
    return [] if said == "Yes" or not set(codes) & set(MOIST) else ["Bake Components says %s, and %s is moisture level %s" % (said, *MOIST[next(c for c in codes if c in MOIST)])]


def check(text, zipped, codes):
    """The faults of the finished notes against the form, and of the Gerber zip (zipped: the names in it), which must hold the impedance table if +-10% is asked for.
    And whether the check can still see one: its own planted faults, a remark of ours made too long, and +-10% with no table in the zip."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        wrong = CON.self_test()
    bad, notes = CON.check(text, zipped)
    long = text.replace('stay open."', 'stay open.%s"' % (" x" * CON.LIMIT))
    bare = [z for z in zipped if "imped" not in z.lower()]
    ohms = re.sub(r"(?m)^.*Impedance Control \.+.*$", "  >> Impedance Control ... +-10%", text)      # ours asks for none since 2026-12-28: the fault is planted in a form that does
    if wrong or long == text or len(CON.check(long, zipped)[0]) != len(bad) + 1 or ohms == text or len(CON.check(ohms, bare)[0]) != len(CON.check(ohms, bare + ["IMPEDANCE_TABLE.txt"])[0]) + 1:
        bad = bad + ["tools/check_order_notes.py does not see its planted faults"]
    bad = bad + dry(text, codes)
    row = next((x for x in text.splitlines() if "Bake Components" in x), "")
    if len(dry(text.replace(row, row.replace("Yes", "No")), MOIST)) != 1 or dry(text, ()):
        bad = bad + ["the check on baking does not see its planted fault"]
    notes = [x for x in notes if not x.startswith("Via Plating Method ")]   # a row of the four-layer form (ai-pcb-design, fab-package-and-order.md)
    return ["order notes: " + x for x in bad + notes]                   # a note is a row left out: this board's notes have every other row


def impedance(b, copper):
    """IMPEDANCE_TABLE.txt. copper: {(layer, width, is it a USB pair's): mm}, from the board file."""
    leg, gap = b["pair"]
    here = {k: v for k, v in copper.items() if abs(k[1] - leg) < 1e-6}
    top = here.get(("F.Cu", leg, True), 0)
    others = [k for k in here if not k[2]]
    whole = sum(v for k, v in copper.items() if k[2])
    bad = ["the impedance table says that all %g mm lines are USB pairs, and %s are not" % (leg, others)] if others else []
    if top < 0.9 * whole:
        bad.append("only %.0f of %.0f mm of the USB pairs are %g mm wide on the top" % (top, whole, leg))
    L = ["%s rev %s: controlled impedance. Stack-up %s, %.4f mm." % (b["name"], b["rev"], b["stack"], b["thick"]), "",
         "layer             line width   gap between the two   reference layer   impedance",
         "F.Cu (top, L1)    %.2f mm      %.2f mm               In1.Cu (L2)       90 ohm +-10 %%, differential" % (leg, gap), "",
         "These are all the %.2f mm wide lines on the top layer: D+ and D- of every USB link, %.0f mm of line." % (leg, top),
         "The same pairs have short pieces on other layers (%.0f mm) and narrower ends at the chips' pins (%.0f mm): not controlled, please build them as drawn." % (
             sum(v for k, v in here.items() if k[0] != "F.Cu"), whole - sum(here.values())),
         "No other line is controlled. If your calculation wants another width or gap, please ask before changing it."]
    return "\n".join(L) + "\n", bad


def assembly(b):
    """ASSEMBLY_NOTES.txt, in the zip: the two remarks at length, for whoever has a question about them."""
    edges = {}
    for ref, (edge, mm) in b["over"].items():
        edges.setdefault(edge, []).append((mm, ref))
    L = ["%s rev %s: notes for production and assembly. The order's two remarks are the short form of these." % (b["name"], b["rev"]), "",
         "1. HOLES. Fill every plated hole of %s mm with epoxy and cap it flat: they stand in pads. Among them are holes that the drill file lists as component" % " and ".join("%g" % d for d in b["fine"]),
         "   holes, because a chip's footprint brings them; no lead goes into them:"]
    L += ["     %d each under %s (%s, %s mm)" % (rs[0][1], " ".join(r for r, _ in rs), fp, "/".join("%g" % d for d in ds)) for (fp, ds), rs in b["holed"].items()]
    L += ["   Holes of %g mm and more are for connectors' leads and stay open." % b["open_from"], "",
          "2. ROTATION. Pin 1, or the polarity mark, of every part is marked on the silkscreen. Of two kinds our own check could not be certain:",
          "     %s: TS5USBC402YFPR, 12 balls. Ball A1 at the silkscreen dot. Please X-ray them." % " ".join(b["balls"]),
          "     %s: AOTA-B201610S3R3-101-T. The part's white dot at the silkscreen dot." % " ".join(b["coils"]), "",
          "3. SHELLS. The USB-C sockets' shell legs (%s) stand in plated slots without paste. Please solder all four of each: they hold the socket." % " ".join(b["shells"]), "",
          "4. RAILS AND TABS. These connectors stand out over the board's edge, seen from the top. Please keep rails and tabs clear of them:"]
    L += ["     %s edge: %s" % (e, ", ".join("%s %.1f mm" % (r, mm) for mm, r in sorted(v, key=lambda x: (-x[0], x[1])))) for e, v in sorted(edges.items())]
    return "\n".join(L) + "\n"
