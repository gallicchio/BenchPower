"""Electrical order from component pins, independent of gen/lib.py and pin generation."""
from collections import Counter
from pathlib import Path
import re
from parts import parts

src = Path(__file__).resolve().parents[1]/'project/firmware/src'
h = (src/'board_tables.h').read_text()
tables = (src/'board_tables.c').read_text()

def check(ref, pins, nets):
    pins = pins.split()
    got = [parts[ref]['pins'][p] for p in pins]
    assert got == nets.split(), (ref, pins, got, nets)

def pair(ref, plus, minus, stem):
    check(ref, f'{plus} {minus}', f'{stem}_DP {stem}_DM')

def resistor(a, b, val):
    found = [r for r,d in parts.items() if r.startswith('R') and
             set(d['pins'].values()) == {a,b} and d['v'] == val]
    assert len(found)==1, (a, b, val, found)
    return found[0]

for x in 'AB':
    pair('J100',x+'6',x+'7','PC')
pair('D100',1,3,'PC')
pair('D100',6,4,'PC')
pair('U100',8,9,'PC')
pair('U100',12,13,'H0_UP')
for u,prefix,branches in [(120,'H0',['HS_UP','HA_UP','HC_UP','MCU']),
                          (140,'HS',['PRB1','PRB2',None,None]),
                          (160,'HA',[f'HD{i}' for i in range(1,5)]),
                          (180,'HC',[f'HD{i}' for i in range(5,9)])]:
    ref = f'U{u}'
    pair(ref,31,30,prefix+'_UP')
    for pn in ('25','24','22','28'):
        resistor(parts[ref]['pins'][pn],'GND','47k')
    for n,(p,m) in enumerate([(2,1),(4,3),(7,6),(9,8)]):
        if branches[n]:
            pair(ref,p,m,branches[n])
        else:
            for pn in (p,m):
                resistor(parts[ref]['pins'][str(pn)],'3V3','10k')
for r,stem,t in [(300,'MCU','M'),(350,'PRB1','P1'),(400,'PRB2','P2')]:
    check(f'U{r}','52 51',f'{t}_UDP {t}_UDM')
    for w in ('DP','DM'):
        resistor(f'{stem}_{w}',f'{t}_U{w}','27R')
for n in range(1,9):
    sw = f'U1{n}0{2 if n<5 else 3}'
    pair(sw,'C3','C4',f'HD{n}')
    pair(sw,'C2','C1',f'HD{n}')
    pair(sw,'A2','A3',f'J{n}')
    check(sw,'B4 A1 B2',f'DATA_OFF{n} SWAP{n} SWAP{n}')
    for w in ('DP','DM'):
        resistor(f'J{n}_{w}',f'{w}{n}_LVL','100k')
    jack = f'J1{n}00'
    if n<=4:
        pair(jack,3,2,f'J{n}')
    else:
        for x in 'AB':
            pair(jack,x+'6',x+'7',f'J{n}')
            cc=f'CC{n}{x}'
            check(jack,x+'5',cc)
            resistor(cc,cc+'_LVL','100k')
            resistor(cc,cc+'_R','2k2')
            for j,v in enumerate(['34k','13k7','3k4'],1):
                resistor(cc+'_R',f'{cc}_{j}',v)
print('PC, 4 hubs, 3 RP paths, 8 switches including both throws, all receptacle copies and taps OK')

enums = {s:int(i) for s,i in re.findall(r'\b([LA]_\w+) = (\d+)',h)}
for u in range(500,505):
    pins = list(range(1,9))+list(range(10,18)) if u!=504 else list(range(4,12))+list(range(13,21))
    for j,p in enumerate(pins):
        net = parts[f'U{u}']['pins'][str(p)]
        assert enums['L_'+net] == (u-500)*16+j, (u,p,net)
for u in (505,506):
    check(f'U{u}','10 11 14 13 15 1',f'MUX_S0 MUX_S1 MUX_S2 MUX_S3 GND MUX{u-504}_OUT')
    for j,p in enumerate([9,8,7,6,5,4,3,2,23,22,21,20,19,18,17,16]):
        net = parts[f'U{u}']['pins'][str(p)]
        if u==505 and j>=14:
            assert net=='GND'
        else:
            assert enums['A_'+net]==(u-505)*16+j,(u,p,net)
gp = [2,3,4,5,7,8,9,10,*range(12,20),27,28,29,*range(31,38),40,41,42,43]
defs = re.findall(r'#define PIN_(\w+) (\d+)',(src/'board_pins.h').read_text())
assert len(defs)==len(gp)==30
for name,i in defs:
    check('U300',str(gp[int(i)]),name)
print('80 expander bits, 32 mux channels, 30 GPIOs vs emitted enums OK')

addresses = set()
def bus_node(r,sda,scl,addr):
    bus=parts[r]['pins'][str(sda)][3]
    assert bus in 'AB'
    check(r,f'{sda} {scl}',f'I2C{bus}_SDA I2C{bus}_SCL')
    assert (bus,addr) not in addresses,(bus,addr)
    addresses.add((bus,addr))
    return 'AB'.index(bus),addr

def entries(name):
    body=re.search(name+r'\[.*?\] = \{(.*?)\};',tables,re.S)[1]
    return [tuple(int(x,0) for x in s.split(', ')) for s in re.findall(r'\{([^{}]+)\}',body)]

for i,(bus,addr) in enumerate(entries('expanders')):
    r=f'U{500+i}'
    p=parts[r]['pins']
    if i==4:
        a=0x74+2*int(p['2']=='3V3')+int(p['21']=='3V3')
        actual=bus_node(r,23,22,a)
    else:
        actual=bus_node(r,20,19,0x20+int(p['18']=='3V3'))
    assert actual==(bus,addr)
for i,(bus,addr) in enumerate(entries('supplies'),1):
    mode=parts[f'R3{i}01']['v']
    a={'6k19':0x74,'24k9':0x75}[mode]
    check(f'U3{i}00','6 5 15',f'S{i}_SDA S{i}_SCL S{i}_MD')
    for k,line in [(2,'SCL'),(3,'SDA')]:
        check(f'Q3{i}0{k}','1 2 3',f'S{i}_VCC S{i}_{line} I2C{"AB"[bus]}_{line}')
    assert a==addr and ('AB'[bus],a) not in addresses
    addresses.add(('AB'[bus],a))
for r,t in parts.items():
    if t['v']!='INA226':
        continue
    p=t['pins']
    straps=['GND','3V3',p['4'],p['5']]
    a=0x40+4*straps.index(p['1'])+straps.index(p['2'])
    bus,addr=bus_node(r,4,5,a)
    assert p['8']==p['9']
    outlets=[f'VBUS{i}' for i in range(1,9)]+[f'OUT{i}' for i in range(1,9)]+[f'SUP{i}' for i in range(1,5)]+['5V','12V']
    idx=outlets.index(p['8'])
    b,ad,v=entries('monitors')[idx]
    assert (bus,addr)==(b,ad)
    sh=resistor(p['10'],p['9'],f'{v//100}m')
    print('AB'[bus],hex(a),r,sh,t['pins']['10'],p['9'],p['3'])
assert len(addresses)==31
print('31 unique bus/address pairs including 22 sensed shunts OK')
for j in (0,1):
    adc=f'U{600+j}'
    check(adc,'16 17 18 19 20 21 23',f'ADC_SYNC_N ADC_CS{1+j}_N ADC_DRDY{"2" if j else ""}_N ADC_SCK ADC_SDO{1+j} ADC_MOSI ADC_CK')
    for k,(a,b) in enumerate([(29,30),(32,31),(1,2),(4,3),(5,6),(8,7),(9,10),(12,11)]):
        n=j*8+k+1
        check(adc,f'{a} {b}',f'AIN{n} GND')
        check(f'J{600+j}',f'{2*k+1} {2*k+2}',f'VIN{n} GND')
        resistor(f'VIN{n}',f'AIN{n}','1M')
        resistor(f'AIN{n}','GND','39k2')
for i in range(8):
    n=i+1
    check(f'U{700+i}','1 2 3 4',f'CONT{n}_A GND K{n}A K{n}B')
    check('J700',f'{2*i+1} {2*i+2}',f'K{n}A K{n}B')
    resistor(f'CONT{n}',f'CONT{n}_A','330R')
order=[int(x) for x in re.search(r'led_of.*?= \{(.*?)\}',tables)[1].split(',')]
leds=['D300']+[f'D2{i}02' for i in range(1,9)]+[f'D3{i}02' for i in range(1,5)]+[f'D1{i}0{5 if i>4 else 4}' for i in range(8,0,-1)]
assert order==list(range(20,12,-1))+list(range(1,13))
for i,r in enumerate(leds):
    check(r,'3 2 4',f'LED_{i} GND 5V')
    if i<20:
        check(r,'1',f'LED_{i+1}')
    else:
        assert parts[r]['pins']['1'].startswith('unconnected')
print('ADC pin order including 16 dividers, 8 contacts, all 21 LEDs OK')
print(Counter(r[0] for r in parts))
