from geo import *
from shapely.strtree import STRtree
import numpy as np
obs=[g for n,k,g in items('F.Cu')]
for n,_,g in fills('F.Cu'):
    if n not in('GND',): obs+=[g] if g.geom_type=='Polygon' else list(g.geoms)
for p in D['parts']:
    for q in p['pads']:
        for l in ('F.Cu','F.Mask','F.Paste'):
            if l in q['shape']: obs.append(pg(q['shape'][l]))
    b=fabbox(p)
    if b is not None: obs.append(b)
big=[box(*t[2],*t[3]) for t in D['texts'] if t[0]=='F.Silkscreen' and t[4]>=1.0]
T=STRtree(obs+big); H=[p['at'] for p in D['parts'] if p['ref'][0]=='H']
ok=[(float(x),float(y)) for x in np.arange(5,195.1,.5) for y in np.arange(5,145.1,.5) if T.query(Point(x,y).buffer(1.35),predicate='intersects').size==0 and min(math.dist((x,y),h) for h in H)>5.6]
for n,c in dict(TL=(0,0),TR=(200,0),BL=(0,150),BR=(200,150)).items(): print(n,sorted(ok,key=lambda p:math.dist(p,c))[:3])
for r in ('U1102','U1402','U1503','U1803'):
    a=PARTS[r]['at']; print(r,a,[(round(math.dist(p,a),1),p) for p in sorted(ok,key=lambda p:math.dist(p,a))[:4]])
