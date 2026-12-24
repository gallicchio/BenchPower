#!/usr/bin/env python3
import json, sys
D=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'work/circuit/netlist.json'))
for net in sys.argv[2:]:
    n=D['nets'][net]
    print(f'NET {net} netlist.net:{n["line"]}')
    for x in sorted(n['nodes'],key=lambda x:(x['ref'],x['pin'])):
        print(f'  {x["ref"]}.{x["pin"]} {x["pinfunction"] or ""} {x["value"]} line {x["line"]}')
