#!/usr/bin/env python3
"""JLCPCB's drawing of a part beside our footprint, for the turns that pad numbers cannot tell (diodes, capacitors, connectors).

    python3 tools/jlc_marks.py CODE=FOOTPRINT ...      writes build/marks/*.svg and one build/marks/sheet.png to look at

Both at KiCad's zero turn, 20 pixels a millimetre: theirs left (EasyEDA's land pattern, from mfg/footprint_check.py's cache), ours right.
Needs Inkscape and ImageMagick, as only a person or an agent reading marks uses it.
"""
import os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "mfg"), os.path.join(ROOT, "gen")]
import footprint_check as FC, kienv                                                                        # noqa: E402
W = os.path.join(ROOT, "build", "marks")
os.makedirs(W, exist_ok=True)
rows = []
for a in sys.argv[1:]:
    code, fp = a.split("=")
    result, _ = FC.svgs(code)
    body = next(x["svg"] for x in (result if isinstance(result, list) else [result]) if x.get("docType") in (4, "4"))
    m = re.search(r'viewBox="([-\d. ]+)"', body)
    x, y, w, h = map(float, m.group(1).split())
    body = re.sub(r'<svg [^>]*>', '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="%g %g %g %g" width="%gmm" height="%gmm">' % (x, y, w, h, w * .254, h * .254), body, count=1)
    p = os.path.join(W, code + "_theirs.svg"); open(p, "w").write(body)
    lib, name = fp.split(":")
    d = os.path.join(ROOT, "hardware", "lib", "BenchPower.pretty") if lib == "BenchPower" else os.path.join(kienv.share(), "footprints", lib + ".pretty")
    kienv.run_cli(["fp", "export", "svg", "--fp", name, "--layers", "F.Cu,F.SilkS,F.Fab", "-o", W, d])
    pair = []
    for s, tag in ((p, "theirs"), (os.path.join(W, name + ".svg"), "ours")):
        q = os.path.join(W, "%s_%s.png" % (code, tag))
        subprocess.run(["inkscape", s, "--export-area-drawing", "--export-dpi=508", "--export-background=white", "-o", q], capture_output=True, check=True); pair.append(q)
    row = os.path.join(W, code + "_row.png")
    subprocess.run(["convert", "(", "-label", code, pair[0], ")", "(", "-label", name[:34], pair[1], ")", "-resize", "420x300>", "-bordercolor", "white", "-border", "12", "+append", row], check=True); rows.append(row)
subprocess.run(["montage"] + rows + ["-tile", "3x", "-geometry", "+6+6", os.path.join(W, "sheet.png")], check=True)
print(os.path.join(W, "sheet.png"))
