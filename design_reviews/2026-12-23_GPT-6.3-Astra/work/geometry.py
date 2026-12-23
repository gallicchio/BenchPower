"""Plan-view checks on the filled board, units mm. No field or timing simulation."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import shapely as sh

b = json.loads((Path(__file__).resolve().parents[1]/'project/build/pi/board.json').read_text())
def fills(n, layer):
    for z in b['zones']:
        if z['net'] == n and z['layer'] == layer:
            for outer,*holes in z['polys']:
                yield sh.Polygon(outer,holes).buffer(0)

pads = defaultdict(list)
holes = defaultdict(list)
for p in b['pads']:
    if p['net']:
        pads[p['ref'],p['num']].append((p,sh.Polygon(p['poly']).buffer(0)))
        if p['drill'][0]:
            holes[p['net']].append((p['x'],p['y']))
for net,x,y,*_ in b['vias']:
    holes[net].append((x,y))

def nearest(n,x,y):
    return min((math.hypot(x-i,y-j),i,j) for i,j in holes[n])

def usb(n):
    return n.endswith(('_DP','_DM','_UDP','_UDM'))

planes = {}
for n in ['GND','PC_GND']:
    for ly in ['In1.Cu','In4.Cu']:
        ps=list(fills(n,ly))
        g=sh.union_all(ps)
        print(n,ly,'fill polygons',len(ps),'clean components',sh.get_num_geometries(g),'area',round(g.area,2))
        planes[n,ly]=g
    pins=sh.MultiPoint(holes[n])
    for ly in ['F.Cu','B.Cu','In2.Cu']:
        ps=list(fills(n,ly))
        no=[p for p in ps if not p.intersects(pins)]
        print(n,ly,'fill count',len(ps),'without direct hole center',len(no),'max area',round(max((p.area for p in no),default=0),3))
print('through grounds including pads',len(holes['GND']),len(holes['PC_GND']))

for (r,i),group in pads.items():
    p,poly=max(group,key=lambda t:t[1].area)
    if p['net']=='GND' and r.startswith('U') and (poly.area>=.85 or i in ('24','25','37','61') or r in ('U210','U220')):
        print('ground land',r,i,round(poly.area,3),'mm2: drilled pads',sum(bool(p['drill'][0]) for p,_ in group),
              'additional vias',sum(n=='GND' and poly.covers(sh.Point(x,y)) for n,x,y,*_ in b['vias']),
              'closest to center',round(nearest('GND',p['x'],p['y'])[0],3))
for r in ['C101','C102','C105','C106','C162','C233','C261','C3104','C3114','C3115','C3215','C3315','C3415']:
    p=pads[r,'2'][0][0]
    print('bypass',r,'ground pad center to nearest same ground hole',tuple(round(d,3) for d in nearest(p['net'],p['x'],p['y'])))

tr=defaultdict(list)
for n,l,x,y,u,v,w in b['tracks']:
    tr[n,l].append((sh.LineString([(x,y),(u,v)]),w))
lengths=defaultdict(Counter)
gaps=[]
for (n,l),lines in tr.items():
    if not usb(n):
        continue
    plane=planes['PC_GND' if n.startswith('PC_') else 'GND','In4.Cu' if l=='B.Cu' else 'In1.Cu']
    for line,w in lines:
        lengths[n][l]+=line.length
        for gap in sh.get_parts(line.difference(plane)):
            if gap.length>1e-5:
                gaps.append((round(gap.length,4),n,l,tuple(round(v,2) for v in gap.centroid.coords[0])))
for n,ls in sorted(lengths.items()):
    fields=['%s:%.2f'%(k,v) for k,v in ls.items()]
    unref=sum(t[0] for t in gaps if t[1]==n)
    print('USB',n,*fields,'outside reference centerline mm',round(unref,3))
print('longest individual gaps, incl antipads',*sorted(gaps,reverse=True)[:10],sep='\n')
ret=[]
for n,x,y,*_ in b['vias']:
    if usb(n):
        d,i,j=nearest('PC_GND' if n.startswith('PC_') else 'GND',x,y)
        ret.append((round(d,3),n,x,y,i,j))
print('USB signal vias',len(ret),'over 2 mm from return center',sum(d>2 for d,*_ in ret))
print(*sorted(ret,reverse=True),sep='\n')
for (r,i),group in pads.items():
    p=group[0][0]
    n=p['net']
    if r[0]=='R' and re.fullmatch('J[1-8]_D[PM]',n):
        d=min(seg.distance(sh.Point(p['x'],p['y'])) for seg,w in tr[n,'F.Cu'] if w==.22)
        print('tap center',r,n,'offset',round(d,3))
def front(n):
    lands=[poly for group in pads.values() for p,poly in group if p['net']==n and 'F.Cu' in p['layers']]
    return sh.union_all([*lands,*fills(n,'F.Cu'),*[s.buffer(w/2) for s,w in tr[n,'F.Cu']]])
for suffix,control in [('5V','FB_5V'),('3V3','FB_3V3')]:
    print('front gap SW to FB',suffix,round(front('SW_'+suffix).distance(front(control)),3))
for k in range(1,5):
    ctrl=front(f'S{k}_CP')
    sw=sh.union_all([front(f'S{k}_SW{i}') for i in (1,2)])
    print('SUP',k,'front SW to COMP / ISP pin / ISN pin',*[round(sw.distance(x),3) for x in
          [ctrl,pads[f'U3{k}00','12'][0][1],pads[f'U3{k}00','13'][0][1]]])
for n in ['I2CA_SCL','I2CA_SDA','I2CB_SCL','I2CB_SDA',*[f'S{i}_{s}' for i in range(1,5) for s in ['SDA','SCL']]]:
    print(n,round(sum(x.length for (m,l),lines in tr.items() if m==n for x,w in lines),2),'mm',len(holes[n]),'drills')

for (net,l),poly in planes.items():
    for d in [.1,.25,.5]:
        areas=sorted((p.area for p in sh.get_parts(poly.buffer(-d,quad_segs=4))),reverse=True)
        print('erode',net,l,d,'mm: main and next 3 areas',*[round(a,2) for a in areas[:4]])

caps=[]
for (r,i),group in pads.items():
    p,poly=group[0]
    if r.startswith('C') and p['net'] in ('GND','PC_GND'):
        d,_,_=nearest(p['net'],p['x'],p['y'])
        caps.append((round(d,3),r))
print('grounded capacitor pads',len(caps),'over 1 mm from hole center',sum(d>1 for d,r in caps),'largest',sorted(caps,reverse=True)[:8])

for l in b['layers']:
    shapes=[]
    for (r,i),group in pads.items():
        for p,poly in group:
            if l in p['layers']:
                shapes.append((p['net'],r+'.'+i,poly))
    for n,x,y,d,w,*_ in b['vias']:
        shapes.append((n,'via',sh.Point(x,y).buffer(w/2,16)))
    for (n,ly),lines in tr.items():
        if l==ly:
            shapes.extend((n,'track',seg.buffer(w/2,16)) for seg,w in lines)
    if not shapes:
        continue
    polys=[p for n,r,p in shapes]
    tree=sh.STRtree(polys)
    ii,jj=tree.query(polys,predicate='dwithin',distance=.16)
    close=[(round(polys[i].distance(polys[j]),5),*shapes[i][:2],*shapes[j][:2]) for i,j in zip(ii,jj) if i<j and shapes[i][0]!=shapes[j][0]]
    print('pad/trace/via minimum (no fills)',l,min(close,default='>.16'))
    if l=='F.Cu':
        for n in ['SW_5V','SW_3V3','S1_SW1','S1_SW2','S1_VCC','S1_CP','LX_M','LX_P1','LX_P2']:
            shape=front(n)
            print('front',n,round(shape.area,2),'mm2',tuple(round(v,3) for v in shape.bounds))
        for tag,regex in [('power',r'(?:SW_|S\d_SW|LX_)'),('clock',r'.*(?:XI|XO|XIN|XOUT|MCLK|ADC_CK)')]:
            targets=[t for t in shapes if re.match(regex,t[0])]
            idx=sh.STRtree([p for n,r,p in targets])
            hits=[]
            for n,r,p in shapes:
                if usb(n):
                    m,other,q=targets[idx.nearest(p)]
                    hits.append((round(q.distance(p),4),n,r,m,other,tuple(round(x,3) for x in p.bounds)))
            print('USB nearest',tag,'pad/trace/via (no fills)',*sorted(hits)[:3])
