# 1 labels nearer to a stranger; 2 vias in small pads' edge; 3 copper to edge by layer; 4 through-hole pins' annular rings; 5 copper to unplated holes
from geo import *
W,H=200,150
from collections import defaultdict
E=box(0,0,W,H)
for l in ['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','B.Cu']:
    m=(9,None)
    for n,k,g in items(l):
        x0,y0,x1,y1=g.bounds; d=min(x0,y0,W-x1,H-y1); m=min(m,(d,(n,k,round(x0,2),round(y0,2))),key=lambda t:t[0])
    for n,nm,g in fills(l):
        if g.is_empty: continue
        x0,y0,x1,y1=g.bounds; d=min(x0,y0,W-x1,H-y1); m=min(m,(d,(n,'fill',nm)),key=lambda t:t[0])
    for p in D['parts']:
        for q in p['pads']:
            if l in q['shape']:
                x0,y0,x1,y1=pg(q['shape'][l]).bounds; d=min(x0,y0,W-x1,H-y1); m=min(m,(d,(q['net'],p['ref'],q['num'])),key=lambda t:t[0])
    print(l,'copper to edge',round(m[0],3),m[1])
rings=defaultdict(list)
for p in D['parts']:
    for q in p['pads']:
        if q['drill'][0] and 'F.Cu' in q['shape']:
            b=pg(q['shape']['F.Cu']).bounds; w=min(b[2]-b[0],b[3]-b[1]); dr=min(q['drill']); rings[p['fp'],tuple(q['drill'])].append(round((w-dr)/2,3))
for k,v in rings.items(): print('  ring',k,min(v))
v=min(((v[2]-v[3])/2,v[2],v[3]) for v in D['vias']); print('  via ring',v)
# unplated or netless holes
for p in D['parts']:
    for q in p['pads']:
        if q['drill'][0] and not q['net']:
            c=Point(q['at']).buffer(max(q['drill'])/2) if q['drill'][0]==q['drill'][1] else box(q['at'][0]-q['drill'][0]/2,q['at'][1]-q['drill'][1]/2,q['at'][0]+q['drill'][0]/2,q['at'][1]+q['drill'][1]/2)
            m=9
            for l in ['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','B.Cu']:
                for n,k,g in items(l):
                    if g.distance(c)<m: m=g.distance(c); w=(l,n,k)
                for n,nm,g in fills(l):
                    if not g.is_empty and g.distance(c)<m: m=g.distance(c); w=(l,n,'fill')
            print('  hole without net',p['ref'],q['at'],q['drill'],'nearest copper',round(m,3),w)
