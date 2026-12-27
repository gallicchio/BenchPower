from geo import *
H=[p for p in D['parts'] if p['ref'][0]=='H']
for l in ['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','B.Cu']:
    IT=[(n,k,g) for n,k,g in items(l)]+[(n,'fill',g) for n,_,g in fills(l)]+[(q['net'],p['ref'],pg(q['shape'][l])) for p in D['parts'] for q in p['pads'] if l in q['shape'] and q['net']]
    for h in H:
        c=Point(h['at']); a=min(((round(g.distance(c),2),n,k) for n,k,g in IT if n!='GND' and not g.is_empty),default=None); b=min((round(g.distance(c),2),n,k) for n,k,g in IT if not g.is_empty)
        print(l,h['ref'],'other nets',a,'any',b)
