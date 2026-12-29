#!/usr/bin/env python3
"""Every part type the board uses: pins, kinds, supplies, limits, order codes. One place (AGENTS.md).

Pins are transcribed from the data sheets in docs/DATASHEETS.md. tools/check_pins.py compares them with KiCad's own
symbols where KiCad has the part, as a second witness. A pin line is "numbers name kind"; kinds are model.py's, and
"usb" is one leg of a USB pair (its name ends _P or _N, and the pair-polarity rule reads it).
Standard library only: KiCad's Python imports this.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model                                                                                              # noqa: E402
from model import PartType, Pin, Level, two_pin, PWR, GND, IN, OUT, IO, OD, PAS, ANA, NC, USB              # noqa: E402

LOGIC = {IN: dict(vih=Level(frac=0.7), vil=Level(frac=0.3)), OUT: dict(voh=Level(below=0.4), vol=Level(v=0.4)),
         IO: dict(vih=Level(frac=0.7), vil=Level(frac=0.3), voh=Level(below=0.4), vol=Level(v=0.4), hiz=True)}
OWN = "BenchPower:"


def ic(value, pins, fp, lcsc, dom=None, sup=None, ma=None, spec=None, prefix="U", mpn=None, desc="", cite=""):
    """`pins`: lines of "nums name kind". `dom`: the supply pin that powers the logic pins. `sup`: {pin: (min, max,
    absolute maximum)}. `ma`: {pin: typical mA}. `spec`: {pin name: extra limits}."""
    P = []
    for line in pins.strip().splitlines():
        for item in line.split(";"):
            nums, name, kind = item.split()
            s = dict(LOGIC.get(kind, {})) if dom else {}
            s.update((spec or {}).get(name, {}))
            for n in nums.split(","):
                P.append(Pin(n, name, kind, dom if kind in (IN, OUT, IO, OD) else None, **s))
    supplies = {k: dict(vmin=v[0], vmax=v[1], absmax=v[2], cite=cite) for k, v in (sup or {}).items()}
    return PartType(value, P, mpn=mpn or value, lcsc=lcsc, footprint=fp, supplies=supplies, current=ma or {},
                    cite=cite, provisional=False, desc=desc, prefix=prefix)


# ---- two-pin parts --------------------------------------------------------------------------------------------------
def R(v, pkg="0402", lcsc=""): return two_pin("R", v, pkg, lcsc)
def C(v, pkg="0402", lcsc=""): return two_pin("C", v, pkg, lcsc)
def L(v, pkg, lcsc=""): return two_pin("L", v, pkg, lcsc)
def FB(v, pkg="0603", lcsc=""): return two_pin("FB", v, pkg, lcsc)
def D(v, pkg, lcsc=""): return two_pin("D", v, pkg, lcsc)          # pin 1 the cathode, 2 the anode, as KiCad's Device:D
def F(v, pkg, lcsc=""): return two_pin("F", v, pkg, lcsc)

SS34, SS54 = D("SS34", "SMA", "C8678"), D("SS54", "SMA", "C22452")
TVS20 = D("SMF20A", "SOD-123F", "C353298")
TVS_IN = D("SMBJ24CA", "SMB", "C908853")
TVS_BUS = D("SMBJ15A", "SMB", "C188412")
ZENER12 = D("BZT52C12", "SOD-123", "C173429")
ESD24 = D("PESD24VF1BL", "SOD-882", "C2443373")
SH1M, SH5M = R("1m", "2512", "C2903470"), R("5m", "2512", "C393074")
SH10M, SH20M = R("10m", "1206", "C188070"), R("20m", "1206", "C5375397")
R75K_01, R10K_01 = R("75k 0.1%", "0402", "C728563"), R("10k 0.1%", "0402", "C190095")          # the 5 V rail's feedback: 1 % each would cost a USB-C port its 4.75 V
L_SUP, L_5V, L_3V3 = L("4u7", "FXL1040", "C167230"), L("3u3", "MWSA1004S", "C408483"), L("4u7", "FXL0630", "C167220")
L_RP = L("3u3", "AOTA-B201610", "C42411119")
E220 = C("220u", "CP8x10", "C72497")
E100 = C("100u", "CP6.3x7.7", "C2836437")
C22 = C("22u", "1206", "C12891")
FUSE = F("25A", "2410", "C49305069")
NTC = two_pin("TH", "10k NTC", "0402", "C77131")
BEAD = FB("600R", "0603")
R_PLUG = R("0R47", "0603", "C326953")          # damps the PC's 5 V when its cable is pushed in

# ---- the isolator and the hubs ---------------------------------------------------------------------------------------
ADUM3165 = ic("ADuM3165", """1 VBUS1 pwr; 3 VDD1 ana
    2,4,7,10 GND1 gnd; 5 XI1 ana; 6 XO1 ana; 8 UD_P usb; 9 UD_N usb
    11,15,16,17,19 GND2 gnd; 12 DD_P usb; 13 DD_N usb; 14 PGOOD out; 18 VDD2 pwr; 20 VBUS2 pwr""",
    "Package_SO:SSOP-20_5.3x7.2mm_P0.65mm", "C7457605", dom="VDD2", mpn="ADUM3165BRSZ-RL",
    sup=dict(VBUS1=(4.5, 5.5, 6.5), VBUS2=(3.0, 3.6, 6.5), VDD2=(3.0, 3.5, 3.6)), ma=dict(VBUS1=60, VDD2=60),
    desc="480 Mbit/s USB isolator, 3.75 kV rms", cite="ADuM3165 Rev. B")
USB2514B = ic("USB2514B", """1 DN1_N usb; 2 DN1_P usb; 3 DN2_N usb; 4 DN2_P usb; 6 DN3_N usb; 7 DN3_P usb; 8 DN4_N usb; 9 DN4_P usb
    30 UP_N usb; 31 UP_P usb; 5,10,29,36 VDDA33 pwr; 15,23 VDD33 pwr; 37 VSS gnd; 11 TEST pas
    12 PRTPWR1 nc; 16 PRTPWR2 nc; 18 PRTPWR3 nc; 20 PRTPWR4 nc; 13 OCS1 nc; 17 OCS2 nc; 19 OCS3 nc; 21 OCS4 nc
    14 CRFILT ana; 34 PLLFILT ana; 35 RBIAS ana; 22 NON_REM1 in; 24 CFG_SEL0 in; 25 CFG_SEL1 in; 28 NON_REM0 in
    26 RESET_N in; 27 VBUS_DET in; 32 XTALOUT ana; 33 XTALIN ana""",
    "Package_DFN_QFN:QFN-36-1EP_6x6mm_P0.5mm_EP3.7x3.7mm_ThermalVias", "C16251", dom="VDD33", mpn="USB2514B-AEZC-TR",
    sup=dict(VDDA33=(3.0, 3.6, 4.6), VDD33=(3.0, 3.6, 4.6)), ma=dict(VDD33=155), desc="4-port USB 2.0 hub", cite="DS00001692C")
TS5USBC = ic("TS5USBC402", """A1 SEL1 in; B2 SEL2 in; B4 OE in; A4 FLT pas; B1 VCC pwr; B3 GND gnd
    A2 D_P usb; A3 D_N usb; C3 D1_P usb; C4 D1_N usb; C1 D2_P ana; C2 D2_N ana""",
    OWN + "Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm", "C2872261", dom="VCC", mpn="TS5USBC402YFPR",
    sup=dict(VCC=(2.3, 5.5, 6.0)), ma=dict(VCC=0.1),
    spec={k: dict(vih=Level(v=1.4), vil=Level(v=0.5)) for k in ("SEL1", "SEL2", "OE")},
    desc="USB 2.0 cross switch, 20 V on the connector's side", cite="SCDS375A")
SRV05 = ic("SRV05-4", "1 IO1 pas; 3 IO2 pas; 4 IO3 pas; 6 IO4 pas; 2 GND gnd; 5 VCC pas", "Package_TO_SOT_SMD:SOT-23-6", "C7420376",
           prefix="D", desc="four steering diodes and a 6 V clamp; VCC may stay open")
USBLC6 = ic("USBLC6-2SC6", "1,6 IO1 pas; 3,4 IO2 pas; 2 GND gnd; 5 VBUS pwr", "Package_TO_SOT_SMD:SOT-23-6", "C7519",
            sup=dict(VBUS=(0, 5.5, 6)), prefix="D", desc="USB ESD clamp")

# ---- power -----------------------------------------------------------------------------------------------------------
EFUSE = ic("TPS259474L", """5 IN ana; 6 OUT ana; 8 GND gnd; 1 EN ana; 2 OVLO ana; 3 PG nc; 4 PGTH ana; 7 DVDT ana; 9 ILM ana; 10 ITIMER ana""",
           OWN + "Texas_RPW0010A_VQFN-HR-10_2x2mm_P0.45mm", "C2864845", mpn="TPS259474LRPWR", desc="electronic fuse, latching", cite="SLVSFC9C",
           spec=dict(EN=dict(abs_v=6.5), OVLO=dict(abs_v=6.5)))
INA = ic("INA226", "10 IN+ ana; 9 IN- ana; 8 VBUS ana; 6 VS pwr; 7 GND gnd; 2 A0 ana; 1 A1 ana; 4 SDA od; 5 SCL in; 3 ALERT od",
         "Package_SO:MSOP-10_3x3mm_P0.5mm", "C49851", dom="VS", mpn="INA226AIDGSR", sup=dict(VS=(2.7, 5.5, 6.0)), ma=dict(VS=0.35),
         spec=dict(ALERT=dict(abs_v=6.0), SDA=dict(abs_v=6.0)), desc="current and voltage monitor (INA237AIDGSR fits too)", cite="SBOS547C")
TPS55288 = ic("TPS55288", """3 VIN pwr; 4 EN ana; 1 DR1L ana; 2 DR1H ana; 22 BOOT1 ana; 23 SW1 ana; 21,25 SW2 ana; 20 BOOT2 ana
    11,26 VOUT ana; 12 ISP ana; 13 ISN ana; 14 FB_INT nc; 5 SCL in; 6 SDA od; 7 DITH ana; 8 FSW ana; 15 MODE ana; 16 CDC nc
    17 ILIM ana; 18 COMP ana; 19 VCC ana; 9,24 PGND gnd; 10 AGND gnd""", OWN + "Texas_RPM0026A_VQFN-HR-26_3.5x4mm_P0.5mm", "C2864583",
    mpn="TPS55288RPMR", sup=dict(VIN=(2.7, 36, 40)), ma=dict(VIN=1), spec=dict(EN=dict(abs_v=20)), desc="I2C buck-boost converter", cite="SLVSF01B")
TPS56A37 = ic("TPS56A37", """8 VIN pwr; 1 EN ana; 2 FB ana; 3 AGND gnd; 4 PG nc; 5 SS ana; 6 SW ana; 7 BOOT ana; 9 PGND gnd; 10 MODE ana""",
    OWN + "Texas_RPA0010A_VQFN-HR-10_3x3mm", "C22392669", mpn="TPS56A37RPAR", sup=dict(VIN=(4.5, 28, 32)), ma=dict(VIN=1),
    spec=dict(EN=dict(abs_v=6)), desc="10 A buck converter", cite="SLVSHC9")
TPS62933P = ic("TPS62933P", "3 VIN pwr; 2 EN ana; 1 RT nc; 8 FB ana; 7 PG od; 6 BST ana; 5 SW ana; 4 GND gnd", "Package_TO_SOT_SMD:SOT-583-8",
    "C5219254", mpn="TPS62933PDRLR", sup=dict(VIN=(3.8, 30, 32)), ma=dict(VIN=0.2), spec=dict(EN=dict(abs_v=6)), desc="3 A buck converter", cite="SLUSEA4D")
LM74800 = ic("LM74800", """2 A ana; 12 C ana; 1 DGATE ana; 10 VS pwr; 11 CAP ana; 8 HGATE ana; 9 OUT ana; 3 VSNS ana; 4 SW ana; 5 OV ana; 6 EN ana
    7 GND gnd; 13 RTN nc""", "Package_SON:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm", "C3215600", mpn="LM74800QDRRRQ1",
    sup=dict(VS=(3, 65, 70)), ma=dict(VS=0.4), spec=dict(EN=dict(abs_v=70), OV=dict(abs_v=70)), desc="ideal diode and cut-off controller; pad 13 FLOATS", cite="SNOSD95C")
def nfet(value, fp, lcsc, desc, d="5"):                      # KiCad's footprints call the whole drain pad 5 (the maker: 5 to 8 and the tab)
    return ic(value, "1,2,3 S pas; 4 G ana; %s D pas" % d, fp, lcsc, prefix="Q", desc=desc)
FET_IN = nfet("BSC014N04LS", "Package_TO_SOT_SMD:TDSON-8-1", "C2760081", "40 V, 1.4 mohm")
FET_SUP = nfet("AON7544", "Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET", "C315567", "30 V, 5 mohm")
NMOS = ic("2N7002", "1 G ana; 2 S pas; 3 D pas", "Package_TO_SOT_SMD:SOT-23", "C8545", prefix="Q", desc="small N-channel FET")
BAT54C = ic("BAT54C", "1 A1 pas; 2 A2 pas; 3 K pas", "Package_TO_SOT_SMD:SOT-23", "C37704", prefix="D", desc="two Schottky diodes, common cathode")
TPS2553 = ic("TPS2553", "1 IN pwr; 2 GND gnd; 3 EN in; 4 FAULT nc; 5 ILIM ana; 6 OUT ana", "Package_TO_SOT_SMD:SOT-23-6", "C55266", dom="IN",
             mpn="TPS2553DBVR", sup=dict(IN=(2.5, 6.5, 7)), ma=dict(IN=0.1), spec=dict(EN=dict(vih=Level(v=1.1), vil=Level(v=0.66))),
             desc="limited switch, blocks reverse", cite="SLVS841")

# ---- logic ----------------------------------------------------------------------------------------------------------
_P = "; ".join("%d P%d%d io" % (n, a, b) for n, (a, b) in zip(list(range(1, 9)) + list(range(10, 18)), [(a, b) for a in (0, 1) for b in range(8)]))
TCA6416 = ic("TCA6416A", _P + "; 9 GND gnd; 18 ADDR ana; 19 SCL in; 20 SDA od; 21 VCCP pwr; 22 INT nc; 23 VCCI pwr; 24 RESET in; 25 EP gnd",
    "Package_DFN_QFN:WQFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm", "C182336", dom="VCCP", mpn="TCA6416ARTWR", sup=dict(VCCI=(1.65, 5.5, 6.5), VCCP=(1.65, 5.5, 6.5)),
    ma=dict(VCCP=0.1), desc="16-line I2C expander with reset", cite="SCPS194F")
_Q = "; ".join("%d P%d%d io" % (n, a, b) for n, (a, b) in zip(list(range(4, 12)) + list(range(13, 21)), [(a, b) for a in (0, 1) for b in range(8)]))
TCA9539 = ic("TCA9539", _Q + "; 12 GND gnd; 21 A0 ana; 2 A1 ana; 22 SCL in; 23 SDA od; 24 VCC pwr; 1 INT nc; 3 RESET in",
    "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "C131972", dom="VCC", mpn="TCA9539PWR", sup=dict(VCC=(1.65, 5.5, 6)), ma=dict(VCC=0.1),
    desc="16-line I2C expander with reset, 0x74 to 0x77", cite="TCA9539")
MUX = ic("74HC4067", "1 Z ana; " + "; ".join("%d Y%d ana" % (n, k) for n, k in zip(range(2, 10), range(7, -1, -1))) + "; " +
    "; ".join("%d Y%d ana" % (n, k) for n, k in zip(range(16, 24), range(15, 7, -1))) + "; 10 S0 in; 11 S1 in; 14 S2 in; 13 S3 in; 15 E in; 12 GND gnd; 24 VCC pwr",
    "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm", "C179326", dom="VCC", mpn="74HC4067PW,118", sup=dict(VCC=(2, 10, 11)), ma=dict(VCC=0.1), desc="16-way analog switch")
ADC = ic("ADS131M08", "; ".join("%d AIN%dP ana; %d AIN%dN ana" % (p, k, n, k) for k, (p, n) in enumerate([(29, 30), (32, 31), (1, 2), (4, 3), (5, 6), (8, 7), (9, 10), (12, 11)])) +
    """; 13,28 AGND gnd; 25 DGND gnd; 14 REFIN ana; 15 AVDD pwr; 26 DVDD pwr; 24 CAP ana; 27 NCP nc; 22 XTAL2 nc; 23 CLKIN in
    17 CS in; 18 DRDY out; 19 SCLK in; 20 DOUT out; 21 DIN in; 16 SYNC in""", "Package_QFP:TQFP-32_5x5mm_P0.5mm", "C2862610", dom="DVDD", mpn="ADS131M08IPBSR",
    sup=dict(AVDD=(2.7, 3.6, 3.9), DVDD=(1.65, 3.6, 3.9)), ma=dict(AVDD=5, DVDD=1), desc="8-channel 24-bit ADC", cite="SBAS950B")
LEVEL = ic("SN74LV1T34", "1 NC nc; 2 A ana; 3 GND gnd; 4 Y out; 5 VCC pwr", "Package_TO_SOT_SMD:SOT-353_SC-70-5", "C78541", dom="VCC", mpn="SN74LV1T34DCKR",
           sup=dict(VCC=(1.6, 5.5, 7)), ma=dict(VCC=0.1), desc="buffer that reads 1.8 V logic at 3.3 V")
AHCT = ic("SN74AHCT1G125", "1 OE ana; 2 A in; 3 GND gnd; 4 Y out; 5 VCC pwr", "Package_TO_SOT_SMD:SOT-23-5", "C7484", dom="VCC", mpn="SN74AHCT1G125DBVR",
          sup=dict(VCC=(4.5, 5.5, 7)), ma=dict(VCC=0.1), spec=dict(A=dict(vih=Level(v=2.0), vil=Level(v=0.8), above_rail=7, abs_v=7)), desc="3.3 V to 5 V for the LED chain")
OPTO = ic("GAQY212GS", "1 A pas; 2 K pas; 3 O1 pas; 4 O2 pas", "Package_SO:SO-4_4.4x4.3mm_P2.54mm", "C7435107", prefix="U", desc="photo-relay, 60 V, 0.8 A")
RGB = ic("WS2812B-2020", "1 DO out; 2 GND gnd; 3 DI in; 4 VDD pwr", "LED_SMD:LED_WS2812B-2020_PLCC4_2.0x2.0mm", "C52917434", dom="VDD", prefix="D",
         sup=dict(VDD=(3.3, 5.3, 5.3)), ma=dict(VDD=6), desc="addressable RGB LED")       # its sheet's "maximum rated" range is 3.3 to 5.3 V

# RP2350 data sheet, table of QFN-60 pins; checked against KiCad's RP2350A symbol by tools/check_pins.py
GPIO_PIN = {0: 2, 1: 3, 2: 4, 3: 5, 4: 7, 5: 8, 6: 9, 7: 10, 8: 12, 9: 13, 10: 14, 11: 15, 12: 16, 13: 17, 14: 18, 15: 19, 16: 27, 17: 28, 18: 29,
            19: 31, 20: 32, 21: 33, 22: 34, 23: 35, 24: 36, 25: 37, 26: 40, 27: 41, 28: 42, 29: 43}
RP2354A = ic("RP2354A", "; ".join("%d GPIO%d io" % (p, g) for g, p in GPIO_PIN.items()) +
    """; 1,11,20,30,38,45 IOVDD pwr; 6,23,39 DVDD ana; 44 ADC_AVDD pwr; 46 VREG_AVDD ana; 47 VREG_PGND gnd; 48 VREG_LX ana; 49 VREG_VIN pwr; 50 VREG_FB ana
    51 USB_DM usb; 52 USB_DP usb; 53 USB_OTP_VDD pwr; 54 QSPI_IOVDD pwr; 55 QSPI_SD3 nc; 56 QSPI_SCLK nc; 57 QSPI_SD0 nc; 58 QSPI_SD2 nc; 59 QSPI_SD1 nc
    60 QSPI_SS ana; 21 XIN ana; 22 XOUT ana; 24 SWCLK ana; 25 SWDIO ana; 26 RUN ana; 61 GND gnd""",
    OWN + "RP2350A_QFN-60_7x7mm_P0.4mm_RPi", "C41378174", dom="IOVDD", sup=dict(IOVDD=(3.0, 3.6, 3.63), ADC_AVDD=(3.0, 3.6, 3.63), VREG_VIN=(2.7, 5.5, 5.8),
    USB_OTP_VDD=(3.135, 3.6, 3.63), QSPI_IOVDD=(3.0, 3.6, 3.63)), ma=dict(IOVDD=50), desc="microcontroller, 2 MB flash inside", cite="RP2350 data sheet")


def crystal(value, lcsc, mpn):
    return ic(value, "1 X1 pas; 3 X2 pas; 2,4 GND gnd", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", lcsc, prefix="Y", mpn=mpn, desc="crystal")
# X12: Raspberry Pi's choice for the RP2350 is the ABM8-272-T3 (C20625731), oversold at JLCPCB on the day of rev A's order; the boards have Starwave's X322541201210A
# (HANDOFF.md section 2 has the comparison). For another order take the ABM8 again if it is there.
X12, X24 = crystal("12MHz", "C5128505", "X322541201210A"), crystal("24MHz", "C70583", "X322524MMB4SI")

# ---- connectors -----------------------------------------------------------------------------------------------------
def conn(value, pins, fp, lcsc, desc, mpn=None, prefix="J"):
    return ic(value, pins, fp, lcsc, prefix=prefix, desc=desc, mpn=mpn)
USBC_J = conn("USB-C", "A1,A12,B1,B12 GND gnd; A4,A9,B4,B9 VBUS ana; A5 CC1 ana; B5 CC2 ana; A6,B6 D_P usb; A7,B7 D_N usb; A8 SBU1 nc; B8 SBU2 nc; SH SHIELD pas",
              "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948", "USB-C receptacle, 5 A", "TYPE-C-31-M-12")
USBA_J = conn("USB-A", "1 VBUS ana; 2 D_N usb; 3 D_P usb; 4 GND gnd; SH SHIELD pas", "Connector_USB:USB_A_Connfly_DS1095", "C19944603", "USB-A receptacle, 1.5 A", "DS1095-WNR0")
BARREL = conn("5.5x2.1", "1 TIP ana; 2 SLEEVE gnd; 3 SWITCH nc", OWN + "BarrelJack_XKB_DC-005-5A-2.0_Horizontal", "C381116", "barrel jack, 5 A, centre positive", "DC-005-5A-2.0")
TERM = conn("5.08 2P", "1 P ana; 2 N gnd", "BenchPower:Terminal_KF2EDGR_1x02_P5.08mm_Horizontal", "C441204", "pluggable terminal, 15 A", "KF2EDGR-5.08-2P")
XT60 = conn("XT60", "1 N gnd; 2 P ana", OWN + "XT60PW-M_Amass2025", "C98732", "12 V input", "XT60PW-M")
SH3 = conn("SH 1x3", "1 P1 pas; 2 GND gnd; 3 P3 pas; MP MP pas", "Connector_JST:JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal", "C160403", "Raspberry Pi debug connector", "SM03B-SRSS-TB(LF)(SN)")
SH4 = conn("Qwiic", "1 GND gnd; 2 3V3 ana; 3 SDA pas; 4 SCL pas; MP MP pas", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", "C160404", "Qwiic socket", "SM04B-SRSS-TB(LF)(SN)")
HDR16 = conn("2x8", "; ".join("%d P%d pas" % (k, k) for k in range(1, 17)), "Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Vertical", "C68234", "2 x 8 header, 2.54 mm")
BUTTON = conn("button", "1 A pas; 2 B pas", "Button_Switch_SMD:SW_SPST_TS-1088-xR020", "C720477", "push button", "TS-1088-AR02016", prefix="SW")
