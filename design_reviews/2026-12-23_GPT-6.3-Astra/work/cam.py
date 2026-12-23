"""Read this KiCad export, not a general-purpose Gerber interpreter."""
from collections import Counter
from pathlib import Path
import json
import re
import zipfile

import shapely as sh
from shapely.affinity import rotate, translate

project = Path(__file__).resolve().parents[1]/'project'
board = json.loads((project/'build/pi/board.json').read_text())
z = zipfile.ZipFile(next((project/'mfg/release').glob('*gerbers.zip')))
assert z.testzip() is None

def read(suffix):
    return z.read('BenchPower-'+suffix).decode()

def key(x, y, a, b):
    return tuple(round(u*1000) for u in (x, y, a, b))

expected = Counter(key(x,y,d,d) for _,x,y,d,*_ in board['vias'])
for pad in board['pads']:
    a,b=pad['drill']
    if a:
        # PI exports drill in local axes. These oblong drills follow the placed oval lands.
        w,h=[max(v)-min(v) for v in zip(*pad['poly'])]
        if (a-b)*(w-h)<0:
            a,b=b,a
        expected[key(pad['x'],pad['y'],a,b)]+=1
actual = Counter()
for kind in ['PTH','NPTH']:
    drills = {}
    count = Counter()
    for line in read(kind+'.drl').splitlines():
        if line.startswith('T'):
            if 'C' in line:
                num,dia=line.split('C')
                drills[num]=float(dia)
            else:
                tool=line
        elif line.startswith('X'):
            d=drills[tool]
            hits=[(float(x),150-float(y)) for x,y in re.findall(r'X([\d.]+)Y([\d.]+)',line)]
            (x,y),(a,b)=hits[0],hits[-1]
            actual[key((x+a)/2,(y+b)/2,d+abs(x-a),d+abs(y-b))]+=1
            count[tool,'slot' if len(hits)==2 else 'round']+=1
    print(kind,count)
holes=Counter(actual)
for hit in expected:
    common=min(expected[hit],holes[hit])
    holes[hit]-=common
corrections=0
for x,y,a,b in (expected-actual).elements():
    matches=[k for k,n in holes.items() if n and k[2:]==(a,b) and abs(k[0]-x)<=1 and abs(k[1]-y)<=1]
    assert len(matches)==1,(x,y,a,b)
    holes[matches[0]]-=1
    corrections+=1
assert not +holes
print('drills including slots, same dimensions and centers within 1 um',actual.total(),'needing rounding allowance',corrections)
print('min trace',min(t[-1] for t in board['tracks']),'vias (drill,land)',Counter(tuple(t[3:5]) for t in board['vias']))

cu=read('F_Cu.gbr')
idx={}
for f in cu.splitlines():
    if f.startswith('%TO.P,'):
        pin=tuple(f[6:-2].split(',')[:2])
    elif f.startswith('%TD'):
        pin=None
    elif f.startswith('X') and f.endswith('D03*') and pin:
        x,y=map(int,re.fullmatch(r'X(-?\d+)Y(-?\d+)D03\*',f).groups())
        idx.setdefault(pin,[]).append((x/1e6,150-y/1e6))

def flashed(p):
    return any(abs(p['x']-x)<.001 and abs(p['y']-y)<.001 for x,y in idx.get((p['ref'],p['num']),()))

numbered=[p for p in board['pads'] if p['num']]
missing=[(p['ref'],p['num']) for p in numbered if not flashed(p)]
print('front copper, numbered pads',len(numbered),'not at named D03 flash (incl region draws)',len(missing),missing[:12])

def coordinates(a):
    return list(zip(a[::2],a[1::2]))

def aperture(name,w):
    if name=='C':
        return sh.Point(0,0).buffer(w[0]/2,32)
    if name=='R':
        return sh.box(-w[0]/2,-w[1]/2,w[0]/2,w[1]/2)
    if name=='O':
        a,b=w
        u,v=max(0,a-b)/2,max(0,b-a)/2
        return sh.LineString([(-u,-v),(u,v)]).buffer(min(a,b)/2,32)
    if name=='RoundRect':
        assert w[-1]==0
        return sh.Polygon(coordinates(w[1:-1])).buffer(w[0],32)
    return rotate(macros[name],w[0],origin=(0,0))

for side in ['F','B']:
    mask=read(side+'_Mask.gbr')
    assert '%LPC' not in mask and '%FSLAX46Y46*%' in mask
    macros={n:sh.Polygon(coordinates(list(map(float,xy.split(','))))) for n,xy in
            re.findall(r'%AM(FreePoly\d+)\*\n4,1,\d+,(.*),\$1\*%',mask)}
    defs={int(i):aperture(k,list(map(float,s.split('X')))) for i,k,s in
          re.findall(r'%ADD(\d+)([a-zA-Z]\w*),([-.0-9X]+)\*%',mask)}
    parts=[]
    region=None
    for line in mask.splitlines():
        if line=='G36*':
            region=[]
        elif line=='G37*':
            parts.append(sh.Polygon(region).buffer(0))
            region=None
        elif line.startswith('D'):
            tool=int(line[1:-1])
        elif line.startswith('X'):
            x,y,mode=map(int,re.fullmatch(r'X(-?\d+)Y(-?\d+)D0(\d)\*',line).groups())
            if mode==3:
                parts.append(translate(defs[tool],x/1e6,y/1e6))
            else:
                region.append((x/1e6,y/1e6))
    openings=sh.get_parts(sh.union_all(parts))
    tree=sh.STRtree(openings)
    pairs=tree.query(openings,predicate='dwithin',distance=.151)
    gaps=sorted((round(openings[i].distance(openings[j]),6),i,j) for i,j in zip(*pairs) if i<j)
    print(side,len(parts),'flashes/regions,',len(openings),'distinct mask openings; gaps <=.151 mm',Counter(x for x,*_ in gaps).most_common(12))
    for g,i,j in gaps[:3]:
        a,b=(openings[k].centroid for k in (i,j))
        print('min gaps',g,tuple(round(v,4) for v in [a.x,150-a.y,b.x,150-b.y]))
    if side=='F':
        shapes=[sh.Polygon([(x,150-y) for x,y in p['poly']]).buffer(0) for p in numbered]
        landtree=sh.STRtree(shapes)
        n=0
        bridges=[]
        for opening in openings:
            pins=[numbered[i] for i in landtree.query(opening,predicate='intersects') if opening.intersection(shapes[i]).area>.0001]
            if len({p['net'] for p in pins})>1:
                bridges.append([(p['ref'],p['num']) for p in pins])
            if pins:
                n+=1
        print('overlapping numbered pad',n,'openings spanning unlike pad nets',len(bridges),bridges[:6])
