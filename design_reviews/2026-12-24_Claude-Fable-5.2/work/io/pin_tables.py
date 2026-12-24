#!/usr/bin/env python3
"""Pin tables for the report: the data sheet's pin names, typed here from the package drawings as looked at (pictures), against the netlist.
A name in the netlist's symbol that differs from the data sheet's for that pin number is printed as a fault.   python3 -B pin_tables.py > pin_tables.md"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import netdump
parts, nets = netdump.load()
P = lambda a, b: ["P%d%d" % (a, k) for k in b]
DS = {
 # TCA6416A SCPS194F figure 5-2 and table 5-1, column QFN (RTW)
 "TCA6416A": dict(zip(map(str, range(1, 26)), P(0, range(8)) + ["GND"] + P(1, range(8)) + ["ADDR", "SCL", "SDA", "VCCP", "INT", "VCCI", "RESET", "EP"])),
 # TCA9539 SCPS202C page 3, PW column
 "TCA9539": dict(zip(map(str, range(1, 25)), ["INT", "A1", "RESET"] + P(0, range(8)) + ["GND"] + P(1, range(8)) + ["A0", "SCL", "SDA", "VCC"])),
 # 74HC4067 Nexperia rev 9, figure "PW package SOT355-1"
 "74HC4067": dict(zip(map(str, range(1, 25)), ["Z", "Y7", "Y6", "Y5", "Y4", "Y3", "Y2", "Y1", "Y0", "S0", "S1", "GND", "S3", "S2", "E", "Y15", "Y14", "Y13", "Y12", "Y11", "Y10", "Y9", "Y8", "VCC"])),
 # ADS131M08 SBAS950B figure 5-1 (PBS) and table 5-1, column TQFP
 "ADS131M08": dict(zip(map(str, range(1, 33)), ["AIN2P", "AIN2N", "AIN3N", "AIN3P", "AIN4P", "AIN4N", "AIN5N", "AIN5P", "AIN6P", "AIN6N", "AIN7N", "AIN7P", "AGND", "REFIN", "AVDD", "SYNC", "CS", "DRDY", "SCLK", "DOUT", "DIN", "XTAL2", "CLKIN", "CAP", "DGND", "DVDD", "NCP", "AGND", "AIN0P", "AIN0N", "AIN1N", "AIN1P"])),
 # GAQY212GS rev 1 page 1: 1 LED anode, 2 LED cathode, 3 and 4 drains
 "GAQY212GS": {"1": "A", "2": "K", "3": "O1", "4": "O2"},
 # WS2812B-2020-V6 page 2
 "WS2812B-2020": {"1": "DO", "2": "GND", "3": "DI", "4": "VDD"},
 # SN74AHCT1G125 SCLS378P, DBV
 "SN74AHCT1G125": {"1": "OE", "2": "A", "3": "GND", "4": "Y", "5": "VCC"},
}
ONE = {"TCA6416A": "U500", "TCA9539": "U504", "74HC4067": "U505", "ADS131M08": "U600", "GAQY212GS": "U700", "WS2812B-2020": "D300", "SN74AHCT1G125": "U301"}
bad = 0
for v, table in DS.items():
    refs = sorted([r for r, p in parts.items() if p["value"] == v], key=netdump.KEY)
    for r in refs:
        for pin, (fn, n) in parts[r]["pins"].items():
            name = fn.rsplit("_", 1)[0]
            if table.get(pin) != name: bad += 1; print("NAME DIFFERENT", r, pin, name, table.get(pin))
        if set(parts[r]["pins"]) != set(table): 
            miss = set(table) - set(parts[r]["pins"])
            if not (v == "WS2812B-2020" and miss == {"1"}): bad += 1; print("PINS DIFFERENT", r, miss)
    print("\n**%s** (%s; table for %s, the others checked the same way by the script)\n\n| Pin | Data sheet | Net at %s |" % (v, " ".join(refs[:8]) + (" ..." if len(refs) > 8 else ""), ONE[v], ONE[v]))
    print("|---|---|---|")
    for pin in sorted(table, key=netdump.PK):
        print("| %s | %s | %s |" % (pin, table[pin], parts[ONE[v]]["pins"].get(pin, ("", "-"))[1].replace("unconnected-(%s-" % ONE[v], "open (").replace("-Pad", " pad ")))
print("\nsymbol names against the data sheets' for every pin of every such part: %d different" % bad)
