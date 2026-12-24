#!/usr/bin/env python3
"""rot_check.py - an independent look at the CPL rotations: JLCPCB's own land pattern of each order code (mfg/jlc_footprint_cache.json,
EasyEDA's PAD records, y down) is turned by 0/90/180/270 counter-clockwise (as seen on the screen) until its pads lie on KiCad's footprint
at rotation 0 by pad number.  Then  CPL rotation = KiCad rotation + that angle.  Compared with the rotation in the upload file."""
import json, math, os, re, sys, csv, collections
from q import FP
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..", "..", "..")
cache = json.load(open(os.path.join(ROOT, "mfg/jlc_footprint_cache.json")))
cpl = {l["Designator"]: l for l in csv.DictReader(open(os.path.join(ROOT, "mfg/release/BenchPower_revA_cpl_jlcpcb_upload.csv")))}
bom = list(csv.DictReader(open(os.path.join(ROOT, "mfg/release/BenchPower_revA_bom.csv"))))

def jlc_pads(code):
    """pads of JLCPCB's land pattern: the SVG of the record with docType 4; c_origin is the pad's centre in 10 mil, y down"""
    out = []
    for r in cache[code]["result"]:
        if r.get("docType") != 4: continue
        for m in re.finditer(r'<g[^>]*c_partid="part_pad"[^>]*>', r["svg"]):
            a = dict(re.findall(r'(\w+)\s*="([^"]*)"', m.group(0)))
            x, y = a["c_origin"].split(",")
            out.append((a.get("number", ""), float(x) * 0.254, float(y) * 0.254, float(a.get("c_width", 0)) * 0.254, float(a.get("c_height", 0)) * 0.254))
    return out

def kicad0(ref):
    f = FP[ref]; a = math.radians(f["rot"]); out = []
    for p in f["pads"]:
        dx, dy = p["x"] - f["x"], p["y"] - f["y"]
        # undo the footprint's rotation (KiCad: counter-clockwise on a y-down screen)
        x0 = dx * math.cos(a) - dy * math.sin(a); y0 = dx * math.sin(a) + dy * math.cos(a)
        out.append((p["num"], x0, y0))
    return out

def centroid(pts):
    return sum(p[1] for p in pts) / len(pts), sum(p[2] for p in pts) / len(pts)

def best(code, ref):
    J = [p for p in jlc_pads(code) if p[0]]; K = [p for p in kicad0(ref) if p[0]]
    if not J: return None
    jn = collections.defaultdict(list); kn = collections.defaultdict(list)
    for n, x, y, *_ in J: jn[n].append((x, y))
    for n, x, y in K: kn[n].append((x, y))
    common = [n for n in jn if n in kn]
    cj = centroid([(n, *jn[n][0]) for n in common]) if False else None
    # centre both on the mean of the common pads' means
    mj = {n: (sum(p[0] for p in jn[n]) / len(jn[n]), sum(p[1] for p in jn[n]) / len(jn[n])) for n in common}
    mk = {n: (sum(p[0] for p in kn[n]) / len(kn[n]), sum(p[1] for p in kn[n]) / len(kn[n])) for n in common}
    cjx = sum(v[0] for v in mj.values()) / len(mj); cjy = sum(v[1] for v in mj.values()) / len(mj)
    ckx = sum(v[0] for v in mk.values()) / len(mk); cky = sum(v[1] for v in mk.values()) / len(mk)
    res = []
    for th in (0, 90, 180, 270):
        a = math.radians(th); worst = 0
        for n in common:
            x, y = mj[n][0] - cjx, mj[n][1] - cjy
            xr = x * math.cos(a) + y * math.sin(a); yr = -x * math.sin(a) + y * math.cos(a)   # CCW on a y-down screen
            worst = max(worst, math.hypot(xr - (mk[n][0] - ckx), yr - (mk[n][1] - cky)))
        res.append((worst, th))
    res.sort()
    return res, len(common), sorted(set(jn) ^ set(kn))

for l in bom:
    code = l["JLCPCB Part #"]; refs = l["Designator"].split(","); ref = refs[0]
    fp = l["Footprint"]
    if len(FP[ref]["pads"]) < 3 and "-a" not in sys.argv: continue
    if code not in cache: print(f"{fp[:40]:<40} {code:<10} no drawing in the cache"); continue
    r = best(code, ref)
    if not r: print(f"{fp[:40]:<40} {code:<10} no pads found in the cache record"); continue
    res, n, odd = r
    inf = set(round((float(cpl[x]["Rotation"]) - FP[x]["rot"]) % 360) for x in refs)
    ok = "agrees" if inf == {res[0][1]} else "DIFFERS"
    amb = "" if res[1][0] > res[0][0] + 0.3 else "  (ambiguous: next best %d at %.2f mm)" % (res[1][1], res[1][0])
    print(f"{fp[:40]:<40} {code:<10} x{len(refs):<3} mine: +{res[0][1]:<3} (worst pad {res[0][0]:.2f} mm, {n} pads; unmatched names {odd[:6]})  file: +{sorted(inf)}  {ok}{amb}")
