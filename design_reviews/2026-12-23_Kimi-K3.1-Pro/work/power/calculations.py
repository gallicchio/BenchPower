#!/usr/bin/env python3
"""Independent worst-case arithmetic for the BenchPower power audit (SI units)."""
from math import log, hypot

print("TPS259474L fitted ILM backup thresholds")
# Datasheet equation 5 and worst low/typical ratio at the two bracketing specified rows.
low_ratio = min(1.800 / 2.028, 3.960 / 4.452)
for name, r, allowed in (("12V", 845, 3.5), ("USB-A", 1500, 2.0), ("USB-C 5V", 931, 3.3), ("USB-C SUP", 604, 3.3)):
    typical = 3334 / r
    conservative_low = 3334 / (r * 1.01) * low_ratio
    print(f"  {name:10s}: R={r} ohm (+1% worst), typical={typical:.3f} A, conservative low={conservative_low:.3f} A, firmware max={allowed:.3f} A, margin={conservative_low-allowed:+.3f} A")
print(f"  low/typical ratio used: {low_ratio:.6f} (datasheet p9 rows 1.65k and 750 ohm)")

print("\nTPS259474L OVLO divider, 1% resistors and +/-0.1 uA leakage")
r1, r2 = 37400., 10000.
ov_low = 1.183 * (1 + r1 * .99 / (r2 * 1.01)) - 0.1e-6 * r1 * .99
ov_high = 1.223 * (1 + r1 * 1.01 / (r2 * .99)) + 0.1e-6 * r1 * 1.01
print(f"  trip input range = {ov_low:.4f}..{ov_high:.4f} V")
for v in (5.7, 6.4, 7.11, 9, 20):
    print(f"  SUP={v:5.2f} V -> OVLO={v*r2/(r1+r2):.4f} V (recommended maximum 1.5 V)")

print("\nTPS259474L dVdt and ITIMER spreads")
cdvdt = 4.7e-9
for current in (.81e-6, 2.21e-6, 3.82e-6):
    # Equation 4's 2000/C(pF) corresponds to the 2.21 uA typical current.
    slew = 2000 / (cdvdt * 1e12) * current / 2.21e-6  # V/ms
    print(f"  IdVdt={current*1e6:.2f} uA: slew={slew:.3f} V/ms, 12 V rise={12/slew:.2f} ms, 1000 uF inrush={slew:.3f} A")
for dv, cap, discharge, label in ((1.286, .9, 2.5, "minimum"), (1.51, 1.0, 1.8, "typical"), (1.741, 1.1, 1.2, "maximum")):
    t = dv * (2.2 * cap) / discharge
    print(f"  ITIMER {label}: {t:.3f} ms (X7R capacitance tolerance only; no bias/temp derating)")

print("\nINA226 timing and alert codes")
print(f"  CONFIG 0x4017: VBUSCT={(0x4017 >> 6) & 7}, VSHCT={(0x4017 >> 3) & 7}, MODE={0x4017 & 7}")
print(f"  nominal shunt+bus sequence = {140+332} us; maximum specified conversion times = {154+365} us")
for name, shunt, amps in (("12V max setting", .020, 3.5), ("USB-A max setting", .020, 2.0), ("USB-C max setting", .010, 3.3), ("SUP guard max", .010, 6.05), ("5V rail", .005, 11), ("input", .001, 21)):
    print(f"  {name:18s}: {amps*shunt*1000:.3f} mV, {amps*shunt/2.5e-6:.1f} LSB, power in shunt={amps*amps*shunt:.3f} W")

print("\nLM74800 thresholds, 1% resistors and +/-0.2 uA pin leakage")
for name, top, vlo, vhi in (("OV", 115000., 1.195, 1.267), ("UVLO rising", 69800., 1.195, 1.267), ("UVLO falling", 69800., 1.091, 1.159)):
    low = vlo * (1 + top * .99 / 10100.) - .2e-6 * top * .99
    high = vhi * (1 + top * 1.01 / 9900.) + .2e-6 * top * 1.01
    print(f"  {name:13s}: {low:.3f}..{high:.3f} V at 12V_IN")

print("\nLM74800 inrush")
cbus = 8 * 220e-6 * 1.2 + 25 * 22e-6 * .5  # generator actually places twenty-five 22 uF caps on 12 V
for gate_current in (39e-6, 55e-6, 75e-6):
    inrush = gate_current / 1e-6 * cbus
    ramp = 12 * 1e-6 / gate_current
    print(f"  IHGATE={gate_current*1e6:.0f} uA: Cbus={cbus*1e6:.1f} uF, inrush={inrush:.3f} A, ideal ramp={ramp*1000:.1f} ms, initial FET power={12*inrush:.2f} W")
print(f"  gate -10% capacitance and +75 uA worst: {75e-6/(.9e-6)*cbus:.3f} A")

print("\n5 V rail output at USB-C")
r5 = 75000.
v5least = .591 * (1 + r5 * .999 / 10000. / 1.001)
v5most = .609 * (1 + r5 * 1.001 / 10000. / .999)
drop = 3 * (.045 + .010) + 8 * (.005 + .0059)
print(f"  rail range before load={v5least:.4f}..{v5most:.4f} V; drops={drop*1000:.1f} mV; worst USB-C={v5least-drop:.4f} V")
ripple = 5.1 * (12 - 5.1) / (12 * 3.3e-6 * 500e3)
print(f"  nominal inductor ripple={ripple:.3f} A p-p; 8 A peak={8+ripple/2:.3f} A; 11 A alert peak={11+ripple/2:.3f} A")

print("\n3.3 V rail")
i33 = 1.457
rip33 = 3.3 * (12.6 - 3.3) / (12.6 * 4.7e-6 * .8 * 450e3)
print(f"  worst design ripple={rip33:.3f} A p-p, load peak={i33+rip33/2:.3f} A vs Isat min=2.35 A")
print(f"  converter fault current=4.2..5.8 A high-side and 2.9..4.5 A low-side vs same 2.35 A Isat")

print("\nTPS55288 corners")
rilm = 31600.
for vout in (.8, 1.0, 20.0):
    ilim = min(1, .6 * vout) * 330000 / rilm
    print(f"  VOUT={vout:4.1f} V: average inductor ceiling typical={ilim:.3f} A; 85% estimate={.85*ilim:.3f} A")
vin, vout, watts, eff = 11.4, 20., 60., .93
iavg = watts / eff / vin
duty = 1 - vin / vout
ripple = vin * duty / (4.7e-6 * 400e3)
print(f"  20 V/60 W from 11.4 V: Iavg={iavg:.3f} A, ripple={ripple:.3f} A p-p, peak={iavg+ripple/2:.3f} A, Irms={hypot(iavg,ripple/12**.5):.3f} A")
cap = 6 * 22e-6 + 100e-6 + 22e-6 + 22e-6
for discharge in (.04, .1, .17):
    print(f"  printed C={cap*1e6:.0f} uF, 20->0.8 V at {discharge*1000:.0f} mA: {cap*19.2/discharge*1000:.1f} ms")
rparallel = 1 / (1/4700 + 1/47400)
print(f"  passive 20->0.8 V discharge through 4.7k||47.4k: {rparallel*cap*log(20/.8):.3f} s")
print("  output-current-loop voltage accuracy is specified only for VISN=2..21 V (datasheet p8), not at 0.8/1.0 V")
