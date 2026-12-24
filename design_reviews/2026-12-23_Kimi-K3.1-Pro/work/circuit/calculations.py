#!/usr/bin/env python3
import math
par=lambda *r: 1/sum(1/x for x in r)
print('EFUSE minima including 1% RILM high and datasheet 11% low')
for name,r,fw in [('12V',845,3.5),('USBA',1500,2.0),('USBC',931,3.3),('SUP',604,3.3)]:
    nom=3334/r
    low=nom*.89
    low_r=3334/(r*1.01)*.89
    print(f'{name}: R={r} nominal={nom:.4f} A; low={low:.4f}; low_with_R_tol={low_r:.4f}; firmware max={fw}')
print('\nTPS55288 low output current limit, RILIM=31.6k')
for v in [.8,1.0,1.67,20]:
    typ=min(1,.6*v)*330000/31600
    print(f'VOUT={v}: typ={typ:.4f} A; at 20k min/typ 14/16.5={typ*14/16.5:.4f}; at 60k min/typ 4/5.5={typ*4/5.5:.4f}')
print('R for 5 A at 1 V using 4/5.5 spread:',.6*330000*(4/5.5)/5)
print('\nADC divider')
zin=330e3*4.096e6/(8e6/2)
eff=par(39.2e3,zin)
for vin in [35,-35,60,-60]:
    ain=vin*eff/(1e6+eff)
    topv=vin-ain
    print(f'VIN={vin}: Zin={zin:.2f}, bottom={eff:.2f}, AIN={ain:.5f} V, 1M voltage={topv:.4f} V, top power={topv**2/1e6*1e3:.4f} mW')
fs=1.2*(1e6+eff)/eff
fs_noload=1.2*(1e6+39.2e3)/39.2e3
print(f'full scale nominal={fs:.5f} V; without ADC load={fs_noload:.5f} V; 0.96 nominal={fs*.96:.5f}')
print('\nFeedback ranges')
v5lo=.591*(1+7.5*.999/1.001)
v5hi=.609*(1+7.5*1.001/.999)
print(f'5V={v5lo:.6f}..{v5hi:.6f}')
v33lo=.784*(1+3.16*.99/1.01)
v33hi=.816*(1+3.16*1.01/.99)
print(f'3V3={v33lo:.6f}..{v33hi:.6f}')
print('\nCC fault')
for clamp in [4.0,6.0,6.8]:
    i=(20-clamp)/2200
    print(f'20 V, clamp={clamp}: I={i*1e3:.3f} mA, R power={i*i*2200*1e3:.2f} mW, eight-line current={8*i*1e3:.2f} mA')
i=(20-.7)/2200
print(f'20 V off, diode=.7: I={i*1e3:.3f} mA, R power={i*i*2200*1e3:.2f} mW')
print('\nOwn power')
led=21*3*.012
print(f'21 RGB LEDs full white={led:.3f} A on 5 V, {led*5.19:.3f} W at max rail')
print(f'extra drop in 5 mOhm shared shunt={led*.005*1e3:.3f} mV')
print(f'5V rail total with 8 A ports={8+led:.3f} A; shunt power={(8+led)**2*.005:.3f} W')
print(f'3V3 load from design=1.457 A, power at 3.3={1.457*3.3:.3f} W; input at 88%={1.457*3.3/.88:.3f} W')
print(f'own input power approx={led*5.19+1.457*3.3/.88:.3f} W (excludes conversion detail)')
print('\nOther')
print('relay Ron loss at 0.8 A=',.8**2*.6,'W')
print('bleeder at 20.3 V=',20.3**2/4700*1e3,'mW')
print('snubber=',1e-9*20.4**2*400e3,'W')
