from geo import *
from collections import Counter
W,H=200,150
print('footprints that are no parts:',[(p['ref'],p['fp'],p['at']) for p in D['parts'] if not p['pads'] or 'idu' in p['fp'] or p['ref'][0]=='H' or 'ark' in p['fp']])
F=[(n,k,g) for n,k,g in items('F.Cu')]; Z=[(n,'fill',g) for n,_,g in fills('F.Cu')]
for p in D['parts']:
    if 'idu' in p['fp']:
        m=[pg(q['shape']['F.Mask']) for q in p['pads'] if 'F.Mask' in q['shape']]
        for o in m:
            hit=[(n,k,round(g.intersection(o).area,3)) for n,k,g in F+Z if g.intersects(o) and g.intersection(o).area>1e-4]
            print(p['ref'],p['at'],'opening',round(math.sqrt(o.area/math.pi)*2,2),'edge',min(p['at'][0],W-p['at'][0],p['at'][1],H-p['at'][1]),'bares',hit)
# overhang of every body over the edge
for p in D['parts']:
    b=fabbox(p)
    if b is None or p['ref'][0] in 'H': continue
    x0,y0,x1,y1=b.bounds
    o=dict(left=-x0,top=-y0,right=x1-W,bottom=y1-H); o={k:round(v,2) for k,v in o.items() if v>0.01}
    if o: print('  over the edge',p['ref'],p['value'],o)
near=[]
for p in D['parts']:
    b=fabbox(p)
    if b is None or p['ref'][0] in 'HJ': continue
    x0,y0,x1,y1=b.bounds; d=min(x0,y0,W-x1,H-y1)
    if d<3: near.append((round(d,2),p['ref'],p['value'],p['fp'][:22],p['at']))
print('parts nearest to the edge:'); [print('  ',n) for n in sorted(near)[:25]]
print('mounting holes and what stands within 6 mm (bodies):')
for h in [p for p in D['parts'] if p['ref'][0]=='H']:
    c=Point(h['at']); l=sorted((round(fabbox(p).distance(c),2),p['ref'],p['value']) for p in D['parts'] if p['ref'][0]!='H' and fabbox(p) is not None and fabbox(p).distance(c)<9)
    print('  ',h['ref'],h['at'],[q['drill'] for q in h['pads']],l[:8])
    # through-hole joints on the back near the standoff
    t=sorted((round(math.dist(q['at'],h['at']),2),p['ref'],q['num'],q['net']) for p in D['parts'] for q in p['pads'] if q['drill'][0] and p['ref'][0]!='H' and math.dist(q['at'],h['at'])<9)
    print('      pins',t[:6])
print('drills',sorted(Counter([tuple([v[3],v[3]]) for v in D['vias']]+[tuple(q['drill']) for p in D['parts'] for q in p['pads'] if q['drill'][0]]).items()))
n=len(D['vias'])+sum(1 for p in D['parts'] for q in p['pads'] if q['drill'][0]); print(n,'holes',n/(W*H*1e-6),'per m2')
