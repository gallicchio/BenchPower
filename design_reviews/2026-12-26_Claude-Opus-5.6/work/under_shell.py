# copper on the front of any net but the shell's own under each USB-C socket's body, the socket's own nets included, and what is printed over it
from geo import *
for ref in ('J100','J1500','J1600','J1700','J1800'):
    p=PARTS[ref]; body=fabbox(p); shell='PC_GND' if ref=='J100' else 'GND'
    pads=unary_union([Point(q['at']).buffer(.01) for q in p['pads']])
    pins=[q for q in p['pads'] if q['num'] not in ('SH','S1','') and not q['drill'][0]]
    out={}
    for n,k,g in list(items('F.Cu'))+[(n,'fill',g) for n,_,g in fills('F.Cu')]:
        if n!=shell and body.intersects(g):
            a=g.intersection(body); out.setdefault((n,k),[]).append(a)
    print(ref,[round(x,2) for x in body.bounds],'pins at',sorted({(round(q['at'][0],2),round(q['at'][1],2)) for q in pins})[:2])
    for (n,k),gs in sorted(out.items()):
        u=unary_union(gs); print('   ',n,k,'%.2f mm2'%u.area,[round(x,2) for x in u.bounds])
