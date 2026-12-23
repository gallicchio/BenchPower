"""Five physical faults in a separate build directory. Run inside KiCad Python."""
from pathlib import Path
import shutil
import sys
import pcbnew as pcb

root = Path(__file__).resolve().parents[1]/'project'
sys.path.insert(0, str(root/'tools'))
sys.argv.append('--inside')
import check_board

orig = root/'hardware'
quiet = '--quiet-pair' in sys.argv
copy = root/('build/g3quiet' if quiet else 'build/g3')
copy.mkdir(exist_ok=True)
for f in orig.iterdir():
    if f.suffix in ('.kicad_sch', '.kicad_dru', '.kicad_pro') or f.name.endswith('lib-table'):
        shutil.copyfile(f, copy/f.name)
if not (copy/'lib').exists():
    (copy/'lib').symlink_to('../../hardware/lib', target_is_directory=True)

b = pcb.LoadBoard(str(orig/'BenchPower.kicad_pcb'))
f = b.FindFootprintByReference
if not quiet:
    a,c = [f('U502').FindPadByNumber(p) for p in ('5','6')]
    print('swap U502.5 and .6:',a.GetNetname(),c.GetNetname())
    na,nc = a.GetNet(),c.GetNet()
    a.SetNet(nc)
    c.SetNet(na)
    print('rotate D201 at',check_board.B(f('D201').GetPosition()))
    f('D201').SetOrientationDegrees(f('D201').GetOrientationDegrees()+180)
    pos = f('C162').GetPosition()
    print('move C162 from',check_board.B(pos),'6 mm east')
    f('C162').SetPosition(pos+pcb.VECTOR2I(pcb.FromMM(6),0))
print('set R2603 from',f('R2603').GetValue(),'to 10m, same package')
f('R2603').SetValue('10m')
pad=f('U3100').FindPadByNumber('24')
def vias():
    return [t for t in b.GetTracks() if t.GetClass()=='PCB_VIA' and
            t.GetNetname()=='GND' and pad.HitTest(t.GetPosition())]
selected=min(vias(),key=lambda v:(v.GetPosition()-pad.GetPosition()).EuclideanNorm())
print('remove U3100.24 central GND via at',check_board.B(selected.GetPosition()),'of',len(vias()))
b.Delete(selected)
assert len(vias())==2
pcb.SaveBoard(str(copy/'BenchPower.kicad_pcb'), b)
for name,fn in check_board.CHECKS:
    faults, desc=fn(b)
    print(name,len(faults),*faults[:5],flush=True)
