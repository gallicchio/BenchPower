"""Check release against placed pads, by reference. Test rotation separately from origin."""
import csv
import json
from math import radians, cos, sin
from collections import Counter, defaultdict
from pathlib import Path
import re
from parts import parts

here = Path(__file__).resolve().parent
mfg = here.parent/'project/mfg'
lands = json.loads((mfg/'jlc_footprint_cache.json').read_text())

def rows(name):
    with (mfg/'release'/f'BenchPower_revA_{name}.csv').open() as f:
        yield from csv.DictReader(f)

def read_cpl(name):
    result = {}
    for row in rows('cpl_'+name):
        ref=row['Designator']
        assert ref not in result and row['Layer']=='Top'
        result[ref]=(float(row['Mid X'][:-2]),150-float(row['Mid Y'][:-2]),float(row['Rotation'])%360)
    return result

def numbered(pads):
    groups=defaultdict(list)
    for n,x,y in pads:
        if n:
            groups[n].append(complex(x,y))
    return {n:p[0] for n,p in groups.items() if len(p)==1}

def cached(code):
    for obj in lands.get(code,{}).get('result',[]):
        if obj['docType']!=4:
            continue
        nodes=re.findall(r'<g c_partid="part_pad"[^>]+>', obj['svg'])
        attrs=[dict(re.findall(r'(\w+)="([^"]*)"', node)) for node in nodes]
        return numbered((a['number'],*[float(v)*.254 for v in a['c_origin'].split(',')]) for a in attrs)
    return {}

def rotation(a,b):
    common=a.keys() & b.keys()
    if len(common)<2:
        return None
    def center(p):
        mean=sum(p[n] for n in common)/len(common)
        return {n:p[n]-mean for n in common}
    a,b=center(a),center(b)
    def cost(angle):
        turn=complex(cos(radians(angle)),-sin(radians(angle)))
        return max(abs(a[n]-b[n]*turn) for n in common)
    angle=min(range(0,360,90),key=cost)
    return angle,round(cost(angle),3),len(common)

bom={}
for row in rows('bom'):
    for r in row['Designator'].split(','):
        assert r not in bom
        code=row['JLCPCB Part #']
        item=parts[r]
        alias=(item['fp'],row['Footprint'],code)==('C_0402_RPi_wide','C_0402_1005Metric','C23733')
        if alias:
            print('BOM combines 0402 lands:',r)
        assert (item['fp']==row['Footprint'] or alias) and item['v']==row['Comment'],(r,row['Footprint'],item['fp'])
        assert not item['code'] or item['code']==code,(r,item['code'],code)
        bom[r]=code
native=read_cpl('kicad_native')
upload=read_cpl('jlcpcb_upload')
assert parts.keys()==bom.keys()==native.keys()==upload.keys()
print(len(bom),'placements,',len(set(bom.values())),'codes')
results=Counter()
corrections=defaultdict(list)
with (here/'ones.csv').open('w') as f:
    out=csv.writer(f,lineterminator='\n')
    out.writerow(['ref','part','code','pin','net','x','y','board_deg','upload_deg','fit_deg','max_residual_mm','points'])
    for r,d in sorted(parts.items()):
        x,y,phi=native[r]
        assert abs(x-d['xy'][0])<.0002 and abs(y-d['xy'][1])<.0002 and phi==d['rot']%360,(r,native[r],d['xy'])
        u,v,angle=upload[r]
        if abs(x-u)>.0002 or abs(y-v)>.0002:
            corrections[bom[r]].append(r)
        first,=[p for p in d['pads'] if p[0] in ('1','A1')]
        local=numbered((pn,i,j) for pn,_,i,j in d['pads'])
        fit=rotation(local,cached(bom[r]))
        out.writerow([r,d['v'],bom[r],*first,int(phi),int(angle),*(fit or ('','',''))])
        if not fit:
            results['no comparable pair',d['v']]+=1
        elif fit[0]!=angle:
            results['different',d['v'],int((angle-fit[0])%360)]+=1
        elif fit[1]>.5:
            results['residual over .5',d['v'],fit[1]]+=1
        else:
            results['agreement',]+=1
print('Translated:',sum(map(len,corrections.values())),{k:len(v) for k,v in corrections.items()})
for k,n in results.most_common():
    print(n,*k)
