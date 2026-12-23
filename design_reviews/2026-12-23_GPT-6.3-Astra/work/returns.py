"""Extra DC cases, including the negative rail. Run from the review root."""
from pathlib import Path
import sys
import numpy as np

root = Path(__file__).resolve().parents[1] / 'project'
sys.path.insert(0, str(root / 'sim/pi'))
from geom import Board
from circuit import Circuit

b = Board(root / 'build/pi/board.json')
np.random.seed(1)

def solve(net, h, source, loads, probes=()):
    c = Circuit(b, [net], h=h, temp_c=70)
    def pad(key):
        r, *nn = key.split('.')
        cells = c.pad_cells(r, nn)
        assert cells, (net,key)
        return cells
    v = c.solve(pad(source), [(pad(p), a) for p,a in loads.items()])
    assert not c.dropped, c.dropped
    result = {p: np.mean(v[pad(p)]) * 1000 for p in [*loads,*probes]}
    assert np.isfinite(list(result.values())).all()
    print(net,h,c.n,'nodes relative to',source,'mV', ' '.join(f'{p}:{u:.3f}' for p,u in result.items()),flush=True)
    return result

def loop(a, h):
    print('USB1..5 A:', a)
    amps = sum(a)
    l = solve('5V_L', .1, 'L230.2', {'R235.1': amps}, ['R233.1'])
    f = solve('5V', .25, 'R235.2', {f'U1{n}00.5':k for n,k in enumerate(a,1) if k})
    sw = solve('VBSW5', .1, 'U1500.6', {'R1511.1':3})
    j = solve('VBUS5', .1, 'R1511.2', {'J1500.A4.A9.B4.B9':3})
    # Ground current enters at the outlet jacks. Iout - Iin leaves via the converter,
    # the balance leaves through J200. No other loads or cable shield connections.
    ret = {f'J1{n}00.'+('4' if n<5 else 'A1.B1.A12.B12'):-k for n,k in enumerate(a,1) if k}
    ret['U210.9'] = amps*(1-5.1/(12*.92))
    g = solve('GND', h, 'J200.1', ret, ['U210.3','R234.2','U1500.8','U1501.8'])
    ground = g['J1500.A1.B1.A12.B12']-g['R234.2']
    pos = l['R233.1']-l['R235.1']-f['U1500.5']-sw['R1511.1']-j['J1500.A4.A9.B4.B9']
    ideal = .591*(1+7.5*.999/1.001)
    print('forward, ground, total copper in mV, V at USB5 with min FB, 45+10 mOhm and 5 mOhm common:',
          *(round(float(x),5) for x in (pos,ground,pos+ground,ideal-.005*amps-.055*3-(pos+ground)/1000)),flush=True)

    print('FB reference contribution mV',round(float((g['U210.3']-g['R234.2'])*(ideal/.591)),3))

loop([1.5,1.5,1.5,.5,3],.35)
loop([2,2,2,1,3],.35)
loop([1.5,1.5,1.5,1.5,3,1],.28)
solve('GND', .35, 'J200.1', {'J2100.2':-3,'J2200.2':-3,'J2300.2':-2,
       'J3100.2':-3,'U3100.24':3-60/(12*.93)}, ['U3100.10','U2100.8','U3101.7'])
