#!/usr/bin/env python3
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NETFILE = ROOT / 'project/hardware/checks/netlist.net'
text = NETFILE.read_text()
tokens = []
line = 1
for m in re.finditer(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
    tokens.append((m.group(0), text.count('\n', 0, m.start()) + 1))

def parse_one(i=0):
    tok, ln = tokens[i]
    assert tok == '(', (i, tok)
    out = []
    i += 1
    while tokens[i][0] != ')':
        if tokens[i][0] == '(':
            node, i = parse_one(i)
            out.append(node)
        else:
            out.append((tokens[i][0], tokens[i][1]))
            i += 1
    return {'line': ln, 'items': out}, i + 1

root, end = parse_one()
assert end == len(tokens), (end, len(tokens))

def atom(x):
    return x[0] if isinstance(x, tuple) else None

def children(n, key=None):
    return [x for x in n['items'] if isinstance(x, dict) and (key is None or atom(x['items'][0]) == key)]

def child(n, key):
    c = children(n, key)
    return c[0] if c else None

def val(n, key):
    c = child(n, key)
    if not c or len(c['items']) < 2:
        return None
    v = c['items'][1]
    return atom(v).strip('"') if isinstance(v, tuple) else None

def section(name):
    return next(x for x in children(root) if atom(x['items'][0]) == name)

components = {}
for c in children(section('components'), 'comp'):
    ref = val(c, 'ref')
    sheetfile = None
    for p in children(c, 'property'):
        if val(p, 'name') == 'Sheetfile':
            sheetfile = val(p, 'value')
    components[ref] = {'ref': ref, 'value': val(c, 'value'), 'line': c['line'],
                       'sheetfile': sheetfile, 'footprint': val(c, 'footprint')}

pins = {}
for lp in children(section('libparts'), 'libpart'):
    part = val(lp, 'part')
    pp = child(lp, 'pins')
    pins[part] = {val(p, 'num'): {'name': val(p, 'name'), 'type': val(p, 'type'), 'line': p['line']}
                  for p in children(pp, 'pins') if False} if False else {}
    if pp:
        pins[part] = {val(p, 'num'): {'name': val(p, 'name'), 'type': val(p, 'type'), 'line': p['line']}
                      for p in children(pp, 'pin')}

nets = {}
allnodes = []
for n in children(section('nets'), 'net'):
    name = val(n, 'name')
    nets[name] = {'line': n['line'], 'nodes': []}
    for nd in children(n, 'node'):
        ref, pin = val(nd, 'ref'), val(nd, 'pin')
        pn = val(nd, 'pinfunction')
        if pn:
            pn = re.sub(r'_' + re.escape(pin) + r'$', '', pn)
        rec = {'ref': ref, 'pin': pin, 'pinfunction': pn, 'pintype': val(nd, 'pintype'),
               'line': nd['line'], 'net': name, 'netline': n['line'],
               'value': components.get(ref, {}).get('value')}
        nets[name]['nodes'].append(rec)
        allnodes.append(rec)

out = {'components': components, 'pins': pins, 'nets': nets, 'nodes': allnodes}
(ROOT / 'netlist.json').write_text(json.dumps(out, indent=1))
from collections import Counter, defaultdict
cnt = Counter(c['value'] for c in components.values())
for value, number in sorted(cnt.items()):
    if any(ref.startswith(('U', 'X', 'D')) for ref, c in components.items() if c['value'] == value):
        refs = [r for r, c in components.items() if c['value'] == value]
        print(f'{value:22s} {number:3d} {" ".join(refs)}')
print(f'components={len(components)} nets={len(nets)} nodes={len(allnodes)} libparts={len(pins)}')
