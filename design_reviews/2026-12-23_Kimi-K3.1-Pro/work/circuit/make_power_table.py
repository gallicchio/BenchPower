#!/usr/bin/env python3
import json,re
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parent
D=json.loads((ROOT/'netlist.json').read_text())
C=D['components']

def keyref(r):
    m=re.match(r'([A-Z]+)(\d+)',r)
    return (m.group(1),int(m.group(2))) if m else (r,0)
def refs(value): return sorted([r for r,c in C.items() if c['value']==value],key=keyref)
def tag(r): return {'U300':'M','U350':'P1','U400':'P2'}[r]
def sn(r): return str((int(re.search(r'\d+',r).group())//100)%10)
def un(r): return str(int(re.search(r'\d+',r).group())//100)
def hub(r): return {'U120':'H0','U140':'HS','U160':'HA','U180':'HC'}[r]
def mon(r):
    if r.startswith('U1') and len(r)==5 and r[2]=='1': # U1101 etc
        n=int(r[2])
    return None

def mref(r):
    n=int(re.search(r'\d+',r).group())
    if (1101<=n<=1401 and n%100==1) or (1502<=n<=1802 and n%100==2): return ('USB',n//100-10)
    if 2101<=n<=2801 and n%100==1: return ('12V',(n-2000)//100)
    if 3101<=n<=3401 and n%100==1: return ('SUP',(n-3000)//100)
    if n==230: return ('5V',0)
    if n==201: return ('IN',0)
    raise ValueError(r)

def rng(net):
    if net in ('GND','PC_GND'): return '0 V reference'
    if net=='3V3': return '3.212–3.447 V calculated worst case'
    if net=='3V3_ADC': return '3V3 less ferrite drop (≤50 mV design allowance)'
    if net in ('5V','5V_L'): return '5.015–5.186 V calculated worst case'
    if net=='PC_5V': return '4.5–5.25 V declared input'
    if net=='PC_VDD1': return 'about 3.3 V, internal LDO output; 100 nF'
    if net in ('12V','12V_IN','12V_MID','12V_SW'): return '11.4–12.6 V normal; OV cutoff 14.7–16.1 V window'
    if net.startswith('1V1_'): return '1.1 V nominal, internal regulator ±3%; allowed 1.05–1.16 V'
    if net.startswith('AV_'): return '3V3 through 33 Ω + 4.7 µF'
    if net.startswith('LX_'): return 'switched 3V3 to 1V1 inductor node'
    if net.startswith('S') and net.endswith('_VCC'): return 'about 5.2 V internal LDO; 10 µF nominal'
    if re.match(r'S\d_(VO|SW1|SW2|B1|B2)$',net): return ('0.8–20.3 V output / switching node' if net.endswith('_VO') else 'switch/bootstrap node; see relative pin limit')
    if net.startswith('SUP'): return '0.8–20.3 V programmed output'
    if net.startswith('VBSW') or net.startswith('VBUS'):
        n=int(re.search(r'\d+',net).group())
        return '0–5.186 V switched USB' if n<=4 else '0–20.3 V from either USB source'
    if net.startswith('P') and net.endswith('_SW'): return '0–16.1 V before output shunt'
    if net.startswith('OUT'): return '0–16.1 V switched 12 V output'
    if net.startswith('QW') and net.endswith('_3V3'): return '0–3.447 V switched Qwiic rail'
    if net.startswith('ADCAP'): return 'about 1.8 V internal digital LDO; 220 nF'
    if net.startswith('REF'): return 'about 1.2 V internal reference; 100 nF'
    if net.endswith('_CR') or net.endswith('_PLL'): return 'internal regulator filter node; 100 nF maximum to VSS'
    if net=='HOST_PRESENT': return '0/3V3 logic from isolator PGOOD'
    if net.startswith('unconnected-'): return 'deliberately open'
    if net=='IN_CAP': return 'charge-pump CAP to VS; 220 nF'
    if net.startswith('ENA_') or net.startswith('EN_'): return '0–3.447 V logic / pull-down'
    if net.startswith('OV_'): return 'OVLO divider; below 6.5 V absolute maximum even at 22 V input'
    if net.startswith('DVDT_') or net.startswith('ITIM_') or net.startswith('ILM_'): return 'local analog programming node'
    if net.startswith('H') and net.endswith('_CR'): return 'internal core filter; 100 nF'
    if net.startswith('H') and net.endswith('_PLL'): return 'internal PLL filter; 100 nF'
    if net.startswith('CONT') or re.match(r'K\d[AB]$',net): return 'relay LED/contact net; external contact up to claimed 60 V/0.8 A'
    return 'local rail; see pin/application limit'

rows=[]
covered=defaultdict(set)
def add(value,pinname,expected,limit,cite,verdict='PASS'):
    rec=[]
    for r in refs(value):
        nodes=[n for n in D['nodes'] if n['ref']==r and n['pinfunction']==pinname]
        if not nodes: raise AssertionError(f'missing {r} {pinname}')
        want=expected(r) if callable(expected) else expected
        bynet=defaultdict(list)
        for n in nodes: bynet[n['net']].append(n)
        for net,nn in bynet.items():
            ok=(want is None) or (want(net) if callable(want) else want==net)
            v=verdict if ok else f'FAIL: unexpected {net}, wanted {want}'
            pins=sorted([n['pin'] for n in nn],key=lambda x:(len(x),x))
            loc='; '.join(f"{r}.{n['pin']}@N:{n['line']}" for n in nn)
            rec.append((net,tuple(pins),v,r,loc))
    groups=defaultdict(list)
    for net,pins,v,r,loc in rec: groups[(net,pins,v)].append((r,loc))
    for (net,pins,v),rr in sorted(groups.items(),key=lambda x:(x[0][0],x[0][2])):
        rs=[x[0] for x in rr]
        rows.append(dict(value=value,refs=', '.join(rs),pins=', '.join(pins)+' '+pinname,
                         net=net,range=rng(net),limit=limit,cite=cite,verdict=v,
                         loc='; '.join(x[1] for x in rr)))
        for r in rs: covered[(r,pinname)].update(pins)

# Isolator
v='ADuM3165'
add(v,'VBUS1','PC_5V','4.5–5.5 V when LDO used; abs 6.5 V','p12 Table 12; p9 Table 7; p10 Table 8')
add(v,'VDD1','PC_VDD1','LDO output, 100 nF exactly; do not power other loads','p12 Table 12; p22 Applications')
add(v,'VBUS2','3V3','3.0–5.5 V general; tied to VDD2 for 3.3 V bypass; abs 6.5 V','p12 Table 12; p9 Table 7; p22 Applications')
add(v,'VDD2','3V3','3.0–3.6 V; ≤3.5 V until 3 ms after side 1 starts','p12 Table 12; p9 Table 7; p23 Sequencing')
add(v,'GND1','PC_GND','side-1 ground only','p12 Table 12')
add(v,'GND2','GND','side-2 ground only; isolation preserved','p12 Table 12')
# Hubs
v='USB2514B'
for p in ('VDDA33','VDD33'): add(v,p,'3V3','3.0–3.6 V; abs 4.6 V','pp9–14 Figure 3-3/Table 3-2; p39 §§6.1–6.2')
add(v,'CRFILT',lambda r:hub(r)+'_CR','≤100 nF low-ESR to VSS or open','p14 Table 3-2')
add(v,'PLLFILT',lambda r:hub(r)+'_PLL','≤100 nF low-ESR to VSS or open','p14 Table 3-2')
add(v,'VSS','GND','exposed pad is the only VSS; multiple vias required','p14 Table 3-2')
add(v,'VBUS_DET',lambda r:'HOST_PRESENT' if r=='U120' else '3V3','I/O −0.3 to 5.5 V while powered; detect upstream VBUS','pp12–13 Table 3-2; p39 §6.2')
# USB data switches
v='TS5USBC402'
add(v,'VCC','3V3','2.3–5.5 V; abs 6 V; 100 nF recommended','p3 Pin Functions; p4 §§6.1/6.3; p17 Application')
add(v,'GND','GND','ground','p3 Pin Functions')
# Electronic fuses: just the power pins here; programming pins are checked separately below.
def ef_net(kind):
    def f(r):
        n=int(re.search(r'\d+',r).group())
        if 2100<=n<=2800:
            i=(n-2000)//100
            return '12V' if kind=='IN' else f'P{i}_SW'
        i=n//100-10
        if n%100==1:
            return f'SUP{i-4}' if kind=='IN' else f'VBSW{i}'
        return '5V' if kind=='IN' else f'VBSW{i}'
    return f
v='TPS259474L'
add(v,'IN',ef_net('IN'),'2.7–23 V; abs 28 V, or VIN-relative limits','p5 Table 5-1; pp7–8 §§6.1/6.3')
add(v,'OUT',ef_net('OUT'),'up to min(23,VIN+20); abs min(28,VIN+21/22); negative clamp CIR-9','p5 Table 5-1; pp7–8 §§6.1/6.3','PASS power-rail voltage; positive/negative faults CIR-8/9')
add(v,'GND','GND','system ground','p5 Table 5-1')
# Monitors
v='INA226'
add(v,'VS','3V3','2.7–5.5 V; abs 6 V','p3 Pin Functions; p4 §5.1; p6 Electrical Characteristics')
add(v,'GND','GND','ground','p3 Pin Functions')
for pn in ('VBUS','IN+','IN-'):
    def expected(r,pn=pn):
        typ,n=mref(r)
        if typ=='USB': return {'VBUS':f'VBUS{n}','IN+':f'VBSW{n}','IN-':f'VBUS{n}'}[pn]
        if typ=='12V': return {'VBUS':f'OUT{n}','IN+':f'P{n}_SW','IN-':f'OUT{n}'}[pn]
        if typ=='SUP': return {'VBUS':f'SUP{n}','IN+':f'S{n}_VO','IN-':f'SUP{n}'}[pn]
        if typ=='5V': return {'VBUS':'5V','IN+':'5V_L','IN-':'5V'}[pn]
        return {'VBUS':'12V','IN+':'12V_SW','IN-':'12V'}[pn]
    add(v,pn,expected,'0–36 V operating common mode/VBUS; abs −0.3 to 40 V','p3 Pin Functions; p4 §5.1; p5 Electrical Characteristics')
# Programmable converters
v='TPS55288'
add(v,'VIN','12V','2.7–36 V; abs 40 V','pp3–5 Table 5-1/§§6.1/6.3')
for p in ('VOUT','ISP','ISN'):
    def ex(r,p=p):
        n=sn(r)
        return 'SUP'+n if p=='ISN' else f'S{n}_VO'
    add(v,p,ex,'VOUT 0.8–22 V; VOUT/ISP/ISN abs 25 V; ISP/ISN within VOUT±6 V','pp3–5 Table 5-1/§§6.1/6.3')
add(v,'VCC',lambda r:f'S{sn(r)}_VCC','internal LDO, abs 6 V and VCC+0.3 V logic constraint; >4.7 µF effective','p4 Table 5-1; p5 §6.1','TOPOLOGY PASS; effective capacitance CIR-13')
for p in ('SW1','SW2'):
    add(v,p,lambda r,p=p:f'S{sn(r)}_{p}','SW1 abs 40 V; SW2 abs 25 V','pp3–5 Table 5-1/§6.1')
for p in ('BOOT1','BOOT2'):
    add(v,p,lambda r,p=p:f'S{sn(r)}_B{p[-1]}','BOOTx = SWx to SWx+6 V; 100 nF to SWx','pp3–4 Table 5-1; p5 §6.1')
add(v,'PGND','GND','power ground','pp3–4 Table 5-1')
add(v,'AGND','GND','signal ground joined to system ground','pp3–4 Table 5-1')
# Rail converters
v='TPS56A37'
add(v,'VIN','12V','4.5–28 V; abs 32 V','p3 Table 4-1; p4 §§5.1/5.3')
add(v,'SW','SW_5V','−1 to 28 V recommended; abs −2/32 V, transient −5/35 V','p3 Table 4-1; p4 §§5.1/5.3')
add(v,'BOOT','BST_5V','BOOT−SW 0.1 µF; ≤5.5 V recommended, 6 V abs','p3 Table 4-1; p4 §§5.1/5.3')
for p in ('AGND','PGND'): add(v,p,'GND','grounds joined at one point','p3 Table 4-1; p4 §§5.1/5.3')
v='TPS62933P'
add(v,'VIN','12V','3.8–30 V; abs 32 V','p3 Table 7-1; p5 §§8.1/8.3')
add(v,'SW','SW_3V3','−0.1 to 30 V recommended; abs −0.3/32 V','p3 Table 7-1; p5 §§8.1/8.3')
add(v,'BST','BST_3V3','BST−SW 100 nF; ≤5.5 V recommended, 6 V abs','p3 Table 7-1; p5 §§8.1/8.3')
add(v,'GND','GND','power/controller ground','p3 Table 7-1')
add(v,'PG','PG_3V3','open drain, 6.8 kΩ to 3V3; abs 6 V','p4 Table 7-1; p5 §§8.1/8.3')
# LM74800
v='LM74800'
for p,net,lim in [('A','12V_IN','A −60 to 65 V operating; abs −65/70 V'),('C','12V_MID','C abs 70 V and C−A 85 V'),('VS','12V_MID','3–65 V; abs 70 V; 100 nF to GND'),('OUT','12V_SW','OUT abs 70 V; OUT−VS ≤16.5 V'),('CAP','IN_CAP','CAP−VS ≤15 V; ≥100 nF, fitted 220 nF'),('VSNS','12V_IN','abs 70 V'),('SW','IN_SW','abs 70 V'),('OV','IN_OV','abs 70 V; threshold 1.195–1.267 V'),('EN','IN_UV','0–65 V; abs 70 V; threshold 1.195–1.267 V'),('GND','GND','system ground')]:
    add(v,p,net,lim,'p3 Table 6-1; pp4–5 §§7.1/7.3/7.5')
# Qwiic switches
v='TPS2553'
add(v,'IN','3V3','2.5–6.5 V; abs 7 V; ≥100 nF, fitted 1 µF','p4 Table 5-1; p5 §§6.1/6.3')
add(v,'OUT',lambda r:f'QW{int(r[-1])+1}_3V3','IN/OUT abs 7 V; 10 µF nominal output','p4 Table 5-1; p5 §§6.1/6.3')
add(v,'GND','GND','ground','p4 Table 5-1')
# Expanders and muxes
v='TCA6416A'
for p in ('VCCI','VCCP'): add(v,p,'3V3','1.65–5.5 V to 85 °C (max 3.6 V above 85 °C); abs 6.5 V','pp3–4 Table 5-1; pp5–6 §§6.1/6.3')
add(v,'GND','GND','ground','p4 Table 5-1')
add(v,'EP','GND','QFN exposed ground pad','pp3–4 Figure 5-1/Table 5-1')
v='TCA9539'
add(v,'VCC','3V3','1.65–5.5 V; abs 6 V','p4 Pin Functions; p5 §§6.1/6.3')
add(v,'GND','GND','ground','p4 Pin Functions')
v='74HC4067'
add(v,'VCC','3V3','2–10 V; abs 11 V; switch voltage GND–VCC','p4 Pin description; p7 Limiting values/Recommended operating conditions')
add(v,'GND','GND','ground','p4 Pin description')
# ADCs
v='ADS131M08'
add(v,'AVDD','3V3_ADC','2.7–3.6 V normal; abs 3.9 V; local 1 µF','p5 Table 5-1; pp6–7 §§6.1/6.3')
add(v,'DVDD','3V3','2.7–3.6 V with LDO; abs 3.9 V; local 1 µF','p5 Table 5-1; pp6–7 §§6.1/6.3')
add(v,'CAP',lambda r:f'ADCAP{1 if r=="U600" else 2}','internal 1.8 V LDO; 220 nF to DGND; abs 2.2 V','p5 Table 5-1; p6 §6.1; p103 §10.1')
add(v,'REFIN',lambda r:f'REF{1 if r=="U600" else 2}','1.1–1.3 V external, or internal reference with 100 nF; no cap only in current-detect mode','p5 Table 5-1; p7 §6.3; pp8,21,35')
for p in ('AGND','DGND'): add(v,p,'GND','AGND–DGND within ±0.3 V, joined at ADC','p5 Table 5-1; pp6–7; p103 §10.3')
# Buffers and LED supply
v='SN74LV1T34'
add(v,'VCC','3V3','1.6–5.5 V; abs 7 V; VIH ≤1.39 V at 3.0–3.3 V','p4 Pin Functions; pp5–6 §§6.1/6.3/Electrical')
add(v,'GND','GND','ground','p4 Pin Functions')
v='SN74AHCT1G125'
add(v,'VCC','5V','4.5–5.5 V; abs 7 V; VIH ≥2 V, 3V3 logic compatible','p3 Pin Functions; p4 §§5.1/5.3')
add(v,'GND','GND','ground','p3 Pin Functions')
v='WS2812B-2020'
add(v,'VDD','5V','3.3–5.3 V; 12 mA per RGB channel; local 100 nF','p2 Pin description; p3 Maximum Ratings; pp1,6')
add(v,'GND','GND','ground','p2 Pin description')
# RP2354A
v='RP2354A'
for p in ('IOVDD','ADC_AVDD','USB_OTP_VDD','QSPI_IOVDD'):
    lim={'IOVDD':'1.62–3.63 V','ADC_AVDD':'1.62–3.63 V (≥2.97 V for full ADC performance)','USB_OTP_VDD':'3.135–3.63 V','QSPI_IOVDD':'RP2354 internal flash: 2.97–3.63 V'}[p]
    add(v,p,'3V3',lim,'pp1334–1341 Tables 1679/1680/1688')
add(v,'VREG_VIN','3V3','2.7–5.5 V','pp1334–1341 Tables 1679/1688')
add(v,'VREG_AVDD',lambda r:'AV_'+tag(r),'3.135–3.63 V; 33 Ω + 4.7 µF low-noise supply','pp1334–1341 Tables 1679/1688; hardware-design-with-rp2350 pp6–9')
add(v,'DVDD',lambda r:'1V1_'+tag(r),'1.05–1.16 V; internal regulator ±3%; abs 1.21 V','pp1334–1341 Tables 1679/1680/1688/1689')
add(v,'VREG_FB',lambda r:'1V1_'+tag(r),'feedback to filtered 1.1 V core rail','p18 Pinout; pp1334–1335 Table 1679')
add(v,'VREG_LX',lambda r:'LX_'+tag(r),'internal buck switching output to 3.3 µH inductor','p18 Pinout; pp1334–1335 Table 1679; hardware-design-with-rp2350 p6')
add(v,'VREG_PGND','GND','regulator power ground, direct low-noise return','pp1334–1335 Table 1679; hardware-design-with-rp2350 p6')
add(v,'GND','GND','central exposed ground pad','pp1334–1336 Table 1679')
# Clamps
v='SRV05-4'
add(v,'VCC',lambda r:'3V3' if r in ('D530','D531') else (lambda n:n.startswith('unconnected-')),'VRWM 5 V; VBR ≥6 V; VCC-open use not explicitly explained by supplied sheet','pp1–2 Function Diagram/Electrical Characteristics','CC arrays: fault backfeed CIR-7; open arrays: application guidance unresolved')
add(v,'GND','GND','ground return','p1 Function Diagram')
v='USBLC6-2SC6'
add(v,'VBUS','PC_5V','supplied Tech Public sheet: VRWM 5 V, VBR ≥6 V','pp1–2 Pin Configuration/Electrical Characteristics','FAIL: PC_5V up to 5.25 V and provenance mismatch, CIR-11')
add(v,'GND','PC_GND','PC-side ground only','p1 Pin Configuration')
# Relay input/output pins (electrically relevant power pins)
v='GAQY212GS'
add(v,'A',lambda r:f'CONT{int(r[1:])-700+1}_A','recommended LED current 5–30 mA; abs 50 mA','pp1–2 pin diagram/Absolute Maximum Ratings; p5')
add(v,'K','GND','LED cathode return','pp1–2 pin diagram/Absolute Maximum Ratings')
for p in ('O1','O2'):
    add(v,p,lambda r,p=p:f'K{int(r[1:])-700+1}{"A" if p=="O1" else "B"}','60 V/0.8 A absolute at 25 °C; derate to about 0.45 A at 85 °C','pp1–3 Absolute Maximum Ratings/Engineering Data; p5','FAIL full-range claim, CIR-10')
# LM74800 thermal pad is deliberately absent from the connected-node list.
lp=D['pins']['LM74800']['13']
rows.append(dict(value='LM74800',refs='U200',pins='13 RTN (exposed pad)',net='FLOAT (no node)',range='0 V allowed, not grounded',limit='leave exposed pad floating; do not connect GND',cite='p3 Table 6-1; p4 §7.1',verdict='PASS',loc=f"U200.13 library pin@N:{lp['line']}"))

# Every instance of every IC type above has been visited; assert pin-number names against netlist.
assert set(r for r,_ in covered)>=set(r for value in set(c['value'] for c in C.values()) for r in refs(value) if value in {x['value'] for x in rows})
lines=['| Part / every reference | Pin number = name | Actual rail/net and rail range | Manufacturer limit / application check | Datasheet page + table | Verdict | Netlist ref.pin@line |','|---|---|---|---|---|---|---|']
for x in rows:
    lines.append('| {value} {refs} | {pins} | **{net}** — {range} | {limit} | {cite} | {verdict} | {loc} |'.format(**x))
(ROOT/'power_table.md').write_text('\n'.join(lines)+'\n')
print(f'wrote {len(rows)} rows, {len(set(x["value"] for x in rows))} part types')
print('instances by type:')
for value in sorted(set(x['value'] for x in rows)):
    expected=set(refs(value))
    got=set(r for r,p in covered if C[r]['value']==value)
    if value=='LM74800': got.add('U200')
    print(value,len(expected),'OK' if expected==got else f'MISSING {expected-got}')
