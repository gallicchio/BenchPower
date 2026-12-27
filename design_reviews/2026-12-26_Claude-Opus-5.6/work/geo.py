import json, math, os
from shapely.geometry import Polygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import affinity
D=json.load(open(os.environ.get('BOARD_JSON','board.json')))      # made by dump_board.py
PARTS={p['ref']:p for p in D['parts']}
def pg(pol):
    out=[]
    for rings in pol:
        if len(rings[0])<3: continue
        q=Polygon(rings[0],[r for r in rings[1:] if len(r)>2]); out.append(q if q.is_valid else q.buffer(0))
    return unary_union(out) if out else Polygon()
def tr(t): return LineString([t[2],t[3]]).buffer(t[4]/2) if t[2]!=t[3] else Point(t[2]).buffer(t[4]/2)
def items(layer):
    """(net, kind, geometry) of all copper on a layer, fills left out"""
    for t in D['tracks']:
        if t[1]==layer: yield t[0],'track',tr(t)
    for v in D['vias']: yield v[0],'via',Point(v[1]).buffer(v[2]/2)
def fills(layer):
    for n,l,name,p in D['zones']:
        if l==layer: yield n,name,pg(p)
def fabbox(p,what='F.Fab'):
    xs=[g for g in p['fab'] if g[0]==what]
    return box(min(min(g[1][0],g[2][0]) for g in xs),min(min(g[1][1],g[2][1]) for g in xs),max(max(g[1][0],g[2][0]) for g in xs),max(max(g[1][1],g[2][1]) for g in xs)) if xs else None
