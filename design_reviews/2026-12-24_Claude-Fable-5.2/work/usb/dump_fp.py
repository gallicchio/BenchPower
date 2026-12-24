"""dump_fp.py OUT.json : pads (number, x, y from the board's top-left corner in mm, net) of every footprint, read with pcbnew. Reads only."""
import sys, json, os
import pcbnew
B = pcbnew.LoadBoard(os.path.expanduser("~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb"))
out = {}
for f in B.GetFootprints():
    p = f.GetPosition()
    d = dict(x=p.x / 1e6 - 50, y=p.y / 1e6 - 30, rot=f.GetOrientationDegrees(), layer=f.GetLayerName(), fp=str(f.GetFPID().GetLibItemName()), pads=[])
    for pad in f.Pads():
        q = pad.GetPosition(); s = pad.GetSize()
        d["pads"].append(dict(n=pad.GetNumber(), x=round(q.x / 1e6 - 50, 4), y=round(q.y / 1e6 - 30, 4), net=pad.GetNetname(), sx=s.x / 1e6, sy=s.y / 1e6, layers=[B.GetLayerName(l) for l in pad.GetLayerSet().Seq()][:3]))
    out[f.GetReference()] = d
json.dump(out, open(sys.argv[1], "w"))
print(len(out), "footprints")
