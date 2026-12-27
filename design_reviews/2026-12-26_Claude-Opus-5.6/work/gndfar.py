# the point of each ground pour (F.Cu, B.Cu) that is farthest from a ground via or a ground plated hole
from geo import *
import numpy as np
from scipy.spatial import cKDTree
import shapely
V=[v[1] for v in D['vias'] if v[0]=='GND']+[q['at'] for p in D['parts'] for q in p['pads'] if q['net']=='GND' and q['drill'][0]]
T=cKDTree(np.array(V))
xs,ys=np.meshgrid(np.arange(.5,199.6,.4),np.arange(.5,149.6,.4)); P=np.c_[xs.ravel(),ys.ravel()]
for l in ('F.Cu','B.Cu','In2.Cu'):
    g=unary_union([g for n,_,g in fills(l) if n=='GND']); shapely.prepare(g)
    m=shapely.contains_xy(g,P[:,0],P[:,1]); d,_=T.query(P[m]); q=P[m]; o=np.argsort(-d); got=[]
    for i in o:
        if all(np.hypot(*(q[i]-a[1]))>8 for a in got): got.append((round(float(d[i]),1),q[i]))
        if len(got)==6: break
    print(l,'ground: over 4 mm from a via: %.1f %% of the pour; farthest'%(100*np.mean(d>4)),[(a,[round(float(x),1) for x in b]) for a,b in got])
