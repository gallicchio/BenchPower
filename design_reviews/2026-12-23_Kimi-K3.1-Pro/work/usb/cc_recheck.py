#!/usr/bin/env python3
"""Independent nominal/corner calculation of BenchPower's USB-C CC network."""
R = [34e3, 13.7e3, 3.4e3]
RS, RN = 2.2e3, 100e3

def par(*xs):
    return 1 / sum(1/x for x in xs)

def cc(rp, rail, external):
    # Source Rp from 3.3 V to CC_R; 100k at CC_R; RS then external termination at the jack.
    down = par(RN, RS + external)
    node = rail * down / (rp + down)
    return node * external / (RS + external), rail * RN / (rp + RN)

for k, name in enumerate(("0.5 A", "1.5 A", "3 A"), 1):
    rp = par(*R[:k])
    print(f"{name}: Rp including series = {(rp+RS)/1e3:.4f} kohm")
    for rd in (5.1e3*.9, 5.1e3, 5.1e3*1.1):
        for rail in ((3.3*.97, 3.3*1.03) if rd != 5.1e3 else (3.3,)):
            v, opened = cc(rp, rail, rd)
            print(f"  rail {rail:.4f} V, Rd {rd/1e3:.2f} kohm: CC {v:.4f} V; open {opened:.4f} V")
    for ra in (0.8e3, 1.0e3, 1.2e3):
        v, _ = cc(rp, 3.3, ra)
        print(f"  Ra {ra/1e3:.1f} kohm: CC {v:.4f} V")

c = 22e-6
r = 4.7e3
print(f"Jack RC: tau={r*c:.6f} s; 20 V after 0.4 s={20*2.718281828459045**(-.4/(r*c)):.4f} V; to 5.52 V={-r*c*__import__('math').log(5.52/20):.4f} s")
