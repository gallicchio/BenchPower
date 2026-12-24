#!/usr/bin/env python3
"""pintable.py - the 60 pins and the pad of the RP2354A: the name typed here from the RP2350 data sheet's Figure 2 (QFN-60, read as a picture), against the
symbol's pin name and the net in KiCad's netlist, for U300, U350 and U400. Prints the report's table. Reads only."""
import importlib.util, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("nd", os.path.join(HERE, "..", "netdump.py")); nd = importlib.util.module_from_spec(spec); spec.loader.exec_module(nd)
parts, nets = nd.load()
# Figure 2 of the data sheet, going round from pin 1 (left side top to bottom, bottom left to right, right side bottom to top, top right to left)
FIG2 = ("IOVDD GPIO0 GPIO1 GPIO2 GPIO3 DVDD GPIO4 GPIO5 GPIO6 GPIO7 IOVDD GPIO8 GPIO9 GPIO10 GPIO11 "
        "GPIO12 GPIO13 GPIO14 GPIO15 IOVDD XIN XOUT DVDD SWCLK SWDIO RUN GPIO16 GPIO17 GPIO18 IOVDD "
        "GPIO19 GPIO20 GPIO21 GPIO22 GPIO23 GPIO24 GPIO25 IOVDD DVDD GPIO26_ADC0 GPIO27_ADC1 GPIO28_ADC2 GPIO29_ADC3 ADC_AVDD IOVDD "
        "VREG_AVDD VREG_PGND VREG_LX VREG_VIN VREG_FB USB_DM USB_DP USB_OTP_VDD QSPI_IOVDD QSPI_SD3 QSPI_SCLK QSPI_SD0 QSPI_SD2 QSPI_SD1 QSPI_SS GND").split()
assert len(FIG2) == 61
WANT = {"IOVDD": "3.3 V, 100 nF at the pin", "DVDD": "1.1 V from the regulator; 100 nF (4.7 uF at pin 23)", "ADC_AVDD": "3.3 V, 100 nF", "USB_OTP_VDD": "3.3 V (3.135 V at least), 100 nF",
        "QSPI_IOVDD": "3.3 V (RP2354: 2.97 V at least), 100 nF", "VREG_AVDD": "3.3 V through 33 ohm, 4.7 uF to ground", "VREG_PGND": "ground", "VREG_LX": "3.3 uH to 1.1 V",
        "VREG_VIN": "3.3 V, 4.7 uF at the pin", "VREG_FB": "the 1.1 V at the output capacitor", "USB_DM": "27 ohm in series", "USB_DP": "27 ohm in series",
        "QSPI_SS": "1 k to the BOOTSEL switch; nothing else (flash inside)", "XIN": "crystal, 15 pF", "XOUT": "1 k, then crystal and 15 pF", "RUN": "pulled up inside; a switch to ground",
        "SWCLK": "debug socket pin 1 (100 ohm)", "SWDIO": "debug socket pin 3 (100 ohm)", "GND": "ground"}
bad = 0
print("| pin | data sheet (Fig. 2) | symbol | U300 net | U350 / U400 net | the guide and data sheet want | verdict |")
print("|---:|---|---|---|---|---|---|")
for i, name in enumerate(FIG2, 1):
    row = []
    for u in ("U300", "U350", "U400"):
        fn, net = parts[u]["pins"][str(i)]
        sym = re.sub(r"_\d+$", "", fn)
        if sym != name.split("_ADC")[0]: bad += 1; sym += " **DIFFERS**"
        row.append((sym, re.sub(r"unconnected-\(.*\)", "open", net)))
    p1 = row[1][1]; p2 = row[2][1]
    same = p1.replace("P1", "P2").replace("PRB1", "PRB2") == p2
    probes = p1 if p1 == p2 else ("%s / %s" % (p1, p2) if same else "%s / %s **NOT ALIKE**" % (p1, p2))
    want = WANT.get(name, "open (flash inside)" if name.startswith("QSPI_S") else "see the table of GPIOs")
    print("| %d | %s | %s | %s | %s | %s | ok |" % (i, name, row[0][0], row[0][1], probes, want))
print("\n%d names differ between the data sheet's figure and the symbol" % bad, file=sys.stderr)
