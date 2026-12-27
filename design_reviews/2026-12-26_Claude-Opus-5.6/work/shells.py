from geo import *
F=[(n,k,g) for n,k,g in items('F.Cu')]; Z=list(fills('F.Cu'))
for ref in ['J1100','J1200','J1300','J1400','J1500','J100','J2100','J2800','J3100','J3101','J200','J300','J301','J350','J351','J500','J720','J721','J600','J601','J700']:
    p=PARTS.get(ref)
    if not p: print(ref,'-'); continue
    b=fabbox(p); own={q['net'] for q in p['pads']}|{'GND','PC_GND'}
    print(ref,p['value'],p['fp'],'body',[round(x,2) for x in b.bounds])
    seen={}
    for n,k,g in F+[(n,'fill',g) for n,_,g in Z]:
        if n in own: continue
        i=g.intersection(b)
        if i.area>1e-4: seen.setdefault((n,k),[0,None]); seen[n,k][0]+=i.area; seen[n,k][1]=[round(x,2) for x in i.centroid.coords[0]]
    for k,v in seen.items(): print('     ',k,'%.2f mm2'%v[0],v[1])
