#!/usr/bin/env python3
"""The circuit: each block adds its parts to the model and connects their pins by name. Nothing here draws.

References say where a part belongs. Shared blocks use three digits (1xx USB tree, 2xx input and rails, 3xx controller,
4xx probes, 5xx expanders, multiplexers, headers). Repeated cells use four: 11xx to 18xx USB ports 1 to 8, 21xx to 28xx
the 12 V outputs, 31xx to 34xx the programmable supplies, so a tile laid once is found again by its last two digits.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design, lib, model, pins                                                                                   # noqa: E402
R, C = lib.R, lib.C
RV = lambda name: R(design.fmt_r(design.V[name]))
G, PCG = "GND", "PC_GND"


class Cell:
    """Numbers parts within a block: Cell(c, 1100).R("10k", a, b) is R1100, then R1101, in the order of the code."""
    def __init__(self, c, base, block):
        self.c, self.base, self.n = c, base, {}
        c.block = block
    def ref(self, prefix):
        k = self.n.get(prefix, 0)
        self.n[prefix] = k + 1
        return "%s%d" % (prefix, self.base + k)
    def two(self, ptype, a, b):
        return self.c.two(self.ref(ptype.prefix), ptype, a, b)
    def R(self, v, a, b, pkg="0402"): return self.two(R(v, pkg), a, b)
    def C(self, v, a, b, pkg="0402"): return self.two(C(v, pkg), a, b)
    def add(self, ptype, **conn): return self.c.add(self.ref(ptype.prefix), ptype, **conn)


def rails(c):
    c.rail("12V_IN", 12.0, lo=11.4, hi=12.6, source="the bench supply, at the XT60")
    c.rail("PC_5V", 5.0, lo=4.5, hi=5.25, source="the PC's USB port")
    c.rail(PCG, 0.0, source="the PC's ground: joined to nothing on the bench side")
    c.regulator("U200", "OUT", "12V", 12.0, 0.05, "12V_IN", kind="switch", dropout=0.15)
    c.regulator("U210", "SW", "5V", 5.10, 0.025, "12V", kind="buck", dropout=1.5, imax=10000, eff=0.92)
    c.regulator("U220", "SW", "3V3", 3.328, 0.03, "12V", kind="buck", dropout=1.5, imax=3000, eff=0.88)


def monitor(k, name, plus, minus, bus_v, alert):
    bus, addr, _ = pins.MONITOR[name]
    lines = [G, "3V3", "I2C%s_SDA" % bus, "I2C%s_SCL" % bus]             # table 6-2: A1 A0 as GND, VS, SDA, SCL
    a = addr - 0x40
    k.add(lib.INA, **{"IN+": plus, "IN-": minus, "VBUS": bus_v, "VS": "3V3", "GND": G, "A0": lines[a & 3], "A1": lines[a >> 2],
                      "SDA": "I2C%s_SDA" % bus, "SCL": "I2C%s_SCL" % bus, "ALERT": alert})
    k.C("100n", "3V3", G)


def fuse(k, tag, vin, vout, enable, r_ilm, ovlo):
    """An electronic fuse. Its enable node EN_<tag> is fed from the expander through 10 k, held low by 100 k, and pulled
    low by the monitor's alarm."""
    en = "ENA_" + tag
    k.add(lib.EFUSE, IN=vin, OUT=vout, GND=G, EN=en, OVLO=ovlo, PGTH=G, DVDT="DVDT_" + tag, ILM="ILM_" + tag, ITIMER="ITIM_" + tag)
    k.C("1u", vin, G, "0603")
    k.R("10k", enable, en)
    k.R("100k", en, G)
    k.two(RV(r_ilm), "ILM_" + tag, G)
    k.C("4n7", "DVDT_" + tag, G)
    k.C("2n2", "ITIM_" + tag, G)
    k.c.rest_low.append((en, "off with no firmware"))
    return en


def output_guard(k, net, bleed):
    k.two(lib.TVS20, net, G)
    k.two(lib.SS34, net, G)                  # the fuse's output stands only 0.8 V below ground
    k.R(bleed, net, G, "0805")
    k.two(lib.C22, net, G)


def led(k, name):
    i = pins.LEDS.index(name)
    k.add(lib.RGB, DI="LED_%d" % i, DO="LED_%d" % (i + 1) if i + 1 < len(pins.LEDS) else None, VDD="5V", GND=G)
    k.C("100n", "5V", G)


# ---- upstream: the PC's side, the isolator, the hubs ------------------------------------------------------------------
def upstream(c):
    k = Cell(c, 100, "upstream")
    k.add(lib.USBC_J, GND=PCG, VBUS="PC_VBUS", CC1="PC_CC1", CC2="PC_CC2", D_P="PC_DP", D_N="PC_DM", SHIELD=PCG)
    k.R("5k1", "PC_CC1", PCG); k.R("5k1", "PC_CC2", PCG)
    k.two(lib.R_PLUG, "PC_VBUS", "PC_5V")          # a cable pushed in live rings the ceramics: 5.7 V at the most (estimate), with the bead that stood here until 2026-12-26 6.9; U100 bears 6.5.
    # The bead had up to 0.45 ohm as well. 10 uF would have helped less and passed the 10 uF that USB allows (design_reviews/2026-12-26_Claude-Opus-5.6, F3)
    k.add(lib.USBLC6, IO1="PC_DP", IO2="PC_DM", GND=PCG, VBUS="PC_5V")
    k.C("4u7", "PC_5V", PCG, "0603"); k.C("100n", "PC_5V", PCG)
    k.add(lib.ADUM3165, VBUS1="PC_5V", GND1=PCG, VDD1="PC_VDD1", XI1="PC_XI", XO1="PC_XO", UD_P="PC_DP", UD_N="PC_DM",
          GND2=G, DD_P="H0_UP_DP", DD_N="H0_UP_DM", PGOOD="HOST_PRESENT", VDD2="3V3", VBUS2="3V3")
    k.C("100n", "PC_VDD1", PCG)
    k.add(lib.X24, X1="PC_XI", X2="PC_XO", GND=PCG)
    k.C("8p2", "PC_XI", PCG); k.C("8p2", "PC_XO", PCG)
    k.C("100n", "3V3", G); k.C("100n", "3V3", G)
    c.pair("PC", "PC_DP", "PC_DM"); c.pair("H0_UP", "H0_UP_DP", "H0_UP_DM")
    # each hub: its upstream pair, its downstream pairs in port order, its reset, what tells it a host is there
    hub(c, 120, "H0", "H0_UP", ["HS_UP", "HA_UP", "HC_UP", "MCU"], "PG_3V3", "HOST_PRESENT")
    hub(c, 140, "HS", "HS_UP", ["PRB1", "PRB2", None, None], "PG_3V3", "3V3")
    hub(c, 160, "HA", "HA_UP", ["HD1", "HD2", "HD3", "HD4"], "HUBA_RST_N", "3V3")
    hub(c, 180, "HC", "HC_UP", ["HD5", "HD6", "HD7", "HD8"], "HUBC_RST_N", "3V3")
    c.block = "upstream"
    # held low until 3.3 V is good; the expander can pull it down, and PG_3V3 must stay high for the other two hubs meanwhile (design.py)
    c.two("R198", R(design.fmt_r(design.V["R_HUBRST"])), "PG_3V3", "HUBA_RST_N")
    c.two("R199", R(design.fmt_r(design.V["R_HUBRST"])), "PG_3V3", "HUBC_RST_N")


def hub(c, base, h, up, down, reset, vbus_det):
    k = Cell(c, base, "upstream")
    conn = {}
    for i, d in enumerate(down, 1):
        if d:
            conn["DN%d_P" % i], conn["DN%d_N" % i] = d + "_DP", d + "_DM"
            c.pair(d, d + "_DP", d + "_DM")
        else:                                                   # an unused port: both lines strapped high switch it off
            conn["DN%d_P" % i], conn["DN%d_N" % i] = "%s_OFF%dP" % (h, i), "%s_OFF%dN" % (h, i)
            k.R("10k", "3V3", "%s_OFF%dP" % (h, i)); k.R("10k", "3V3", "%s_OFF%dN" % (h, i))
    k.add(lib.USB2514B, UP_P=up + "_DP", UP_N=up + "_DM", VDDA33="3V3", VDD33="3V3", VSS=G, TEST=G, CRFILT=h + "_CR", PLLFILT=h + "_PLL",
          RBIAS=h + "_RB", NON_REM1=h + "_NR1", NON_REM0=h + "_NR0", CFG_SEL0=h + "_CS0", CFG_SEL1=h + "_CS1", RESET_N=reset, VBUS_DET=vbus_det,
          XTALIN=h + "_XI", XTALOUT=h + "_XO", **conn)
    k.two(R("12k"), h + "_RB", G)
    for n in ("_NR0", "_NR1", "_CS0", "_CS1"):
        k.R("47k", h + n, G)
    k.C("100n", h + "_CR", G); k.C("100n", h + "_PLL", G)
    for _ in range(6):
        k.C("100n", "3V3", G)
    k.C("10u", "3V3", G, "0603")
    k.add(lib.X24, X1=h + "_XI", X2=h + "_XO", GND=G)
    k.C("15p", h + "_XI", G); k.C("15p", h + "_XO", G)


# ---- the 12 V input and the two rails ---------------------------------------------------------------------------------
def power(c):
    k = Cell(c, 200, "power")
    k.add(lib.XT60, P="12V_XT", N=G)
    k.two(lib.FUSE, "12V_XT", "12V_IN")
    k.two(lib.TVS_IN, "12V_IN", G)
    # common drain: Q200 the ideal diode (source to the input), Q201 the cut-off (source to the load)
    k.add(lib.FET_IN, S="12V_IN", D="12V_MID", G="DGATE")
    k.add(lib.FET_IN, S="12V_SW", D="12V_MID", G="HGATE")
    c.filtered("12V_MID", "12V_IN", 0.05)
    k.add(lib.LM74800, A="12V_IN", C="12V_MID", VS="12V_MID", CAP="IN_CAP", DGATE="DGATE", HGATE="HGATE", OUT="12V_SW", VSNS="12V_IN",
          SW="IN_SW", OV="IN_OV", EN="IN_UV", GND=G)
    k.C("100n", "12V_MID", G); k.C("220n", "IN_CAP", "12V_MID"); k.C("100n", "12V_IN", G)
    k.two(RV("R_OVIN_TOP"), "IN_SW", "IN_OV"); k.R("10k", "IN_OV", G)
    k.two(RV("R_UVIN_TOP"), "12V_IN", "IN_UV"); k.R("10k", "IN_UV", G)
    k.R("100R", "HGATE", "HG_SLOW"); k.C("1u", "HG_SLOW", G, "0603")      # the inrush: gen/design.py, I_INRUSH
    k.two(lib.SH1M, "12V_SW", "12V")
    monitor(k, "IN", "12V_SW", "12V", "12V", "ALLOFF_N")         # over the input's limit: everything off, in hardware
    k.two(lib.TVS_BUS, "12V", G)
    for _ in range(4):
        k.two(lib.E220, "12V", G)
    for _ in range(4):
        k.two(lib.C22, "12V", G)
    # when 12 V goes away the gate's capacitor would hold the gate up while the source falls: past the LM74800's 15 V
    k.two(lib.ZENER12, "HGATE", "12V_SW")

    k = Cell(c, 210, "power")                                    # 5.1 V, 8 A
    k.add(lib.TPS56A37, VIN="12V", EN="EN_5V", FB="FB_5V", AGND=G, PGND=G, SS="SS_5V", SW="SW_5V", BOOT="BST_5V", MODE="MODE_5V")
    k = Cell(c, 230, "power")
    for _ in range(3):
        k.two(lib.C22, "12V", G)
    k.C("100n", "12V", G)
    k.R("100k", "12V", "EN_5V"); k.R("18k", "EN_5V", G)
    k.R("52k3", "MODE_5V", G); k.C("47n", "SS_5V", G); k.C("100n", "BST_5V", "SW_5V")
    k.two(lib.L_5V, "SW_5V", "5V_L")
    for _ in range(5):
        k.two(lib.C22, "5V_L", G)
    assert design.V["R_FB_5V"] == model.ohms(lib.R75K_01.value)
    k.two(lib.R75K_01, "5V_L", "FB_5V"); k.two(lib.R10K_01, "FB_5V", G); k.C("150p", "5V_L", "FB_5V")
    k.two(lib.SH5M, "5V_L", "5V")
    c.filtered("5V_L", "5V", 0.0)
    monitor(k, "5V", "5V_L", "5V", "5V", "ALLOFF_N")
    k.two(lib.E220, "5V", G); k.two(lib.E220, "5V", G)

    k = Cell(c, 220, "power")                                    # 3.3 V, 3 A
    k.add(lib.TPS62933P, VIN="12V", EN="EN_3V3", FB="FB_3V3", PG="PG_3V3", BST="BST_3V3", SW="SW_3V3", GND=G)
    k = Cell(c, 260, "power")
    k.two(lib.C22, "12V", G); k.C("100n", "12V", G)
    k.R("100k", "12V", "EN_3V3"); k.R("18k", "EN_3V3", G)
    k.C("100n", "BST_3V3", "SW_3V3")
    k.two(lib.L_3V3, "SW_3V3", "3V3")
    k.two(lib.C22, "3V3", G); k.two(lib.C22, "3V3", G); k.two(lib.C22, "3V3", G)
    k.two(RV("R_FB_3V3"), "3V3", "FB_3V3"); k.R("10k", "FB_3V3", G)
    k.R(design.fmt_r(design.V["R_PG"]), "3V3", "PG_3V3")


# ---- a USB port --------------------------------------------------------------------------------------------------------
def usb_port(c, n):
    k = Cell(c, 1000 + 100 * n, "usb%d" % n)
    is_c = n in pins.USBC
    t = "U%d" % n
    vbus, sw = "VBUS%d" % n, "VBSW%d" % n
    k.two(RV("R_OV_TOP"), "5V", "OV_" + t); k.R("10k", "OV_" + t, G)     # cut off if the 5 V rail itself fails high
    en = fuse(k, t, "5V", sw, "EN_USB%d" % n, "R_ILM_USBC" if is_c else "R_ILM_USBA", "OV_" + t)
    alert = en
    if is_c:                                                              # the second source: programmable supply n - 4
        s = "SUP%d" % (n - 4)
        tv = "V%d" % n
        k.two(RV("R_OV_TOP"), s, "OV_" + tv); k.R("10k", "OV_" + tv, G)
        env = fuse(k, tv, s, sw, "EN_PSV%d" % n, "R_ILM_SUP", "OV_" + tv)
        k.add(lib.NMOS, G="UNLOCK%d" % n, D="OV_" + tv, S=G)              # unlocked: the lock-out pin is held at ground
        k.R("100k", "UNLOCK%d" % n, G)
        c.rest_low.append(("UNLOCK%d" % n, "the over-voltage interlock is armed with no firmware"))
        alert = "TRIP%d" % n
        k.add(lib.BAT54C, A1=en, A2=env, K=alert)                         # one alarm turns both sources off
    k.two(lib.SH10M if is_c else lib.SH20M, sw, vbus)
    monitor(k, "USB%d" % n, sw, vbus, vbus, alert)
    output_guard(k, vbus, "4k7")
    # data: hub D+ on D1+ and D2-, hub D- on D1- and D2+; both selects together exchange the pair
    hp, hn, dp, dn = "HD%d_DP" % n, "HD%d_DM" % n, "J%d_DP" % n, "J%d_DM" % n
    # its open-drain fault pin is unused and grounded: the inner ball B3 then reaches ground through it, with no via in a pad
    k.add(lib.TS5USBC, VCC="3V3", GND=G, FLT=G, OE="DATA_OFF%d" % n, SEL1="SWAP%d" % n, SEL2="SWAP%d" % n, D_P=dp, D_N=dn, D1_P=hp, D2_N=hp, D1_N=hn, D2_P=hn)
    c.pair("J%d" % n, dp, dn)
    k.C("100n", "3V3", G)
    k.R("100k", "3V3", "DATA_OFF%d" % n)
    k.R("100k", "SWAP%d" % n, G)
    c.rest_low.append(("SWAP%d" % n, "not exchanged with no firmware"))
    for net, lvl in ((dp, "DP%d_LVL" % n), (dn, "DM%d_LVL" % n)):
        k.two(lib.ESD24, net, G)
        k.R("100k", net, lvl); k.C("1n", lvl, G)
    if is_c:
        k.add(lib.USBC_J, GND=G, VBUS=vbus, CC1="CC%dA" % n, CC2="CC%dB" % n, D_P=dp, D_N=dn, SHIELD=G)
        for w in "AB":
            cc, node = "CC%d%s" % (n, w), "CC%d%s_R" % (n, w)
            k.R("2k2", cc, node, "0805")
            for j in (1, 2, 3):
                k.two(RV("R_CC%d" % j), node, "%s_%d" % (cc, j))
            k.R("100k", cc, cc + "_LVL"); k.C("1n", cc + "_LVL", G)
    else:
        k.add(lib.USBA_J, GND=G, VBUS=vbus, D_P=dp, D_N=dn, SHIELD=G)
    led(k, "USB%d" % n)
    if is_c:
        k.two(lib.C22, s, G)                                              # at the second fuse: its feed is up to 165 mm long, and 1 uF does not hold the pin when a short is cut off at 20 V (sim/spice/short.py)
        for w in "AB":
            k.R("100k", "CC%d%s_R" % (n, w), G)                           # a CC wire with nothing on it lies at ground while the port offers nothing, and so do three pins of an expander


def cc_clamps(c):
    k = Cell(c, 530, "io")
    for a, b in ((5, 6), (7, 8)):
        k.add(lib.SRV05, IO1="CC%dA_R" % a, IO2="CC%dB_R" % a, IO3="CC%dA_R" % b, IO4="CC%dB_R" % b, VCC="3V3", GND=G)
        k.C("100n", "3V3", G)


# ---- a 12 V output -----------------------------------------------------------------------------------------------------
def output12(c, n):
    k = Cell(c, 2000 + 100 * n, "out%d" % n)
    t = "P%d" % n
    en = fuse(k, t, "12V", "P%d_SW" % n, "EN_12V%d" % n, "R_ILM_12V", G)
    out = "OUT%d" % n
    k.two(lib.SH20M, "P%d_SW" % n, out)
    monitor(k, "12V%d" % n, "P%d_SW" % n, out, out, en)
    output_guard(k, out, "4k7")
    k.add(lib.BARREL, TIP=out, SLEEVE=G)
    led(k, "12V%d" % n)


# ---- a programmable supply ---------------------------------------------------------------------------------------------
def supply(c, n):
    k = Cell(c, 3000 + 100 * n, "sup%d" % n)
    bus, addr = pins.SUPPLY[n]
    p, out, en = "S%d_" % n, "SUP%d" % n, "ENA_S%d" % n
    k.add(lib.TPS55288, VIN="12V", EN=en, DR1H=p + "HG", DR1L=p + "LG", BOOT1=p + "B1", SW1=p + "SW1", SW2=p + "SW2", BOOT2=p + "B2", VOUT=p + "VO",
          ISP=p + "VO", ISN=out, SCL=p + "SCL", SDA=p + "SDA", DITH=G, FSW=p + "FS", MODE=p + "MD", ILIM=p + "IL", COMP=p + "CP",
          VCC=p + "VCC", PGND=G, AGND=G)
    k.add(lib.FET_SUP, D="12V", G=p + "HR", S=p + "SW1")
    k.add(lib.FET_SUP, D=p + "SW1", G=p + "LG", S=G)
    k.two(lib.L_SUP, p + "SW1", p + "SW2")
    for _ in range(4):
        k.two(lib.C22, "12V", G)
    k.C("100n", "12V", G)
    k.two(lib.E220, "12V", G)
    k.C("100n", p + "B1", p + "SW1"); k.C("100n", p + "B2", p + "SW2")
    for _ in range(6):
        k.two(lib.C22, p + "VO", G)
    k.C("100n", p + "VO", G)
    k.C("10u", p + "VCC", G, "0603")                                      # "more than 4.7 uF" (pin table), and half of it is gone at 5 V
    k.R("49k9", p + "FS", G)
    k.R("6k19" if addr == 0x74 else "24k9", p + "MD", G)
    k.two(RV("R_ILIM_SUP"), p + "IL", G)
    k.two(RV("R_COMP"), p + "CP", p + "CZ"); k.C("47n", p + "CZ", G); k.C("100p", p + "CP", G)      # gen/design.py, sim/spice/loops.py
    k.R("10k", "EN_SUP%d" % n, en); k.R("100k", en, G)
    c.rest_low.append((en, "off with no firmware"))
    k.two(lib.SH10M, p + "VO", out)                                       # the converter's sense resistor and the monitor's
    k.two(lib.E100, out, G)
    monitor(k, "SUP%d" % n, p + "VO", out, out, en)
    output_guard(k, out, design.fmt_r(design.V["R_BLEED"]))
    k.add(lib.BARREL, TIP=out, SLEEVE=G)
    k.add(lib.TERM, P=out, N=G)
    # a converter that is off has no VCC, and its bus pins may stand only 0.3 V above VCC (SLVSF01B 6.1): these let go of the bus with it
    for w in ("SCL", "SDA"):
        k.add(lib.NMOS, G=p + "VCC", S=p + w, D="I2C%s_%s" % (bus, w))
    led(k, "SUP%d" % n)
    # places that TI's own board has too (SLVUBO4B), against the overshoot of the two switching nodes: gen/design.py, sim/spice/ring.py
    k.R("4R7", p + "HG", p + "HR")
    k.two(lib.R("2R2", "1206"), p + "SW2", p + "SN"); k.C("1n", p + "SN", G)


# ---- an RP2354A with what it needs (GPiBridge's block, fed from the 3.3 V rail) ------------------------------------------
def rp2354(k, tag, gpio, usb, run, boot, swd=True):
    conn = {"GPIO%d" % g: gpio.get(g) for g in range(30)}
    v11 = "1V1_" + tag
    ref = k.ref("U")
    unused = [g for g in range(30) if gpio.get(g) is None]
    k.c.add(ref, lib.RP2354A, IOVDD="3V3", DVDD=v11, ADC_AVDD="3V3", USB_OTP_VDD="3V3", QSPI_IOVDD="3V3", VREG_AVDD="AV_" + tag, VREG_PGND=G,
            VREG_LX="LX_" + tag, VREG_VIN="3V3", VREG_FB=v11, USB_DP=tag + "_UDP", USB_DM=tag + "_UDM", QSPI_SS="SS_" + tag, XIN="XI_" + tag, XOUT="XO_" + tag,
            SWCLK="SWCLK_" + tag if swd else None, SWDIO="SWDIO_" + tag if swd else None, RUN=run, GND=G, **conn)
    k.R("33R", "3V3", "AV_" + tag); k.C("4u7", "AV_" + tag, G)
    k.C("4u7", "3V3", G, "0402 wide"); k.two(lib.L_RP, v11, "LX_" + tag); k.C("4u7", v11, G, "0402 wide")      # the coil's dot at the 1.1 V end; LX passes between the capacitors' pads
    for v in ("100n", "4u7", "100n"):                                           # pins 6, 23 (the farthest from the regulator) and 39
        k.C(v, v11, G)
    for _ in range(9):
        k.C("100n", "3V3", G)
    k.R("27R", usb + "_DP", tag + "_UDP"); k.R("27R", usb + "_DM", tag + "_UDM")
    k.add(lib.X12, X1="XI_" + tag, X2="XT_" + tag, GND=G)
    k.R("1k", "XO_" + tag, "XT_" + tag); k.C("15p", "XI_" + tag, G); k.C("15p", "XT_" + tag, G)
    k.R("1k", "SS_" + tag, boot)
    return unused


def controller(c):
    k = Cell(c, 300, "controller")
    rp2354(k, "M", pins.GPIO, "MCU", "RUN_M", "BOOT_M")
    k.add(lib.BUTTON, A="BOOT_M", B=G)
    k.C("100n", "RUN_M", G)
    k.add(lib.BUTTON, A="RUN_M", B=G)
    k.R("100R", "SWCLK_M", "DBG_SWCLK"); k.R("100R", "SWDIO_M", "DBG_SWDIO")
    k.add(lib.SH3, P1="DBG_SWCLK", GND=G, P3="DBG_SWDIO", MP=G)
    k.R("4k7", "DBG_RX", "DBG_RXJ"); k.R("4k7", "DBG_TX", "DBG_TXJ")        # GPIO28 and 29 have a diode to IOVDD, unlike the others: 5 V there is 0.9 mA at most
    k.add(lib.SH3, P1="DBG_RXJ", GND=G, P3="DBG_TXJ", MP=G)
    for b in "AB":
        k.R(design.fmt_r(design.V["R_I2C"]), "3V3", "I2C%s_SDA" % b); k.R(design.fmt_r(design.V["R_I2C"]), "3V3", "I2C%s_SCL" % b)
    # all off: the button, or the firmware pulling the same line
    # 3.4 k: in reset, blank or in the boot ROM the controller's pad pulls down with 36 to 113 k (RP2350, pad table), and the expanders' RESET reads high from 0.7 of
    # the supply. 10 k left 0.78 at the worst; this leaves 0.91. The monitors' alerts and the pad sink 1 mA of the 3 and 4 they may (second review, 2026-12-24)
    k.R("3k4", "3V3", "ALLOFF_N"); k.C("100n", "ALLOFF_N", G)
    k.add(lib.BUTTON, A="ALLOFF_N", B=G)
    # the LED chain's first data line, at 5 V levels
    k.add(lib.AHCT, OE=G, A="LED_DATA", GND=G, Y="LED_5V", VCC="5V")
    k.C("100n", "5V", G); k.R("330R", "LED_5V", "LED_0")
    led(k, "STATUS")


def probe(c, n):
    k = Cell(c, 300 + 50 * n, "probe%d" % n)
    t = "P%d" % n
    gpio = {g: "PRB%d_%s" % (n, s) for g, s in pins.PROBE.items()}
    rp2354(k, t, gpio, "PRB%d" % n, "PRB%d_RUN" % n, "PRB%d_BOOT" % n, swd=False)    # programmed over USB: the controller holds BOOT and RUN
    # SWDIO: driven through 100 R, read back through a buffer that takes 1.8 V levels; the UART's input the same
    p = "PRB%d_" % n
    k.R("100R", p + "SWCLK", p + "J_SWCLK"); k.R("100R", p + "SWDIO", p + "J_SWDIO")
    k.add(lib.LEVEL, A=p + "J_SWDIO", GND=G, Y=p + "SWDI", VCC="3V3"); k.C("100n", "3V3", G)
    k.R("100R", p + "TX", p + "J_TX")
    k.add(lib.LEVEL, A=p + "J_RX", GND=G, Y=p + "RX", VCC="3V3"); k.C("100n", "3V3", G)
    k.R("100k", "3V3", p + "J_RX")
    # 10 k, not 100 k: the probe's own pad pulls SWDIO down with 36 to 113 k (RP2350, pad table) in reset, in the boot ROM, and under debugprobe until a
    # debugger first connects. Against 100 k that left the buffer's input at 0.9 to 1.75 V, where it is neither low nor high; against 10 k it is 2.5 V or more
    k.R("10k", "3V3", p + "J_SWDIO")
    # a host's socket mirrors a target's: pin 1 is SC or the host's TX, pin 3 is SD or the host's RX
    k.add(lib.SH3, P1=p + "J_SWCLK", GND=G, P3=p + "J_SWDIO", MP=G)
    k.add(lib.SH3, P1=p + "J_TX", GND=G, P3=p + "J_RX", MP=G)
    k.add(lib.SRV05, IO1=p + "J_SWCLK", IO2=p + "J_SWDIO", IO3=p + "J_TX", IO4=p + "J_RX", VCC=None, GND=G)     # VCC open: a live board on a dead unit must not feed 3V3
    # one line of the controller pulls both boot pins low; without the diode each probe would pull the other's whenever it reads its flash
    k.add(lib.BAT54C, A1=p + "BOOT", A2=p + "BOOT", K="PRB_BOOT_N")
    k.R("10k", "3V3", "PRB_BOOT_N"); k.R("10k", "3V3", p + "RUN")      # a blank controller's pull-downs would leave both at half level


# ---- expanders, multiplexers, inputs, contacts, Qwiic --------------------------------------------------------------------
def io(c):
    k = Cell(c, 500, "io")
    for name, (bus, addr, kind, lines) in pins.EXPANDER.items():
        conn = {"P%d%d" % (i // 8, i % 8): net for i, net in enumerate(lines)}
        conn.update(SCL="I2C%s_SCL" % bus, SDA="I2C%s_SDA" % bus, RESET="ALLOFF_N", GND=G)
        if kind == "TCA6416A":
            k.add(lib.TCA6416, VCCI="3V3", VCCP="3V3", EP=G, ADDR="3V3" if addr & 1 else G, **conn)
        else:
            k.add(lib.TCA9539, VCC="3V3", A0="3V3" if addr & 1 else G, A1="3V3" if addr & 2 else G, **conn)
        k.C("100n", "3V3", G)
    for z, chans in (("MUX1_OUT", pins.MUX1), ("MUX2_OUT", pins.MUX2)):
        conn = {"Y%d" % i: (net or G) for i, net in enumerate(chans)}
        k.add(lib.MUX, Z=z, S0="MUX_S0", S1="MUX_S1", S2="MUX_S2", S3="MUX_S3", E=G, GND=G, VCC="3V3", **conn)
        k.C("100n", "3V3", G); k.C("100p", z, G)
    for net in ("TEMP_5V", "TEMP_SUP", "TEMP_IN", "TEMP_AIR"):
        k.R("10k", "3V3", net); k.two(lib.NTC, net, G); k.C("100n", net, G)
    k.R("10k", "5V", "LVL_5V"); k.R("10k", "LVL_5V", G); k.C("100n", "LVL_5V", G)
    k.R("10k", "3V3", "LVL_3V3"); k.R("10k", "LVL_3V3", G); k.C("100n", "LVL_3V3", G)

    k = Cell(c, 600, "inputs")                                    # 16 voltage inputs
    k.two(lib.BEAD, "3V3", "3V3_ADC"); c.filtered("3V3_ADC", "3V3", 0.05)
    k.R("33R", "ADC_MCLK", "ADC_CK")
    for a in range(2):
        conn = {}
        for ch in range(8):
            conn["AIN%dP" % ch], conn["AIN%dN" % ch] = "AIN%d" % (8 * a + ch + 1), G
        k.add(lib.ADC, AGND=G, DGND=G, REFIN="REF%d" % (a + 1), AVDD="3V3_ADC", DVDD="3V3", CAP="ADCAP%d" % (a + 1), CLKIN="ADC_CK", CS="ADC_CS%d_N" % (a + 1),
              DRDY="ADC_DRDY_N" if a == 0 else "ADC_DRDY2_N", SCLK="ADC_SCK", DOUT="ADC_SDO%d" % (a + 1), DIN="ADC_MOSI", SYNC="ADC_SYNC_N", **conn)
        k.C("1u", "3V3_ADC", G); k.C("1u", "3V3", G); k.C("220n", "ADCAP%d" % (a + 1), G); k.C("100n", "REF%d" % (a + 1), G)
        k.R("100R", "ADC_SDO%d" % (a + 1), "ADC_MISO")
        k.add(lib.HDR16, **{"P%d" % (q + 1): ("VIN%d" % (8 * a + q // 2 + 1) if q % 2 == 0 else G) for q in range(16)})
    k.R("100k", "ADC_DRDY2_N", "3V3")
    k = Cell(c, 620, "inputs")
    for i in range(1, 17):
        k.R("1M", "VIN%d" % i, "AIN%d" % i, "0603"); k.two(RV("R_VIN_BOT"), "AIN%d" % i, G); k.C("1n", "AIN%d" % i, G)

    k = Cell(c, 700, "contacts")                                  # 8 contact closures
    for i in range(1, 9):
        k.R(design.fmt_r(design.V["R_RELAY"]), "CONT%d" % i, "CONT%d_A" % i)
        k.add(lib.OPTO, A="CONT%d_A" % i, K=G, O1="K%dA" % i, O2="K%dB" % i)
    k.add(lib.HDR16, **{"P%d" % (q + 1): "K%d%s" % (q // 2 + 1, "AB"[q % 2]) for q in range(16)})

    k = Cell(c, 720, "qwiic")
    for i in (1, 2):
        q = "QW%d_" % i
        k.add(lib.TPS2553, IN="3V3", GND=G, EN="EN_QW%d" % i, ILIM=q + "ILIM", OUT=q + "3V3")
        k.C("1u", "3V3", G); k.R("80k6", q + "ILIM", G); k.R("100k", "EN_QW%d" % i, G)
        c.rest_low.append(("EN_QW%d" % i, "Qwiic pin 2 is open with no firmware"))
        k.C("10u", q + "3V3", G, "0603")
        k.R("4k7", q + "3V3", q + "SDA"); k.R("4k7", q + "3V3", q + "SCL")   # pulled to whichever board powers pin 2
        k.R("100R", q + "SDA", q + "SDA_M"); k.R("100R", q + "SCL", q + "SCL_M")
        k.add(lib.SH4, GND=G, SDA=q + "SDA", SCL=q + "SCL", MP=G, **{"3V3": q + "3V3"})
    k.add(lib.SRV05, IO1="QW1_SDA", IO2="QW1_SCL", IO3="QW2_SDA", IO4="QW2_SCL", VCC=None, GND=G)


def build(c):
    rails(c)
    upstream(c)
    power(c)
    for n in range(1, 9):
        usb_port(c, n)
    cc_clamps(c)
    for n in range(1, 9):
        output12(c, n)
    for n in range(1, 5):
        supply(c, n)
    controller(c)
    probe(c, 1)
    probe(c, 2)
    io(c)
    return c
