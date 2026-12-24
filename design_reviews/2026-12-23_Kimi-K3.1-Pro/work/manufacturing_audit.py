#!/usr/bin/env python3
import csv
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

D = Path(__file__).resolve().parents[1]
P = D / "project"
R = P / "mfg" / "release"
TAG = "BenchPower_revA"
result = {"checks": {}, "details": {}}


def check(name, condition, detail):
    result["checks"][name] = bool(condition)
    result["details"][name] = detail


def rows(name):
    with open(R / name, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


bom = rows(TAG + "_bom.csv")
up = rows(TAG + "_cpl_jlcpcb_upload.csv")
native = rows(TAG + "_cpl_kicad_native.csv")
bom_refs = {}
codes = {}
for row in bom:
    code = row["JLCPCB Part #"]
    codes[code] = row
    for ref in row["Designator"].split(","):
        assert ref not in bom_refs
        bom_refs[ref] = code
up_refs = [r["Designator"] for r in up]
native_refs = [r["Designator"] for r in native]
check("BOM and upload CPL designator sets", set(bom_refs) == set(up_refs) and len(up_refs) == len(set(up_refs)),
      {"bom_parts": len(bom_refs), "cpl_parts": len(up_refs), "bom_lines": len(bom)})
check("Native and upload CPL designator sets", set(up_refs) == set(native_refs) and len(native_refs) == len(set(native_refs)),
      {"native_parts": len(native_refs)})
check("Assembly side", {r["Layer"] for r in up} == {"Top"}, sorted({r["Layer"] for r in up}))

num = lambda s: float(re.sub(r"[^0-9.+-]", "", s))
N = {r["Designator"]: r for r in native}
position_moves = {}
rotation_changes = {}
outside = []
for r in up:
    ref = r["Designator"]
    n = N[ref]
    dx, dy = num(r["Mid X"]) - num(n["Mid X"]), num(r["Mid Y"]) - num(n["Mid Y"])
    dr = (num(r["Rotation"]) - num(n["Rotation"])) % 360
    if abs(dx) > 0.00005 or abs(dy) > 0.00005:
        position_moves[ref] = [round(dx, 4), round(dy, 4)]
    if abs(dr) > 0.00005:
        rotation_changes[ref] = dr
    x, y = num(r["Mid X"]), num(r["Mid Y"])
    if not (-10 <= x <= 210 and -10 <= y <= 160):
        outside.append([ref, x, y])
check("CPL numeric positions sane", not outside, {"outside": outside, "position_moves": len(position_moves),
      "rotation_corrections": len(rotation_changes), "max_position_move_mm": max((max(abs(v[0]), abs(v[1])) for v in position_moves.values()), default=0)})
result["details"]["position_moves"] = position_moves

cache = json.load(open(P / "tools" / "jlc_cache.json"))
index = {}
for answer in cache.values():
    for part in answer.get("list", []):
        index.setdefault(part.get("componentCode"), part)
missing = sorted(set(codes) - set(index))
part_rows = []
for code, row in codes.items():
    p = index.get(code, {})
    part_rows.append({"code": code, "comment": row["Comment"], "footprint": row["Footprint"],
                      "mpn": p.get("componentModelEn"), "package": p.get("componentSpecificationEn"),
                      "stock": p.get("stockCount"), "library": p.get("componentLibraryType"),
                      "preferred": bool(p.get("preferredComponentFlag")), "brand": p.get("componentBrandEn")})
check("Every BOM code has a cached manufacturer record", not missing,
      {"missing": missing, "codes": len(codes), "extended_billable": sum(p["library"] == "expand" and not p["preferred"] for p in part_rows),
       "preferred_no_feeder_fee": sum(p["preferred"] for p in part_rows)})
result["details"]["parts"] = part_rows

zip_path = R / (TAG + "_gerbers.zip")
with zipfile.ZipFile(zip_path) as z:
    names = sorted(z.namelist())
    mismatch = []
    for name in names:
        disk = P / "build" / "gerbers" / name
        if not disk.exists() or z.read(name) != disk.read_bytes():
            mismatch.append(name)
check("ZIP exactly matches newly exported gerbers", not mismatch,
      {"files": names, "mismatch": mismatch})
check("Required fabrication files", all(any(n.endswith(s) for n in names) for s in ["F_Cu.gbr", "In1_Cu.gbr", "In2_Cu.gbr", "In3_Cu.gbr", "In4_Cu.gbr", "B_Cu.gbr", "Edge_Cuts.gbr", "F_Mask.gbr", "B_Mask.gbr", "F_Silkscreen.gbr", "B_Silkscreen.gbr", "F_Paste.gbr", "B_Paste.gbr", ".drl", ".gbrjob"]), names)

job_name = next(n for n in names if n.endswith(".gbrjob"))
job = json.load(open(P / "build" / "gerbers" / job_name))
stack = [(x.get("Name"), x.get("Type"), x.get("Thickness")) for x in job["MaterialStackup"] if x["Type"] in ("Copper", "Dielectric")]
check("Gerber job board identity", job["GeneralSpecs"]["ProjectId"]["Name"] == "BenchPower" and job["GeneralSpecs"]["ProjectId"]["Revision"] == "A",
      job["GeneralSpecs"]["ProjectId"])
result["details"]["gerber_stack"] = stack
result["details"]["gerber_finish"] = job["GeneralSpecs"].get("Finish")

for name in ["CODE_CHECK.txt", "FOOTPRINT_CHECK.txt", "PLACEMENT_CHECKS.txt", "FABRICATION_NOTES.txt", "COST.md"]:
    check("Release artifact present: " + name, (R / name).is_file() and (R / name).stat().st_size > 0, (R / name).stat().st_size)
notes = (R / "FABRICATION_NOTES.txt").read_text()
required = ["JLC06161H-7628", "Epoxy Filled & Capped", "Top Side", "PCBA Qty", "2 ", "Single PCB", "ENIG", "Flying Probe Fully Test", "COMPONENT holes"]
check("Order notes contain critical non-default instructions", all(x in notes for x in required), [x for x in required if x not in notes])
code_check = (R / "CODE_CHECK.txt").read_text()
check("Release's own code check reports no problem", re.search(r"problems:\s*none\s*$", code_check) is not None, code_check[-500:])

result["ok"] = all(result["checks"].values())
(D / "work" / "manufacturing_audit.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps({"ok": result["ok"], "checks": result["checks"], "summary": {k: v for k, v in result["details"].items() if k != "parts"}}, indent=2))
raise SystemExit(0 if result["ok"] else 1)
