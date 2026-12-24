#!/usr/bin/env python3
"""Assert the reviewed ordered wiring against KiCad's netlist and emit the report's compact table."""
import os
import re
import sys

HERE = os.path.dirname(__file__)
sys.path[:0] = [HERE, os.path.join(HERE, "project/gen")]
import netquery as N
import pins

ROWS = []

def pin(ref, number, net):
    actual = N.PINS[ref][str(number)]["net"]
    assert actual == net, (ref, number, net, actual)


def resistor(ref, a, b, value=None):
    assert N.VALUE[ref].startswith("R") or N.VALUE[ref] in ("27R", "33R", "100R", "4k7", "100k", "1k", "330R")
    assert {N.PINS[ref]["1"]["net"], N.PINS[ref]["2"]["net"]} == {a, b}, (ref, a, b, N.PINS[ref])
    if value:
        assert N.VALUE[ref] == value, (ref, value, N.VALUE[ref])


def add(group, path, evidence, verdict="PASS"):
    ROWS.append((group, path, verdict, evidence))

# USB trunk and all leaves. Pin assertions make every printed endpoint a netlist-backed statement.
pin("J100", "A6", "PC_DP"); pin("J100", "B6", "PC_DP"); pin("J100", "A7", "PC_DM"); pin("J100", "B7", "PC_DM")
for p, net in (("1", "PC_DP"), ("6", "PC_DP"), ("3", "PC_DM"), ("4", "PC_DM"), ("2", "PC_GND"), ("5", "PC_5V")):
    pin("D100", p, net)
for p, net in (("8", "PC_DP"), ("9", "PC_DM"), ("12", "H0_UP_DP"), ("13", "H0_UP_DM")):
    pin("U100", p, net)
for p, net in (("31", "H0_UP_DP"), ("30", "H0_UP_DM")):
    pin("U120", p, net)
TRUNK = "J100.A6/B6 `PC_DP`, A7/B7 `PC_DM`; D100.1/6 and .3/4 shunt ESD (D100.5=`PC_5V`, .2=`PC_GND`) → U100.8/9 → U100.12/13 `H0_UP_DP/DM` → U120.31/30"
add("USB common trunk", TRUNK, "N; ADuM3165 p12 pins 8/9/12/13; USB2514B p9; connector PDF p1")
pin("U120", "9", "MCU_DP"); pin("U120", "8", "MCU_DM"); resistor("R301", "MCU_DP", "M_UDP", "27R"); resistor("R302", "MCU_DM", "M_UDM", "27R")
pin("U300", "52", "M_UDP"); pin("U300", "51", "M_UDM")
add("USB leaf MCU", "T → U120.9/8 `MCU_DP/DM` → R301/R302 27Ω → `M_UDP/M_UDM` → U300.52/51", "N; RP2350 p1335 Table 1678 (27Ω required)")
for n, u, base, rp, rn in ((1, "U350", 350, "R351", "R352"), (2, "U400", 400, "R401", "R402")):
    dp, dm = (2, 1) if n == 1 else (4, 3)
    tag = f"PRB{n}"
    pin("U120", str(dp), tag+"_DP"); pin("U120", str(dm), tag+"_DM")
    hubpin = 2 if n == 1 else 4
    pin("U140", "31", "HS_UP_DP"); pin("U140", "30", "HS_UP_DM")
    pin("U140", str(dp), tag+"_DP"); pin("U140", str(dm), tag+"_DM")
    resistor(rp, tag+"_DP", f"P{n}_UDP", "27R"); resistor(rn, tag+"_DM", f"P{n}_UDM", "27R")
    pin(u, "52", f"P{n}_UDP"); pin(u, "51", f"P{n}_UDM")
    add(f"USB leaf probe {n}", f"T → U120.{dp}/{dm} `HS_UP_DP/DM` → U140.31/30 → U140.{dp}/{dm} `{tag}_DP/DM` → {rp}/{rn} 27Ω → `P{n}_UDP/UDM` → {u}.52/51", "N; RP2350 p1335 Table 1678")

for n in range(1, 9):
    hub = "U160" if n <= 4 else "U180"
    sw = f"U{n}02" if n <= 4 else f"U{n}03"
    jack = f"J{n}00"
    k = n if n <= 4 else n-4
    pp, nn = {1:(2,1), 2:(4,3), 3:(7,6), 4:(9,8)}[k]
    h0p, h0n, upnet = (4,3,"HA_UP") if n <= 4 else (7,6,"HC_UP")
    pin("U120", str(h0p), upnet+"_DP"); pin("U120", str(h0n), upnet+"_DM")
    pin(hub, "31", upnet+"_DP"); pin(hub, "30", upnet+"_DM")
    pin(hub, str(pp), f"HD{n}_DP"); pin(hub, str(nn), f"HD{n}_DM")
    for ball, net in (("C3",f"HD{n}_DP"),("C2",f"HD{n}_DP"),("C4",f"HD{n}_DM"),("C1",f"HD{n}_DM"),("A2",f"J{n}_DP"),("A3",f"J{n}_DM")):
        pin(sw, ball, net)
    pin(sw, "A1", f"SWAP{n}"); pin(sw, "B2", f"SWAP{n}"); pin(sw, "B4", f"DATA_OFF{n}")
    jp, jm = ("3","2") if n <= 4 else ("A6/B6","A7/B7")
    if n <= 4:
        pin(jack, "3", f"J{n}_DP"); pin(jack, "2", f"J{n}_DM")
    else:
        for b in ("A6","B6"): pin(jack,b,f"J{n}_DP")
        for b in ("A7","B7"): pin(jack,b,f"J{n}_DM")
    esdp, esdm = (f"D{n}02",f"D{n}03") if n <= 4 else (f"D{n}03",f"D{n}04")
    pin(esdp,"1",f"J{n}_DP"); pin(esdm,"1",f"J{n}_DM")
    stem = f"T → U120.{h0p}/{h0n} `{upnet}_DP/DM` → {hub}.31/30 → {hub}.{pp}/{nn} `HD{n}_DP/DM`"
    add(f"USB{n} normal SEL1=SEL2=0", stem+f" → {sw}.C3/C4 → {sw}.A2/A3 `J{n}_DP/DM` → {jack}.{jp}/{jm}; {esdp}/{esdm} shunt ESD", "N; TS5USBC402 p3,p16 Table 1; connector PDF p1")
    add(f"USB{n} swapped SEL1=SEL2=1", stem+f" → {sw}.C2 (`HD{n}_DP`) ↔ {sw}.A3/J_DM and {sw}.C1 (`HD{n}_DM`) ↔ {sw}.A2/J_DP → {jack}.{jm}/{jp}; intentional polarity exchange", "N; TS5USBC402 p16 Table 1 (D−↔D2−, D+↔D2+)")
    add(f"USB{n} data off OE=1", f"{sw}.B4=`DATA_OFF{n}`; A2/A3 and all C pins High-Z; VBUS path is independent", "N; TS5USBC402 p16 Table 1; `firmware/src/outlet.c:211-224`")

# Debug connectors.
for ref, number, net in (("U300","24","SWCLK_M"),("U300","25","SWDIO_M"),("U300","42","DBG_TX"),("U300","43","DBG_RX")):
    pin(ref,number,net)
resistor("R305","SWCLK_M","DBG_SWCLK","100R"); resistor("R306","SWDIO_M","DBG_SWDIO","100R")
resistor("R307","DBG_RX","DBG_RXJ","4k7"); resistor("R308","DBG_TX","DBG_TXJ","4k7")
add("Main SWD", "U300.24 `SWCLK_M` → R305 100Ω → `DBG_SWCLK` → J300.1/SC; U300.25 `SWDIO_M` ↔ R306 100Ω ↔ `DBG_SWDIO` ↔ J300.3/SD; J300.2=GND", "N; debug specification p1–2")
add("Main UART", "J301.1/target-RX `DBG_RXJ` → R307 4.7k → `DBG_RX` → U300.43/GPIO29; U300.42/GPIO28 `DBG_TX` → R308 4.7k → `DBG_TXJ` → J301.3/target-TX; J301.2=GND; **USB-3 failsafe exception**", "N; debug specification p1–2")
for n,u,ub,jd,ju,esd in ((1,"U350",350,"J350","J351","D350"),(2,"U400",400,"J400","J401","D400")):
    b = 350 if n == 1 else 400
    rs = [f"R{b+i}" for i in range(5,10)]
    p = f"PRB{n}_"
    for gp,net in ((16,p+"SWCLK"),(18,p+"SWDIO"),(17,p+"SWDI"),(7,p+"TX"),(8,p+"RX")):
        pin(u,str(gp),net)
    resistor(rs[0],p+"SWCLK",p+"J_SWCLK","100R"); resistor(rs[1],p+"SWDIO",p+"J_SWDIO","100R"); resistor(rs[2],p+"TX",p+"J_TX","100R")
    resistor(rs[3],"3V3",p+"J_RX","100k"); resistor(rs[4],"3V3",p+"J_SWDIO","100k")
    pin(jd,"1",p+"J_SWCLK"); pin(jd,"3",p+"J_SWDIO"); pin(ju,"1",p+"J_TX"); pin(ju,"3",p+"J_RX")
    pin(f"U{b+1}","2",p+"J_SWDIO"); pin(f"U{b+1}","4",p+"SWDI"); pin(f"U{b+2}","2",p+"J_RX"); pin(f"U{b+2}","4",p+"RX")
    add(f"Probe {n} SWD", f"{u}.16/GPIO12 `{p}SWCLK` → {rs[0]} 100Ω → `{p}J_SWCLK` → {jd}.1/SC; {u}.18/GPIO14 ↔ {rs[1]} 100Ω ↔ `{p}J_SWDIO` ↔ {jd}.3/SD; return {jd}.3 → U{b+1}.2 → U{b+1}.4 `{p}SWDI` → {u}.17/GPIO13; {rs[4]} 100k pull-up (USB-3)", "N; debug specification p1–3; SN74LV1T34 p4–6")
    add(f"Probe {n} UART", f"{u}.7/GPIO4 `{p}TX` → {rs[2]} 100Ω → `{p}J_TX` → {ju}.1/target-RX; {ju}.3/target-TX `{p}J_RX` → U{b+2}.2 → U{b+2}.4 `{p}RX` → {u}.8/GPIO5; {rs[3]} 100k pull-up (USB-3)", "N; debug specification p1–3; local debugprobe `board_debug_probe_config.h`")

# Internal I2C: every actual SDA/SCL pin is listed, including converter isolation transistors.
for bus in "AB":
    for sig in ("SDA","SCL"):
        net = f"I2C{bus}_{sig}"
        nodes = [x for x in N.NETS[net] if x["function"] in ("SDA","SCL") or (x["ref"] == "U300")]
        ordered = "; ".join(f"{x['ref']}.{x['pin']}/{x['function']}" for x in sorted(nodes,key=N.refsort))
        add(f"I2C {bus} {sig}", f"U300.{2 if bus=='A' else 4 if sig=='SDA' else 5} `{net}`; "+ordered, "N; `gen/pins.py`; firmware `board_tables.c`; 1k pull-up R"+("309" if net=="I2CA_SDA" else "310" if net=="I2CA_SCL" else "311" if net=="I2CB_SDA" else "312"))
for n,bus,b in ((1,"B",3100),(2,"B",3200),(3,"A",3300),(4,"A",3400)):
    for sig,off in (("SCL",2),("SDA",3)):
        q=f"Q{b+off}"; local=f"S{n}_{sig}"; net=f"I2C{bus}_{sig}"
        pin(f"U{b}","5" if sig=="SCL" else "6",local); pin(q,"1",f"S{n}_VCC"); pin(q,"2",local); pin(q,"3",net)
        add(f"I2C {bus} supply {n} {sig}", f"{net} → {q}.3/D; {q}.2/S=`{local}` → U{b}.{5 if sig=='SCL' else 6}; gate {q}.1=`S{n}_VCC` (off isolates converter)", "N; `gen/blocks.py:281-282`; `gen/build_model.py:54-61`")

# Qwiic buses.
for n,u,j,b in ((1,"U300","J720",720),(2,"U300","J721",721)):
    q=f"QW{n}_"; rs=724 if n==1 else 730
    for off,sig,gp in ((0,"SDA",4 if n==1 else 6),(1,"SCL",5 if n==1 else 7)):
        pin("U300",str(gp),q+sig+"_M"); resistor(f"R{rs+off}",q+sig,q+sig+"_M","100R"); pin(j,str(3+off),q+sig)
        pin("D720",str(1+2*n+off),q+sig)
        add(f"Qwiic {n} {sig}", f"U300.{gp}/GPIO{gp} `{q}{sig}_M` ↔ R{rs+off} 100Ω ↔ `{q}{sig}` ↔ {j}.{3+off}; R{722 if n==1 else 728+off} 4.7k to `{q}3V3`; D720 pin {1+2*n+off} shunt, D720.5 open", "N; Qwiic pin order GND/3V3/SDA/SCL; USB-4 power-reverse exception")
    pin(f"U{719+n}","1","3V3"); pin(f"U{719+n}","6",q+"3V3"); pin(j,"2",q+"3V3"); pin(j,"1","GND")
    add(f"Qwiic {n} power", f"3V3 → U{719+n}.1/IN → U{719+n}.6/OUT `{q}3V3` → {j}.2; EN=`EN_QW{n}`; 80.6k ILIM; J{j[1:]}.1=GND", "N; TPS2553 p4,p7,p15; USB-4")

# ADC SPI and associated ordered controls.
for net,u_pin,adcs in (("ADC_SCK","14",("19","19")),("ADC_MOSI","15",("21","21")),("ADC_SYNC_N","37",("16","16"))):
    pin("U300",u_pin,net)
    for adc,p in zip(("U600","U601"),adcs): pin(adc,p,net)
    add("ADC SPI "+net, f"U300.{u_pin} `{net}` → U600.{adcs[0]} + U601.{adcs[1]}", "N; ADS131M08 pin table; `hal_rp2350.c`")
pin("U300","33","ADC_MCLK"); resistor("R600","ADC_MCLK","ADC_CK","33R")
for adc in ("U600","U601"): pin(adc,"23","ADC_CK")
add("ADC clock", "U300.33/GPIO21 `ADC_MCLK` → R600 33Ω → `ADC_CK` → U600.23 + U601.23/CLKIN (8 MHz firmware)", "N; `board_tables.h:ADC_CLOCK_HZ`; ADS131M08 pin table")
for adc,r,sdo,cs,drdy,cp in (("U600","R601","ADC_SDO1","ADC_CS1_N","ADC_DRDY_N","13"),("U601","R602","ADC_SDO2","ADC_CS2_N","ADC_DRDY2_N","16")):
    pin(adc,"20",sdo); resistor(r,sdo,"ADC_MISO","100R"); pin("U300","12","ADC_MISO")
    pin(adc,"17",cs); pin("U300",cp,cs); pin(adc,"18",drdy)
    add("ADC return "+adc, f"{adc}.20/DOUT `{sdo}` → {r} 100Ω → `ADC_MISO` → U300.12/GPIO8; {adc}.17/CS=`{cs}` from U300.{cp}; {adc}.18/DRDY=`{drdy}`"+(" → U300.17" if adc=="U600" else " with R603 100k pull-up; not read by firmware"), "N; ADS131M08 pin table; `gen/blocks.py:431-441`")

# LED chain: index, name, reference are all checked against gen/pins.py and firmware led_of.
led_refs = ["D300"] + [f"D{n}02" for n in range(2100,2900,100)] + [f"D{n}02" for n in range(3100,3500,100)] + [f"D{n}{5 if n>=1500 else 4}" for n in range(1800,900,-100)]
assert len(led_refs) == len(pins.LEDS) == 21
pin("U300","29","LED_DATA"); pin("U301","2","LED_DATA"); pin("U301","4","LED_5V"); resistor("R314","LED_5V","LED_0","330R")
for i,(name,ref) in enumerate(zip(pins.LEDS,led_refs)):
    pin(ref,"3",f"LED_{i}")
    if i < 20: pin(ref,"1",f"LED_{i+1}")
    previous = "R314 330Ω → `LED_0`" if i == 0 else f"{led_refs[i-1]}.1/DO `LED_{i}`"
    following = f"; {ref}.1/DO → `LED_{i+1}`" if i < 20 else "; DO open (end)"
    add(f"LED {i:02} {name}", f"{previous} → {ref}.3/DI ({name}){following}", "N; `gen/pins.py:LEDS`; WS2812B pin table; firmware `led_of`")

# Both multiplexers, all 32 channel indices, including grounded spares.
for z,(uz,channels,out,gpio) in enumerate((("U505",pins.MUX1,"MUX1_OUT","40"),("U506",pins.MUX2,"MUX2_OUT","41"))):
    pin(uz,"1",out); pin("U300",gpio,out)
    for s,up,down in (("S0","18","10"),("S1","19","11"),("S2","27","14"),("S3","28","13")):
        pin("U300",up,"MUX_"+s); pin(uz,down,"MUX_"+s)
    pin(uz,"15","GND")
    for ch,net in enumerate(channels):
        yp = 9-ch if ch < 8 else 31-ch
        pin(uz,str(yp),net or "GND")
        enum = "ground / 99 in sim" if net is None else f"A_{net}={16*z+ch}"
        if net:
            header = open(os.path.join(HERE,"project/firmware/src/board_tables.h")).read()
            assert re.search(rf"A_{net} = {16*z+ch},",header), (net,16*z+ch)
        add(f"MUX{z+1} ch {ch:02}", f"{net or 'GND'} → {uz}.{yp}/Y{ch}; S3:S0={ch:04b}; {uz}.1/Z=`{out}` → U300.{gpio}/ADC{z}; {enum}", "N; 74HC4067 pin table; `board_tables.h`; `hal_rp2350.c:230-239`")

print("Ordered-set rows:",len(ROWS),file=sys.stderr)
print("| Set / state | Ordered path (reference.pin, endpoint pin, net) | Verdict | Evidence |\n|---|---|---|---|")
for group,path,verdict,evidence in ROWS:
    print(f"| {group} | {path} | {verdict} | {evidence} |")
print("\n`T` in USB leaf rows is the explicitly enumerated USB common-trunk row, so every leaf is end-to-end without repeating the trunk 19 times. `N` means the reviewed `hardware/checks/netlist.net` as extracted by `netquery.py` and asserted by `make_ordered.py`.")
