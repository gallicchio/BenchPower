import json,sys
A,B=(json.load(open(f)) for f in sys.argv[1:3])      # two dumps by dump_board.py
from collections import Counter
k=lambda x: json.dumps(x)
for f in ('tracks','vias'):
    a,b=Counter(map(k,A[f])),Counter(map(k,B[f])); print(f,sum(a.values()),sum(b.values()),'only old',list((a-b))[:12],'only new',list((b-a))[:12])
pa={p['ref']:p for p in A['parts']}; pb={p['ref']:p for p in B['parts']}
print('parts',len(pa),len(pb),'only old',sorted(set(pa)-set(pb)),'only new',sorted(set(pb)-set(pa)),'changed',[(r,pa[r]['value'],pb[r]['value'],pa[r]['at'],pb[r]['at']) for r in sorted(set(pa)&set(pb)) if (pa[r]['value'],pa[r]['at'],pa[r]['rot'],[(q['num'],q['net'],q['at'],q['shape']) for q in pa[r]['pads']])!=(pb[r]['value'],pb[r]['at'],pb[r]['rot'],[(q['num'],q['net'],q['at'],q['shape']) for q in pb[r]['pads']])])
ta=Counter((t[0],t[1],tuple(t[2])) for t in A['texts'] if 'Silk' in t[0]); tb=Counter((t[0],t[1],tuple(t[2])) for t in B['texts'] if 'Silk' in t[0])
print('silk only old',sorted((ta-tb))[:40]); print('silk only new',sorted((tb-ta))[:40])
def area(D):
    c=Counter()
    for n,l,name,polys in D['zones']:
        for rings in polys:
            for i,r in enumerate(rings):
                s=abs(sum(r[j][0]*r[(j+1)%len(r)][1]-r[(j+1)%len(r)][0]*r[j][1] for j in range(len(r))))/2; c[l,n]+= -s if i else s
    return c
x,y=area(A),area(B); print({k:(round(x[k],1),round(y[k],1)) for k in set(x)|set(y) if abs(x[k]-y[k])>.3})
