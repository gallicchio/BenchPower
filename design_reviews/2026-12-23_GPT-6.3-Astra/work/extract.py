"""Read actual netlist nodes and absolute placed pad coordinates, not gen/lib.py."""
import csv
import json
from pathlib import Path
import sys
import pcbnew as pcb

work = Path(__file__).resolve().parent
prj = work.parent / 'project'
sys.path.insert(0, str(prj / 'tools'))
from sexp import parse, val, kids, kid

tree, = parse((prj/'hardware/checks/netlist.net').read_text())
parts = {}
for c in kids(kid(tree,'components'),'comp'):
    ref = val(kid(c,'ref'))
    fields = {val(kid(f,'name')): val(f,2) for f in kids(kid(c,'fields'),'field') if len(f)>2}
    parts[ref] = dict(v=val(kid(c,'value')), code=fields.get('LCSC',''), pins={}, pads=[])
for n in kids(kid(tree,'nets'),'net'):
    net = val(kid(n,'name'))
    for node in kids(n,'node'):
        ref, pn = [val(kid(node,k)) for k in ['ref','pin']]
        parts[ref]['pins'][pn] = net

def xy(a):
    return round(a.x/1e6-50,4),round(a.y/1e6-30,4)

board = pcb.LoadBoard(str(prj/'hardware/BenchPower.kicad_pcb'))
for f in board.GetFootprints():
    ref = f.GetReference()
    if ref not in parts:
        print('mechanical?',ref)
        continue
    item = parts[ref]
    item.update(xy=xy(f.GetPosition()), rot=f.GetOrientationDegrees(), fp=str(f.GetFPID().GetLibItemName()))
    assert item['v'] == f.GetValue(), (ref,item['v'],f.GetValue())
    for p in f.Pads():
        pn = p.GetNumber()
        net = p.GetNetname()
        expected = item['pins'].get(pn,'')
        if expected != net and not (expected.startswith('unconnected') and not net):
            print('mismatch',ref,pn,expected,net)
        item['pads'].append([pn,net,*xy(p.GetPosition())])
assert all('xy' in item for item in parts.values())
print(len(parts),'placed',sum(len(r['pads']) for r in parts.values()),'pads')
(work/'big/parts.json').write_text(json.dumps(parts))
with (work/'pads.csv').open('w') as file:
    w = csv.writer(file,lineterminator='\n')
    w.writerow(['reference','value','angle','pad','net','x','y'])
    for ref,item in sorted(parts.items()):
        for p in item['pads']:
            w.writerow([ref,item['v'],item['rot'],*p])
