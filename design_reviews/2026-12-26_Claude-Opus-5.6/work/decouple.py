from geo import *
import re
GN={'GND','PC_GND'}
by={}
for n,k,g in items('F.Cu'): by.setdefault(n,[]).append(g)
for n,_,g in fills('F.Cu'): by.setdefault(n,[]).append(g)
pads=[]
for p in D['parts']:
    for q in p['pads']:
        if 'F.Cu' in q['shape'] and q['net']:
            g=pg(q['shape']['F.Cu']); pads.append((p,q,g)); by.setdefault(q['net'],[]).append(g)
isl={}
def islands(n):
    if n not in isl:
        u=unary_union([g.buffer(0.002) for g in by[n]]); isl[n]=list(u.geoms) if u.geom_type=='MultiPolygon' else [u]
    return isl[n]
def on(n,g):
    for i,k in enumerate(islands(n)):
        if k.intersects(g): return i
caps={}
for p in D['parts']:
    if p['ref'][0]=='C':
        ns=[q['net'] for q in p['pads']]
        for q in p['pads']:
            o=[x for x in ns if x!=q['net']]
            if o and o[0] in GN and q['net'] not in GN: caps.setdefault(q['net'],[]).append((p,q,pg(q['shape']['F.Cu'])))
import sys
rows=[]
for p,q,g in pads:
    if p['ref'][0]!='U' or q['net'] in GN or q['net'] not in caps: continue
    l=sorted(((round(c.distance(g),2),cp['ref'],cp['value'],on(q['net'],c)==on(q['net'],g)) for cp,cq,c in caps[q['net']]),key=lambda x:x[0])
    j=[x for x in l if x[3]]
    rows.append((p['value'],p['ref'],q['num'],q['net'],l[0],j[0] if j else None,len([x for x in l if x[0]<5])))
from itertools import groupby
rows.sort(key=lambda r:(r[0],str(r[2]),r[4][0]))
for (v,num),g in groupby(rows,key=lambda r:(r[0],str(r[2]))):
    g=list(g); w=max(g,key=lambda r:r[4][0]); wj=[r for r in g if r[5] is None]
    jj=max((r for r in g if r[5]),key=lambda r:r[5][0],default=None)
    print('%-14s pin %-3s n=%-2d worst nearest: %s %s %s | worst joined on the front: %s | not joined on the front: %s'%(v,num,len(g),w[1],w[3],w[4][:3],(jj[1],)+jj[5][:3] if jj else None,[r[1] for r in wj]))
