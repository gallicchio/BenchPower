# USB data, from the PC's jack to every plug: helper `usb`

Second review of BenchPower rev A, 2026-12-24. Sources: KiCad's netlist (`~/pcbs/BenchPower/hardware/checks/netlist.net`), the routed board read with
`pcbnew`, and the makers' data sheets in `~/pcbs/BenchPower/datasheets/`, their pin pictures looked at as pictures. Scripts beside this file:
`np.py` (pins of a part), `tree.py` (walks the USB tree with pin maps typed from the data sheets' pictures), `dump_fp.py` and `fp.py` (pads as placed),
`board_vs_net.py` (board against netlist), `cc.py` (CC voltages, crystal estimates), `pairs.py` (routed lengths), `barrier.py` (copper across the barrier), `near.py` (what runs beside a wire).
The four that need `pcbnew` run as `~/.local/kicad10/AppDir/AppRun python3.11 -B script.py`; page pictures are in `work/big/usb/`.

**Result: no blocker and no major finding in the USB data path.** Every pin of the isolator, the hubs and the data switches is on the net its data sheet
asks for; every one of the 31 links of the tree joins D+ to D+ and D- to D-; the ball map of the DSBGA is the right way up; with no firmware the data
lines are cut, as the documents say. One minor finding (firmware only) and five notes follow; **none changes the order.**

## 1. Findings, worst first

### F1 (minor): the firmware can disable a port of hub A or C by resetting the hub while a plug holds D+ and D- both high

- Place: U160, U180 pins 1 to 4, 6 to 9 (USBDM_DNx/PRT_DIS_Mx, USBDP_DNx/PRT_DIS_Px); HUBA_RST_N, HUBC_RST_N (U500 pins 16, 17).
- Evidence: USB2514B table 3-2 (p. 12): with the straps enabled (CFG_SEL = 00, as here), a port whose D+ and D- are both high at the rising edge of RESET_N
  is disabled until the next reset. At power-up the data switches are open (OE high through 100 k), so nothing can strap a port then. But `:HUB:RESet A`
  (`~/pcbs/BenchPower/docs/COMMANDS.md` line 169) releases the reset with the switches as they are: a board that holds both lines above 2.0 V
  (a charger-style port with dividers on D+ and D-, a board with both pull-ups on) loses its port silently.
- Smallest fix: firmware only: open the hub's four data switches (DATA_OFFn high) before releasing HUBx_RST_N, close them again 1 ms after. No change to the board.
- Confidence: verified. The strap: the data sheet. The firmware: `hub_restart()` in `~/pcbs/BenchPower/firmware/src/board.c` lines 107 to 114 drives the line low for 1 ms and lets it go; it touches no DATA_OFF line.

### F2 (note): the isolator's crystal sees about 6 to 8 pF where it is cut for 10 pF: about +25 to +150 ppm fast (estimate)

- Place: Y100 (X322524MMB4SI, C70583), C103, C104 (8.2 pF), U100 pins 5 and 6.
- Evidence: LCSC's page for C70583 says 10 pF, +-10 ppm, +-20 ppm over temperature. The load the crystal sees is (8.2 pF + Cstray)/2: 5.6 to 8.1 pF for 3 to 8 pF of pin and pads
  (the ADuM3165's sheet gives no XI capacitance). Pulling is C1/2 x [1/(C0+CL) - 1/(C0+10 pF)]; with C1 = 2.5 to 5 fF and C0 = 1 pF (**my estimates: YXC's sheet gives neither**)
  `cc.py` gets +24 to +152 ppm. The hubs' crystals, with 15 pF, come out at -27 to +23 ppm by the same sum.
- Why it is a note: the ADuM3165's sheet (Rev. B p. 22 to 23, "Clock options") asks for "a typical crystal capacitance of 10 pF and capacitive loads < 10 pF" so that the oscillator starts within 0.3 ms,
  and for a crystal of <= 50 ppm tolerance and <= 100 ppm stability: the design follows that text to the letter, and the text itself implies a load under 10 pF. USB high speed allows +-500 ppm.
  PGOOD, and with it the whole tree, waits for this oscillator: so it is worth one measurement at bring-up.
- Fix: none for the order. If the first board's 24 MHz is more than 150 ppm high, C103 and C104 become 10 pF (same pads), or Y100 a 24 MHz crystal cut for 8 pF.
- Confidence: likely for the direction, an estimate for the size.

### F3 (note): with the isolator counted as two hubs the tree is four deep; one more hub fits, two do not

- Evidence: ADuM3165 Rev. B p. 22: "must be treated as if these devices contain two built-in hubs". Isolator (2) + hub 0 + hub A, C or S = 4 of the 5 that USB 2.0 allows
  (the limit is the host's turn-around time-out). A board under test with a hub of its own is the fifth. A PC port that is itself behind a hub (a dock, a monitor, many front panels) makes it six.
  `PLAN.md` line 55 already says so. The operating system will not refuse it (it counts real hubs only, and allows five); it would show as transfers that fail now and then.
- Fix: none; say in `README.md` that the unit goes into a port of the PC itself.

### F4 (note): solder mask between the balls of the eight TS5USBC402 is 0.09 mm

- Place: `~/pcbs/BenchPower/hardware/lib/BenchPower.pretty/Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm.kicad_mod`: pads 0.23 mm, mask margin 0.04 mm, pitch 0.4 mm: web 0.4 - 0.31 = 0.09 mm.
  The copper of the routed board joins A1 to B2 (SWAPn) and B3 to A4 (GND) by diagonal tracks between balls (picture of U1102, top copper, 2400 dpi: both are there).
- If the maker removes mask webs under its minimum (JLCPCB states 0.1 mm for some finishes: **not checked for this stack and colour**), the four pads and two tracks under each chip are bare copper in one opening.
  The two joined pairs are the same net, so a bridge there is harmless; a bridge A2 to A3 (D+ to D-) would not be.
- What would settle it: JLCPCB's answer for this order's mask colour, or their engineering query. TI's own land pattern (SCDS375A p. 23) has the same 0.23 mm pad and allows 0.05 mm margin: the footprint is as TI draws it.
- Confidence: suspected; a maker's capability, not a design error.

### F5 (note): 20 V on D+ or D- is the data switch's absolute maximum, and its ESD diode is a snap-back part

- TS5USBC402 section 6.1: D+, D- 20 V absolute, 18 V recommended (6.3); OVP opens at 4.5 to 5.2 V (4.8 typ), and up to 9.0 to 9.6 V appears on the hub's side for 0.6 to 3 us (VCLAMP_V), where the USB2514B stands 5.5 V (section 6.2, p. 39).
  `PLAN.md` lines 47, 80, 81 and `bringup/BRINGUP.md` line 63 say exactly this and keep 20 V off D+ and D-. Nothing to change.
- PESD24VF1BL: VRWM 24 V, VBR 24.5 to 31.5 V, VCL 17 V at 1 A: it clamps below its stand-off, so it snaps back. An ESD strike on a data line that is at the same moment shorted to a VBUS of 18 to 20 V could leave it conducting from that supply (IPPM is 1 A). Two faults at once: a note.
- With USB1's own 5.1 V on D+ (the bring-up's test), the switch may or may not open (threshold up to 5.2 V): the hub then sees 5.1 V on a pin good for 5.5 V. Either outcome passes.

### F6 (note): RESET_N of hubs A and C is low at power-up only through 47 k

- R198, R199 (47 k) from PG_3V3 to HUBA_RST_N, HUBC_RST_N; the expander's pins (U500.16, .17) are inputs then. USB2514B table 6-1: input leakage +-10 uA: 0.47 V across 47 k, plus 1 uA of the TCA6416A, plus PG's low level:
  under the 0.8 V of VILI by about 0.1 to 0.2 V at the worst of the sheet, by 0.7 V typically. Note 6-2 (a 3.3 V rise slower than 400 us needs RESET_N "actively driven low") is met for all four hubs: the TPS62933P's PG is low until 90 % and 70 us (its sheet, "Power good"), its soft start is 2 ms.
- With both resets pulled low by the firmware PG_3V3 falls to 2.4 to 2.6 V (6.8 k against 2 x 47 k): hubs 0 and S need 2.0 V. `gen/design.py` lines 127 to 134 check this. No capacitor on PG_3V3: fine at 6.8 k.
- Fix: none.

## 2. The tables

### 2.1 ADuM3165BRSZ (U100, C7457605 = ADUM3165BRSZ-RL by LCSC's page), all 20 pins

Pin names from figure 4 and table 12 of the Rev. B sheet (p. 12), read as a picture.

| Pin | Name | Net | Requirement (data sheet) | Verdict |
|---|---|---|---|---|
| 1 | VBUS1 | PC_5V (J100 VBUS through FB100 600R; C100 4.7 uF, C101 100 nF; D100 pin 5) | 4.5 to 5.5 V into the LDO, 0.1 uF to GND1 | ok: the 5 V way on side 1 |
| 2 | GND1 | PC_GND | side 1 ground (2 and 10 joined inside) | ok |
| 3 | VDD1 | PC_VDD1: C102 100 nF only | LDO output: **0.1 uF, not more** (p. 22: more disturbs start-up), nothing else on it | ok |
| 4 | GND1 | PC_GND | must be grounded | ok |
| 5 | XI1 | PC_XI: Y100 pad 1, C103 8.2 pF | crystal 24 MHz or clock, side 1 for the 3165 | ok (F2) |
| 6 | XO1 | PC_XO: Y100 pad 3, C104 8.2 pF | crystal driver | ok |
| 7 | GND1 | PC_GND | must be grounded | ok |
| 8 | UD+ | PC_DP: J100 A6 and B6, D100 pins 1 and 6 | upstream D+ | ok |
| 9 | UD- | PC_DM: J100 A7 and B7, D100 pins 3 and 4 | upstream D- | ok |
| 10 | GND1 | PC_GND | | ok |
| 11 | GND2 | GND | side 2 ground (11 and 19 joined inside) | ok |
| 12 | DD+ | H0_UP_DP: U120 pin 31 (USBDP_UP) | downstream D+ | ok |
| 13 | DD- | H0_UP_DM: U120 pin 30 (USBDM_UP) | downstream D- | ok |
| 14 | PGOOD | HOST_PRESENT: U120 pin 27 (VBUS_DET), U300 pin 32 | output, side 2: high when both sides are above UVLO and the clock runs; low with side 1 off; high-Z with side 2 off (table 18) | ok: no pull needed |
| 15, 16, 17 | GND2 | GND | must be grounded | ok |
| 18 | VDD2 | 3V3 (C105, C106 100 nF) | 3.3 V directly, tied to VBUS2: the LDO is bypassed; more than 0.1 uF allowed then | ok: the 3.3 V way on side 2 |
| 19 | GND2 | GND | | ok |
| 20 | VBUS2 | 3V3 | tied to VDD2 for the 3.3 V way | ok |

- **Which way round:** pins 1 to 10 (side 1, upstream) are at x = 17.9 mm, towards J100 (x = 3 to 7 mm); pins 11 to 20 at x = 24.9 mm, towards hub 0 (Y120 at x = 33.9 mm). Upstream is the PC. Only C100 to C104, D100, FB100, J100, R100, R101, U100 and Y100 are on PC_* nets (netlist).
- **Clock:** the 3165 takes it on side 1 (p. 23, "the ADuM3165 has the clock input on the upstream side"), where Y100 is, fed from the PC's 5 V. The sheet recommends the 3166 for a peripheral and the 3165 for "an isolated cable where there is no local controller", with the crystal on side 1 "where power is available from the host": this board is that second case.
- **No strap, enable or speed pin exists:** low, full and high speed are found by the chip (p. 1, and "Theory of operation"). It has its own pull-ups, mirrored from side 2 to side 1. L1 sleep is not supported (p. 22): the USB2514B has no LPM (USB 2.0 hub, no such capability in its sheet), so no host will ask hub 0 for it.
- **PC unplugged, unit on** (table 18, row 2): PGOOD low, DD+ and DD- low through 15 k; hub 0 sees VBUS_DET low and takes its pull-up off; side 2 draws 20 to 40 uA. **Unit off, PC plugged** (row 3): UD+ and UD- high-Z, the PC sees nothing; side 1 draws 1.7 to 2.5 mA (table 1).
- **Order of supplies:** either. With side 2 first and VBUS2 = VDD2, VDD2 must be under 3.5 V until 3 ms after side 1 is up (table 1, VSTART): 3V3 is 0.8 V x (1 + 31.6/10) = 3.33 V.
- VBUS1's UVLO rises at 4.35 V at most: a PC port at USB's lowest 4.4 V still starts it.

### 2.2 USB2514B-AEZC (U120 = hub 0, C16251 = USB2514B-AEZC-TR), all 36 pins and the pad

Pin names from figure 3-3 (DS00001692C p. 9), read as a picture; table 3-2 (p. 12 to 14).

| Pin | Name | Net at U120 | Requirement | Verdict |
|---|---|---|---|---|
| 1, 2 | USBDM_DN1, USBDP_DN1 / PRT_DIS | HS_UP_DM, HS_UP_DP: U140 pins 30, 31 | port 1; both high at reset would disable it | ok: used, not strapped |
| 3, 4 | USBDM_DN2, USBDP_DN2 | HA_UP_DM, HA_UP_DP: U160 pins 30, 31 | port 2 | ok |
| 5, 10, 29, 36 | VDDA33 | 3V3 | 3.0 to 3.6 V | ok |
| 6, 7 | USBDM_DN3, USBDP_DN3 | HC_UP_DM, HC_UP_DP: U180 pins 30, 31 | port 3 | ok |
| 8, 9 | USBDM_DN4, USBDP_DN4 | MCU_DM, MCU_DP: R302, R301 (27R) to U300 pins 51, 52 | port 4 | ok |
| 11 | TEST | GND | no connect or ground | ok |
| 12, 16, 18, 20 | PRTPWRn / BC_ENn | open | output; strap with pull-down inside (IPD): open = battery charging off | ok |
| 13, 17, 19, 21 | OCS_Nn | open | input with pull-up inside (IPU, 35 to 90 uA): open = no over-current | ok: no port is flagged |
| 14 | CRFILT | H0_CR: C120 100 nF | up to 0.1 uF or open | ok |
| 15, 23 | VDD33 | 3V3 | 3.0 to 3.6 V | ok |
| 22 | SDA / NON_REM1 | R122 47 k to GND | strap 0 (47 to 100 k, table 3-3) | ok |
| 24 | SCL / CFG_SEL0 | R123 47 k to GND | 0 | ok |
| 25 | HS_IND / CFG_SEL1 | R124 47 k to GND | 0; then an output (high at high speed) into 47 k | ok |
| 26 | RESET_N | PG_3V3: U220 pin 7 (open drain), R264 6.8 k to 3V3 | low until the supplies are in range, 1 us at least | ok (F6) |
| 27 | VBUS_DET | HOST_PRESENT (U100 PGOOD) | high when a host is there | ok |
| 28 | SUSP_IND / LOCAL_PWR / NON_REM0 | R121 47 k to GND | strap 0; LOCAL_PWR is not used (DYNAMIC = 0 in the default 07h = 20h) | ok |
| 30, 31 | USBDM_UP, USBDP_UP | H0_UP_DM, H0_UP_DP: U100 pins 13, 12 | upstream | ok |
| 32 | XTALOUT | H0_XO: Y120 pad 3, C130 15 pF | 24 MHz, +-350 ppm | ok |
| 33 | XTALIN | H0_XI: Y120 pad 1, C129 15 pF | | ok |
| 34 | PLLFILT | H0_PLL: C121 100 nF | up to 0.1 uF or open | ok |
| 35 | RBIAS | R120 12 k 1 % (C25752) to GND | 12.0 k 1 % | ok |
| 37 | VSS (pad) | GND, footprint with thermal vias, pad 3.7 x 3.7 mm (figure 9-2: D2/E2 3.70) | the only ground | ok |

- **Configuration:** CFG_SEL[1:0] = 00: default configuration, straps enabled, self-powered, individual port power and over-current (table 5-1). NON_REM[1:0] = 00: all ports removable.
  Default registers (p. 19 to 20): 06h = 9Bh (self-powered, high speed enabled), 0Ah = 00 (no port disabled by register), D0h = 00 (no battery charging), FAh = 00 (no port swap).
- **D+ and D- exchange:** only by register FAh, which needs an EEPROM or SMBus; **no strap does it and the design does not rely on it:** every link is straight in the netlist (2.3).
- **Supplies:** VDD33 and VDDA33 3.3 V; the 1.8 V core and PLL regulators are inside, with 100 nF on CRFILT and PLLFILT (the sheet's most). Six 100 nF and one 10 uF a hub.
- **Supply rise:** 400 us at most unless RESET_N is held low by another chip (note 6-2): it is, by PG_3V3 (F6).

The other three, differences only:

| | U120 hub 0 | U140 hub S | U160 hub A | U180 hub C |
|---|---|---|---|---|
| Upstream (30, 31) | U100 13, 12 | U120 1, 2 | U120 3, 4 | U120 6, 7 |
| Port 1 (1, 2) | hub S | probe 1: R352, R351 to U350 51, 52 | U1102 (USB1, A) | U1503 (USB5, C) |
| Port 2 (3, 4) | hub A | probe 2: R402, R401 to U400 51, 52 | U1202 (USB2) | U1603 (USB6) |
| Port 3 (6, 7) | hub C | **not used: R141, R140 10 k to 3V3 on both lines** | U1302 (USB3) | U1703 (USB7) |
| Port 4 (8, 9) | controller: R302, R301 to U300 51, 52 | **not used: R143, R142 10 k to 3V3** | U1402 (USB4) | U1803 (USB8) |
| RESET_N (26) | PG_3V3 | PG_3V3 | HUBA_RST_N: R198 47 k to PG_3V3, U500 pin 16 | HUBC_RST_N: R199 47 k to PG_3V3, U500 pin 17 |
| VBUS_DET (27) | HOST_PRESENT | 3V3 | 3V3 | 3V3 |
| Crystal, capacitors | Y120, C129, C130 | Y140, C149, C150 | Y160, C169, C170 | Y180, C189, C190 |

- **Unused ports** (hub S, 3 and 4): both lines to 3.3 V through 10 k each, as table 3-2 says ("To disable, use a 10 k pull-up resistor to 3.3 V"; "pull up both"). Hub S then reports two ports.
- **Used ports:** none has a pull-up on both lines at reset: hub to hub (the lower hub's pull-up comes after its own reset), 27R to an RP2354A (no pull-up in reset; the boot ROM raises D+ only), data switches open at power-up. See F1 for a later reset.
- VBUS_DET at 3.3 V for S, A, C is the sheet's way for a permanently attached host.

### 2.3 The tree, end to end (`tree.py`: 31 links, 0 wrong; `board_vs_net.py`: 976 pads of 183 USB parts in the routed board equal the netlist)

| From | D+ pin, net | D- pin, net | To | D+ pin | D- pin | |
|---|---|---|---|---|---|---|
| J100 (PC, USB-C) | A6 = B6, PC_DP | A7 = B7, PC_DM | D100 USBLC6-2SC6 | 1 and 6 (I/O1) | 3 and 4 (I/O2) | ok |
| J100 | PC_DP | PC_DM | U100 upstream | 8 UD+ | 9 UD- | ok |
| U100 downstream | 12 DD+, H0_UP_DP | 13 DD-, H0_UP_DM | U120 upstream | 31 | 30 | ok |
| U120 port 1 | 2, HS_UP_DP | 1, HS_UP_DM | U140 upstream | 31 | 30 | ok |
| U120 port 2 | 4, HA_UP_DP | 3, HA_UP_DM | U160 upstream | 31 | 30 | ok |
| U120 port 3 | 7, HC_UP_DP | 6, HC_UP_DM | U180 upstream | 31 | 30 | ok |
| U120 port 4 | 9, MCU_DP, R301 | 8, MCU_DM, R302 | U300 RP2354A | 52 USB_DP | 51 USB_DM | ok |
| U140 port 1 | 2, PRB1_DP, R351 | 1, PRB1_DM, R352 | U350 | 52 | 51 | ok |
| U140 port 2 | 4, PRB2_DP, R401 | 3, PRB2_DM, R402 | U400 | 52 | 51 | ok |
| U160 port n (n = 1..4) | 2, 4, 7, 9: HDn_DP | 1, 3, 6, 8: HDn_DM | U1n02, SEL low | C3 D1+ | C4 D1- | ok, straight |
| | | | U1n02, SEL high | C2 D2- | C1 D2+ | ok, exchanged as meant |
| U1n02 connector side | A2 D+, Jn_DP | A3 D-, Jn_DM | J1n00 USB-A | 3 | 2 | ok |
| U180 port n - 4 (n = 5..8) | HDn_DP | HDn_DM | U1n03, as above | C3 / C2 | C4 / C1 | ok |
| U1n03 connector side | A2, Jn_DP | A3, Jn_DM | J1n00 USB-C | A6 = B6 | A7 = B7 | ok |

RP2350 pins from its data sheet's table 1678 (USB_DP 52, USB_DM 51 in QFN-60; 27 ohm in series required). Each port has a PESD24VF1BL from Jn_DP and from Jn_DM to GND (bidirectional: either way round) and 100 k to the level multiplexer.
**Depth:** PC, isolator (two hub delays), hub 0, hub A or C or S, plug: two real hubs, four by delay (F3).

### 2.4 TS5USBC402YFPR (C2872261), 12 balls

Ball map: SCDS375A p. 3, "YFP package, 12-pin DSBGA, **top view**" (through the package, A1 top left, columns 1 to 4). The footprint has A1 at (-0.6, -0.4), columns along +x, rows along +y (y down): the same view, not mirrored.
As placed: all eight on the top side, turned 180 degrees (a turn, not a mirror): A1 at (+0.6, +0.4) from the centre.

| Ball | Name | Net (U1102; the others alike) | |
|---|---|---|---|
| A1 | SEL1 (moves D-) | SWAP1: U500 pin 6, R1108 100 k to GND, joined to B2 | low with no firmware |
| A2 | D+ (connector side, 20 V) | J1_DP: J1100 pin 3, D1102, R1109 100 k to the multiplexer | ok |
| A3 | D- (connector side) | J1_DM: J1100 pin 2, D1103, R1110 | ok |
| A4 | FLT (open drain, low at a fault) | GND | allowed: an open-drain output on ground; used to reach B3 |
| B1 | VCC | 3V3 (2.3 to 5.5 V) | ok |
| B2 | SEL2 (moves D+) | SWAP1 | ok |
| B3 | GND | GND | ok |
| B4 | OE (low = on) | DATA_OFF1: U500 pin 5, R1107 100 k to 3V3 | high with no firmware |
| C1 | D2+ | HD1_DM | exchanged position |
| C2 | D2- | HD1_DP | |
| C3 | D1+ | HD1_DP | straight position |
| C4 | D1- | HD1_DM | |

Truth table (table 1, p. 16) with the two expander lines:

| DATA_OFFn (OE) | SWAPn (SEL1 = SEL2) | Connector D+ to | Connector D- to | |
|---|---|---|---|---|
| high (**no firmware:** 100 k to 3V3 against 6 M inside; expander pins are inputs) | any | open | open | data cut |
| low | low (100 k to GND) | D1+ = hub D+ | D1- = hub D- | connected |
| low | high | D2+ = hub D- | D2- = hub D+ | exchanged |

**With no firmware the data lines are cut,** which is what `PLAN.md` item 2 ("everything is off without firmware") and `docs/COMMANDS.md` lines 30 to 37 say. Thresholds: VIH 1.4 V, VIL 0.5 V; the expanders drive 3.3 V.
The 20 V side (D+, D-: balls A2, A3) faces the socket; the 6 V side (D1, D2) faces the hub. OVP: opens above 4.5 to 5.2 V (4.8 typ) in 0.6 to 3 us and pulls FLT low; off without supply (8.3.1). See F5.
Each hub line carries the open half of the other switch (D1+ and D2- joined): a few pF more on a high-speed line; the plan's own eye simulations are the judge of that, not this review.

### 2.5 The sockets

- **USB-A, J1100 to J1400 (C19944603 = DS1095-WNR0):** 1 VBUSn, 2 Jn_DM, 3 Jn_DP, 4 GND, shell GND. The footprint is KiCad's own `Connector_USB:USB_A_Connfly_DS1095` (pads at 0, 2.5, 4.5, 7.0 mm; pegs 13.14 mm apart, 2.71 mm towards the mouth), the same as the drawing's layout (7.00, 2.00, 13.14, 2.71, holes 0.92 and 2.30) and the same pad numbers as KiCad's Molex 67643. **The DS1095 drawing numbers no pin:** the numbering is USB's by position, taken from KiCad's library, not from this project's scripts. Mouth towards the board's edge (body to y = 150.9, edge at 150). Rated 1.5 A (drawing, note 4).
- **USB-C, J1500 to J1800 and J100 (C165948 = TYPE-C-31-M-12, 16 pins):** the drawing's table: A5 CC1, A6 DP1, A7 DN1, A8 SBU1, B5 CC2, B6 DP2, B7 DN2, B8 SBU2, A4 = B9 and A9 = B4 VBUS, A1 = B12 and A12 = B1 GND. Netlist: A6 and B6 on Jn_DP, A7 and B7 on Jn_DM (both pairs joined, so either way up works); CC1 = A5, CC2 = B5; four VBUS, four GND; SBU open; shell to GND (J100: to PC_GND). Pad order in KiCad's footprint equals the drawing's "component side" order (A1/B12, A4/B9, B8, A5, B7, A6, A7, B6, A8, B5, B4/A9, B1/A12).
- **The PC's socket J100:** R100 5.1 k from CC1 to PC_GND and R101 5.1 k from CC2 to PC_GND, one each (not shared): a C to C cable gives 5 V. VBUS through FB100 to PC_5V: only the isolator (69 mA at most), 4.8 uF (USB allows 1 to 10 uF). Protection: D100 USBLC6-2SC6 on D+, D- and, by its pin 5, on PC_5V (VBR 6 V min; the isolator stands 6.5 V). No fuse: the PC's port is the limit for 69 mA.

### 2.6 CC on the four USB-C ports (source)

Per wire: socket, R 2.2 k (0805, C317266, a 250 mW part by JLCPCB's text), node CCnx_R with: SRV05-4 line (clamp to 3V3 + 0.8 V and to GND), 100 k to GND, and 34 k, 13.7 k, 3.4 k to three expander lines. Lines 1; 1 and 2; 1, 2 and 3 driven high (the others must be inputs, not low):

| Offer | Lines high | Rp behind 2.2 k | Rp total | Type-C wants | Open wire (source must see over) | With Rd 5.1 k, at the socket | Sink's window (vRd) | Current in Rd | Type-C current source |
|---|---|---|---|---|---|---|---|---|---|
| 0.5 A (default) | 1 | 34.0 k | 36.2 k | 36 k +-20 % | 2.46 V (1.6) | 0.38 V | 0.25 to 0.61 | 75 uA | 80 uA +-20 % |
| 1.5 A | 1, 2 | 9.77 k | 11.97 k | 12 k +-5 % | 3.01 V (1.6) | 0.95 V | 0.70 to 1.16 | 185 uA | 180 uA +-8 % |
| 3 A | 1, 2, 3 | 2.52 k | 4.72 k | 4.7 k +-5 % | 3.22 V (2.6) | 1.68 V | 1.31 to 2.04 | 330 uA | 330 uA +-8 % |

Nominal values, 3.30 V; the 100 k to ground is in the numbers (it lowers the open voltage, most at 0.5 A). At the corners (3.3 V +-3 %, resistors +-1 %, Rd +-10 %; `cc.py`): 0.34 to 0.43 V, 0.85 to 1.05 V, 1.54 to 1.82 V with Rd, and 2.38, 2.91, 3.12 V open at the least: all inside. `gen/design.py` lines 201 to 226 do the same sum; the two agree.
The firmware lets the lines that are not high float (`cc_drive()` in `firmware/src/outlet.c` lines 140 to 151: `line_float`), as the sum needs.

**20 V on a CC wire:** (20 - 4.1 V)/2.2 k = 7.2 mA through the SRV05-4's upper diode into 3V3 (a rail with far more load than that; eight wires at once: 58 mA); 115 mW in the 2.2 k. Unit off: 19.2 V, 8.7 mA, 168 mW, into a dead rail through the diode: still under 250 mW.
The expander pins see the node's 4.1 V through 3.4 k or more: 0.24 mA into a pin driven high, nothing into an input (both expanders have 5 V tolerant ports: 6.5 V absolute for the TCA6416A, 6 V for the TCA9539). The multiplexer's tap (100 k from the socket side) takes 0.16 mA into its input diode: no damage, but the other channels of that 74HC4067 read wrong while it lasts.
SRV05-4 (C7420376, R+O): pins 1, 3, 4, 6 lines; 2 ground; 5 the common cathode on 3V3 (its sheet's diagram): as in the netlist; VRWM 5 V.

### 2.7 Crystals (X322524MMB4SI, C70583: 24 MHz, 10 pF, +-10 ppm, +-20 ppm over temperature by LCSC's page; series sheet YSX321SL: ESR 50 ohm max, drive 10 to 200 uW, C0 3 pF max)

| | Capacitors | Load seen (estimate, Cstray 4 to 8 pF) | Needs | Tolerance needed | Has | Drive (estimate at ESR 50 ohm) |
|---|---|---|---|---|---|---|
| Hubs (Y120 to Y180) | 15 pF + 15 pF | 9.5 to 11.5 pF | 10 pF: C1 = 2 CL - CS (figure 7-2): 20 - 5 = 15 | +-350 ppm (7.1) | +-30 ppm and about +-25 ppm of load | 1.2 V p-p (table 3-2): 20 to 32 uW |
| Isolator (Y100) | 8.2 pF + 8.2 pF | 5.6 to 8.1 pF (stray 3 to 8 pF) | "crystal 10 pF, loads < 10 pF" for a start in 0.3 ms (p. 23) | <= 50 ppm and <= 100 ppm stability | +-30 ppm and +25 to +150 ppm of load (F2) | at most 3.3 V p-p: 70 to 130 uW |

Pads: the sheet's "top view crystal connection": crystal between #1 and #3, #2 and #4 ground. KiCad's `Crystal_SMD_3225-4Pin_3.2x2.5mm` as placed: pad 1 on XI, pad 3 on XO (diagonal), 2 and 4 on ground (PC_GND at Y100, GND at the hubs): ok.

### 2.8 Power pins by voltage

| Chip | Pin | Net, volts | Allowed | |
|---|---|---|---|---|
| U100 | VBUS1 | PC_5V: the PC's 4.4 to 5.25 V less the bead | 4.5 to 5.5 V (UVLO rises at 4.35 V max); 6.5 V abs | ok |
| U100 | VDD1 | its own LDO, 3.3 V, 100 nF | no load allowed | ok |
| U100 | VDD2 = VBUS2 | 3V3, 3.33 V | 3.0 to 3.6 V; under 3.5 V at start | ok |
| U120 to U180 | VDD33 x 2, VDDA33 x 4 | 3V3 | 3.0 to 3.6 V | ok |
| U1102 to U1803 | VCC | 3V3 | 2.3 to 5.5 V | ok |
| D100 | pin 5 | PC_5V | VRM 5.25 V | ok |
| D530, D531 | pin 5 | 3V3 | VRWM 5 V | ok |
| U300, U350, U400 | USB_OTP_VDD (53) | 3V3 | 3.3 V | ok |

## 3. Checked and found right (beyond the tables)

- Order codes against LCSC's pages (read today): C7457605 ADUM3165BRSZ-RL; C16251 USB2514B-AEZC-TR (the legacy QFN, pad 3.7 mm: the footprint's); C2872261 TS5USBC402YFPR (0 to 70 C); C2443373 PESD24VF1BLYL, bidirectional 24 V; C70583 X322524MMB4SI 10 pF; C19944603 DS1095-WNR0; C165948 TYPE-C-31-M-12; C7420376 SRV05-4.
- Expander pins against `gen/pins.py`: U500 P04 to P07, P11, P12, P14 to P17 (pins 5 to 8, 11, 12, 14 to 17 of the WQFN) and U501 P00 to P07, U504 P02, P04, P14, P15 (TSSOP pins 6, 8, 17, 18) carry the names the firmware's table gives them.
- The isolation barrier in the netlist: nothing but U100 has pins on both a PC_* net and another.
- The hub's 3.3 V rise rule (note 6-2) and its reset: 2.2 above, F6.
- **The barrier on the copper** (`barrier.py`, pads, tracks, vias and filled zones within x 0 to 45, y 30 to 70 mm): the nearest copper of a PC_* net to copper of any other net is 5.05 mm on the top layer (the PC's ground area to a pad of U100's side 2) and 5.10 to 5.73 mm on the other five layers. In the netlist only U100 has pins on both sides.
- **The routed data pairs** (`pairs.py`): isolator to hub 0 18.3 mm, both wires equal, top layer, no via. Hub 0 to hub S 20 and 22 mm (2.5 mm unequal), to hub A 52 mm (0.6), to hub C 130 mm (0.4). Hub to switch 30 to 58 mm; the D- wire is 1.9 mm longer on all eight because it joins C1 to C4 around the chip. Switch to USB-A 18.7 mm, equal; to USB-C 20.7 and 21.8 mm (the joined A and B pins). Controller and probes (12 Mbit/s): up to 4 mm unequal, of no account. Common layout rules for 480 Mbit/s allow about 3.8 mm (150 mil) within a pair: all high-speed pairs are inside.
- **Placement** (`fp.json`): crystals 2.6 to 5.4 mm from their pins; D100 2.3 mm from J100; each port's ESD diodes 5 to 5.6 mm from the socket and before the switch (12 mm further on); 27 ohm 3.8 mm from each RP2354A; RBIAS 1.9 to 3.1 mm.
- **What runs beside the reset wires** (`near.py`): HUBA_RST_N 22 mm, HUBC_RST_N 85 mm, PG_3V3 146 mm, HOST_PRESENT 48 mm; within 0.5 mm of them only 3.3 V logic and USB pairs for a few mm each (the longest: PG_3V3 beside HC_UP_DM for 19 mm): no converter's switch node.
- **Sockets against the edge:** the USB-C sockets' origin is 3.15 mm from the edge (`gen/place/tiles.py` line 10), where the HRO drawing's layout has the edge 2.66 mm from it (5.79 mm from the rear pegs): they sit 0.49 mm further in, and the mouth still stands 0.5 mm proud (KiCad's outline; `mfg/release/FABRICATION_NOTES.txt` line 45 says the same). USB-A: pin row 12.6 mm from the edge, mouth 12.99 mm from the pin row (drawing: 2.71 + 10.28): 0.4 mm proud. A plug's moulding does not meet the board.
- The USB-A socket is rated 1.5 A and the port's fuse limits at 2.33 A (2 A by command): `README.md` line 29 and `PLAN.md` line 143 say so: a decision, not a finding.
- TPS62933**P** has PG on pin 7 (its sheet's device table: "P: PFM, PG"); 90 % rising with 70 us, 85 % falling with 18 us: the hubs are also reset by a brown-out.

## 4. Not checked, and what would

- **Signal quality at 480 Mbit/s** (trace impedance, stubs of the joined D1/D2 balls and A/B pins, the 100 k taps): not in this task; the bring-up's flash-drive walk on every port decides.
- **The crystal's motional capacitance** (F2's number): YXC's sheet does not give it; a frequency counter on the first board does.
- **The ADuM3165's XI/XO pin capacitance and its evaluation board's capacitor values:** not in the data sheet; Analog Devices' user guide for EVAL-ADuM3165EBZ would say.
- **JLCPCB's mask web under the DSBGA** (F4) and whether their assembly takes a 0.4 mm pitch 12-ball part on this board class: their capability page or an engineering query.
- **PGOOD's drive:** the ADuM3165's sheet gives no output level or current for PGOOD. Table 18 lists it high, low and (side 2 off) high-Z, and figure 18 wires it to a controller with no resistor: read as a push-pull output. HOST_PRESENT has no pull-up; were PGOOD open-drain, hub 0 would never attach. A 10 k from U100 pin 14 to pin 18 would be the bodge.
- **The barrier beyond copper distance** (slots, the silk, the mounting hardware, what rating is claimed): another helper's. Copper: 5.05 mm at the least, against the package's 5.3 mm.
- **The ADuM3165's footprint against a dimensioned drawing:** the data sheet has none (p. 27 only names "RS-20, 20-lead SSOP" and links to the maker's package index). KiCad's `SSOP-20_5.3x7.2mm_P0.65mm` (pads 0.65 mm apart, rows 7.0 mm centre to centre) is the JEDEC MO-150 body that RS-20 is, **from memory, not read today**; Analog Devices' RS-20 drawing would settle it. The pin order (figure 4) was read.
