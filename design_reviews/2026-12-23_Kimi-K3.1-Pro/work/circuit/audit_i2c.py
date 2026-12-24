#!/usr/bin/env python3
import json,re
from collections import defaultdict
D=json.load(open('work/circuit/netlist.json'))
C=D['components']
def nodes(ref,pin=None):
    return [n for n in D['nodes'] if n['ref']==ref and (pin is None or n['pinfunction']==pin)]
def one(ref,pin):
    n=nodes(ref,pin)
    assert len(n)==1,(ref,pin,n)
    return n[0]
def level(net):
    if net=='GND': return 'GND'
    if net=='3V3': return 'VS'
    if net.endswith('_SDA'): return 'SDA'
    if net.endswith('_SCL'): return 'SCL'
    raise ValueError(net)
addrmap={'GND':{'GND':0x40,'VS':0x41,'SDA':0x42,'SCL':0x43},'VS':{'GND':0x44,'VS':0x45,'SDA':0x46,'SCL':0x47},'SDA':{'GND':0x48,'VS':0x49,'SDA':0x4A,'SCL':0x4B},'SCL':{'GND':0x4C,'VS':0x4D,'SDA':0x4E,'SCL':0x4F}}
rows=[]
for r,c in C.items():
    if c['value']=='INA226':
        a0=level(one(r,'A0')['net']); a1=level(one(r,'A1')['net'])
        addr=addrmap[a1][a0]
        bus=one(r,'SDA')['net'][3]
        rows.append((bus,addr,r,c['value'],f'A1={a1},A0={a0}',one(r,'A1')['line'],one(r,'A0')['line']))
    elif c['value']=='TCA6416A':
        strap=one(r,'ADDR')['net']; addr=0x20+(strap=='3V3')
        bus=one(r,'SDA')['net'][3]
        rows.append((bus,addr,r,c['value'],f'ADDR={strap}',one(r,'ADDR')['line'],one(r,'ADDR')['line']))
    elif c['value']=='TCA9539':
        a0=one(r,'A0')['net']; a1=one(r,'A1')['net']; addr=0x74+2*(a1=='3V3')+(a0=='3V3')
        bus=one(r,'SDA')['net'][3]
        rows.append((bus,addr,r,c['value'],f'A1={a1},A0={a0}',one(r,'A1')['line'],one(r,'A0')['line']))
    elif c['value']=='TPS55288':
        base=int(re.search(r'\d+',r).group())
        md=one(r,'MODE')['net']
        resistors=[x for x in D['nets'][md]['nodes'] if x['ref'].startswith('R')]
        assert len(resistors)==1
        rv=C[resistors[0]['ref']]['value']
        addr={'6k19':0x74,'24k9':0x75}[rv]
        # The drain of either isolation FET identifies the main bus.
        q=[x for x in D['nodes'] if x['ref'] in (f'Q{n}102',f'Q{n}103') and x['pinfunction']=='D']
        bus=q[0]['net'][3]
        rows.append((bus,addr,r,c['value'],f'MODE={md},R={rv}',one(r,'MODE')['line'],resistors[0]['line']))
bybus=defaultdict(list)
for row in rows: bybus[row[0]].append(row)
for bus in sorted(bybus):
    print('BUS',bus)
    seen={}
    for _,addr,r,val,strap,l1,l2 in sorted(bybus[bus],key=lambda x:(x[1],x[2])):
        print(f'  0x{addr:02X} {r:5s} {val:12s} {strap:24s} netlist:{l1},{l2}')
        if addr in seen: print('    COLLISION with',seen[addr])
        seen[addr]=r
print('devices',len(rows),'collisions checked per bus')
for bus in ('A','B'):
    for w in ('SDA','SCL'):
        net=f'I2C{bus}_{w}'
        r=[x for x in D['nets'][net]['nodes'] if x['ref'].startswith('R') and C[x['ref']]['value']=='1k']
        print(net,'pullups',[(x['ref'],x['line']) for x in r])
print('Worst-case low sink at 3.446652 V, 0.4 V VOL, 1k-1%:',(3.446652-.4)/990,'A')
print('Estimated 200 pF rise at 1k:',.8473*1000*200e-12,'s; at 1.1k:',.8473*1100*200e-12,'s')
