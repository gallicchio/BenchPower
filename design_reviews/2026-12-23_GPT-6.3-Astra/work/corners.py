"""Independent fitted value / endpoint assertions on the generated netlist."""
from collections import Counter
import json
import math
from pathlib import Path
import re
from parts import parts

prj = Path(__file__).resolve().parents[1]/'project'
values = json.loads((prj/'build/design.json').read_text())
checked = set()
def tied(ref, value, a, b='GND', key=None):
    item = parts[ref]
    assert item['v'] == value and item['pins'] == {'1':a, '2':b}, (ref, value, a, b, item)
    checked.add(ref)
    if key:
        before, unit, after = re.fullmatch(r'(\d+)([knuRm])(\d*)', value.split()[0]).groups()
        scale = dict(k=1e3, n=1e-9, u=1e-6, R=1, m=1e-3)
        assert math.isclose(values[key], float(before+'.'+after)*scale[unit]), (ref,key)

def caps(net):
    return Counter(d['v'] for r,d in parts.items() if r.startswith('C') and d['pins']=={'1':net,'2':'GND'})

for i in range(1,9):
    c=i>4
    j=f'VBUS{i}'
    e=f'OUT{i}'
    for tag,idx,lim,name,source,out,en in [
        ('U',1000+100*i,'931R' if c else '1k5','USBC' if c else 'USBA','5V',f'VBSW{i}',f'EN_USB{i}'),
        ('P',2000+100*i,'845R','12V','12V',f'P{i}_SW',f'EN_12V{i}'),
        *([('V',1001+100*i,'604R','SUP',f'SUP{i-4}',f'VBSW{i}',f'EN_PSV{i}')] if c else [])]:
        p=parts[f'U{idx}']['pins']
        assert [p['5'],p['6'],p['8']]==[source,out,'GND']
        t=tag+str(i)
        k=idx+{'U':2, 'P':0, 'V':6}[tag]
        if tag!='P':
            assert p['2']=='OV_'+t
            tied(f'R{k-2}','37k4',source,p['2'],'R_OV_TOP')
            tied(f'R{k-1}','10k',p['2'],key='R_OV_BOT')
        else:
            assert p['2']=='GND'
        tied(f'R{k}','10k',en,p['1'])
        tied(f'R{k+1}','100k',p['1'])
        tied(f'R{k+2}',lim,p['9'],key='R_ILM_'+name)
        cap=idx+(3 if tag=='V' else 1)
        tied(f'C{cap}','4n7',p['7'],key='C_DVDT')
        tied(f'C{cap+1}','2n2',p['10'])
    tied(f'R2{i}03','20m',f'P{i}_SW',e)
    tied(f'R1{i}'+('11' if c else '05'),'10m' if c else '20m',f'VBSW{i}',j)
    if c:
        for x,base in [('A',17),('B',22)]:
            wire=f'CC{i}{x}'
            tied(f'R1{i}{base}','2k2',wire,wire+'_R','R_CC_SER')
            for line,v in enumerate(('34k','13k7','3k4'),1):
                tied(f'R1{i}{base+line}',v,wire+'_R',f'{wire}_{line}',f'R_CC{line}')
    else:
        s=f'SUP{i}'
        vo=f'S{i}_VO'
        tied(f'L3{i}00','4u7',f'S{i}_SW1',f'S{i}_SW2')
        tied(f'R3{i}00','49k9',f'S{i}_FS')
        tied(f'R3{i}01','6k19' if i%2 else '24k9',f'S{i}_MD')
        tied(f'R3{i}02','31k6',f'S{i}_IL',key='R_ILIM_SUP')
        tied(f'R3{i}03','20k',f'S{i}_CP',f'S{i}_CZ')
        tied(f'R3{i}06','10m',vo,s)
        tied(f'R3{i}07','4k7',s,key='R_BLEED')
        for leg in [1,2]:
            tied(f'C3{i}0{leg+5}','100n',f'S{i}_B{leg}',f'S{i}_SW{leg}')
        tied(f'C3{i}15','10u',f'S{i}_VCC')
        tied(f'C3{i}16','10n',f'S{i}_CZ')
        tied(f'C3{i}17','100p',f'S{i}_CP')
        assert caps(vo)==Counter({'22u':6,'100n':1})
        assert caps(s)==Counter({'100u':1,'22u':1,'1u':1})
        assert parts[f'U3{i}00']['pins']['17']==f'S{i}_IL'
        assert parts[f'U3{i}00']['pins']['13']==s
        assert parts[f'U3{i}00']['pins']['12']==vo
        assert parts[f'U3{i}00']['pins']['11']==vo
for i in range(16):
    tied(f'R{620+2*i}','1M',f'VIN{i+1}',f'AIN{i+1}')
    tied(f'R{621+2*i}','39k2',f'AIN{i+1}',key='R_VIN_BOT')
    tied(f'C{620+i}','1n',f'AIN{i+1}',key='C_VIN')

tied('R200','115k','IN_SW','IN_OV','R_OVIN_TOP')
tied('R201','10k','IN_OV')
tied('R202','69k8','12V_IN','IN_UV','R_UVIN_TOP')
tied('R203','10k','IN_UV')
tied('R204','100R','HGATE','HG_SLOW')
tied('C201','220n','IN_CAP','12V_MID')
tied('C203','1u','HG_SLOW')
tied('R205','1m','12V_SW','12V')
assert [parts[f'Q{n}']['v'] for n in [200,201]]==['BSC014N04LS']*2
for base,rail in [(230,'5V'),(260,'3V3')]:
    tied(f'R{base}','100k','12V','EN_'+rail)
    tied(f'R{base+1}','18k','EN_'+rail)
tied('R233','75k 0.1%','5V_L','FB_5V','R_FB_5V')
tied('R234','10k 0.1%','FB_5V')
tied('R235','5m','5V_L','5V')
tied('R232','52k3','MODE_5V')
tied('C241','150p','5V_L','FB_5V')
tied('C234','47n','SS_5V')
tied('L230','3u3','SW_5V','5V_L','L_5V')
tied('L260','4u7','SW_3V3','3V3')
tied('R262','31k6','3V3','FB_3V3','R_FB_3V3')
tied('R263','10k','FB_3V3')
tied('R264','10k','3V3','PG_3V3','R_PG')
for r,h in zip(('R198','R199'),'AC'):
    tied(r,'47k','PG_3V3',f'HUB{h}_RST_N','R_HUBRST')
for rail in ['12V','5V_L','5V','3V3','S1_VO','SUP1']:
    print(rail,dict(caps(rail)))
assert caps('12V')['220u']==8 and caps('12V')['22u']==24
print('Value and endpoints OK:',len(checked),'individual passives')
for hi in [False,True]:
    k=1 if hi else -1
    spread=(1+k*.01)/(1-k*.01)
    print('high' if hi else 'low','L, T, OVLO, UV rising/falling, OV rising/falling')
    print((.609 if hi else .591)*(1+7.5*(1+k*.001)/(1-k*.001)),
          (.816 if hi else .784)*(1+3.16*spread),
          (1.223 if hi else 1.183)*(1+3.74*spread)+k*.1e-6*37400*(1+k*.01))
    print([(1+6.98*spread)*th for th in ((1.267,1.159) if hi else (1.195,1.091))],
          [(1+11.5*spread)*th for th in ((1.267,1.159) if hi else (1.195,1.091))])
print('Vin gain',1+1000/39.2+1000/337.92,'low FS',1.2*(1+990/39.592+990/337.92))
print('Qwiic mA',25230/(80.6*1.01)**1.016,23950/80.6**.977,22980/(80.6*.99)**.94)
print('3V3 IL peak',1.421+3.328*(12.6-3.328)/(2*12.6*4.7e-6*.8*450000))
print('HUB RESET, both low, VDD=3.207, PG leakage, 2x10uA', (3.207/10100-21e-6)/(1/10100+2/46530))
