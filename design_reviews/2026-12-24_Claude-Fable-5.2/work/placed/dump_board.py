#!/usr/bin/env python3
"""dump_board.py - every footprint and pad of the placed board as JSON (run with KiCad's python).
   ~/.local/kicad10/AppDir/AppRun python3.11 dump_board.py BOARD OUT.json
Coordinates: mm from the board's top-left corner (KiCad's page has it at 50,30)."""
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
MM = 1e-6
OX, OY = 50.0, 30.0
out = {"footprints": {}, "edge": [], "drawings": []}
for fp in b.GetFootprints():
    p = fp.GetPosition()
    d = dict(ref=fp.GetReference(), value=fp.GetValue(), fpid=str(fp.GetFPID().GetUniStringLibId()),
             x=p.x*MM-OX, y=p.y*MM-OY, rot=fp.GetOrientationDegrees(), layer=fp.GetLayerName(),
             dnp=bool(fp.IsDNP()) if hasattr(fp, "IsDNP") else None,
             exclude_bom=bool(fp.IsExcludedFromBOM()) if hasattr(fp,"IsExcludedFromBOM") else None,
             exclude_pos=bool(fp.IsExcludedFromPosFiles()) if hasattr(fp,"IsExcludedFromPosFiles") else None,
             attrs=fp.GetAttributes(), pads=[], gfx=[], texts=[])
    for pad in fp.Pads():
        pp = pad.GetPosition(); sz = pad.GetSize(); dr = pad.GetDrillSize()
        try: shape = pad.ShowPadShape()
        except Exception:
            try: shape = pad.ShowPadShape(pcbnew.F_Cu)
            except Exception: shape = "?"
        try: attr = pad.ShowPadAttr()
        except Exception: attr = "?"
        ls = pad.GetLayerSet()
        layers = [b.GetLayerName(l) for l in ls.Seq()] if hasattr(ls, "Seq") else []
        try: f0 = pad.GetFPRelativePosition()
        except Exception: f0 = None
        d["pads"].append(dict(num=pad.GetNumber(), x=pp.x*MM-OX, y=pp.y*MM-OY, sx=sz.x*MM, sy=sz.y*MM,
                              rot=pad.GetOrientationDegrees(), dx=dr.x*MM, dy=dr.y*MM, net=pad.GetNetname(),
                              shape=shape, attr=attr, layers=layers,
                              fx=(f0.x*MM if f0 is not None else None), fy=(f0.y*MM if f0 is not None else None),
                              drillshape=pad.GetDrillShape() if hasattr(pad,"GetDrillShape") else None,
                              mask_margin=(pad.GetLocalSolderMaskMargin() or 0)*MM if hasattr(pad,"GetLocalSolderMaskMargin") and pad.GetLocalSolderMaskMargin() is not None else None))
    for g in fp.GraphicalItems():
        try:
            bb = g.GetBoundingBox()
            item = dict(cls=g.GetClass(), layer=g.GetLayerName(), x0=bb.GetLeft()*MM-OX, y0=bb.GetTop()*MM-OY, x1=bb.GetRight()*MM-OX, y1=bb.GetBottom()*MM-OY)
            if g.GetClass() in ("PCB_TEXT", "PCB_FIELD"):
                item["text"] = g.GetText()
            if g.GetClass() == "PCB_SHAPE":
                item["shape"] = g.ShowShape()
            d["gfx"].append(item)
        except Exception as e:
            d["gfx"].append(dict(err=str(e)))
    for f in fp.GetFields():
        try:
            bb = f.GetBoundingBox(); pos = f.GetPosition()
            d["texts"].append(dict(name=f.GetName(), text=f.GetText(), layer=f.GetLayerName(), visible=f.IsVisible(), x=pos.x*MM-OX, y=pos.y*MM-OY))
        except Exception as e:
            d["texts"].append(dict(err=str(e)))
    try:
        cy = fp.GetCourtyard(pcbnew.F_CrtYd); bb = cy.BBox()
        d["crtyd"] = [bb.GetLeft()*MM-OX, bb.GetTop()*MM-OY, bb.GetRight()*MM-OX, bb.GetBottom()*MM-OY]
    except Exception as e:
        d["crtyd"] = None
    out["footprints"][d["ref"]] = d
for dr in b.GetDrawings():
    try:
        bb = dr.GetBoundingBox()
        item = dict(cls=dr.GetClass(), layer=dr.GetLayerName(), x0=bb.GetLeft()*MM-OX, y0=bb.GetTop()*MM-OY, x1=bb.GetRight()*MM-OX, y1=bb.GetBottom()*MM-OY)
        if dr.GetClass() == "PCB_TEXT":
            item["text"] = dr.GetText(); p = dr.GetPosition(); item["x"]=p.x*MM-OX; item["y"]=p.y*MM-OY
            item["angle"] = dr.GetTextAngleDegrees()
        if dr.GetClass() == "PCB_SHAPE":
            item["shape"] = dr.ShowShape()
            s, e = dr.GetStart(), dr.GetEnd()
            item["start"] = [s.x*MM-OX, s.y*MM-OY]; item["end"] = [e.x*MM-OX, e.y*MM-OY]
            if dr.ShowShape() in ("Circle", "Arc"):
                c = dr.GetCenter(); item["center"] = [c.x*MM-OX, c.y*MM-OY]; item["radius"] = dr.GetRadius()*MM
        out["drawings"].append(item)
    except Exception as e:
        out["drawings"].append(dict(err=str(e)))
vias = []
for t in b.GetTracks():
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        vias.append([p.x*MM-OX, p.y*MM-OY, t.GetWidth(pcbnew.F_Cu)*MM if True else 0, t.GetDrillValue()*MM, t.GetNetname()])
out["vias"] = vias
json.dump(out, open(sys.argv[2], "w"))
print(len(out["footprints"]), "footprints", len(vias), "vias", len(out["drawings"]), "drawings")
