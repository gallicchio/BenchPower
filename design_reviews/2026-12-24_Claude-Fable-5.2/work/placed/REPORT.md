# `placed`: what is physically on the board, and what JLCPCB will be told to place

Second review of BenchPower rev A, 2026-12-24. Read from `~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb` with KiCad's
Python (`dump_board.py` writes every footprint and pad to `work/big/placed/board.json`; the other scripts read that), from the
makers' drawings looked at as pictures, and from `~/pcbs/BenchPower/mfg/release/`. Coordinates are board millimetres (x right,
y down, from the top left corner). "Looking into the mouth" always means from outside the board, with the board's top side up.

**No blocker and no major finding.** Every connector's polarity, every polarised part, the four footprints of the project's
own and the order's files agree with the makers' drawings and with each other. What is left are one minor finding and notes.

## 1. Findings, worst first

### F1 (minor): the eight TS5USBC402 are the only parts whose placement cannot be checked before the order

- **Place:** U1102 U1202 U1302 U1402 U1503 U1603 U1703 U1803, `Texas_YFP0012_DSBGA-12_1.2x1.6mm_P0.4mm`, order code C2872261.
- **Evidence:**
  - JLCPCB/EasyEDA has no land pattern for C2872261: `~/pcbs/BenchPower/mfg/release/FOOTPRINT_CHECK.txt` line 146 ("easyeda said no"),
    and it is the one code absent from `mfg/jlc_footprint_cache.json` (`rot_check.py`: "no drawing in the cache"). The rotation in the
    upload file is therefore KiCad's own (180 for all eight) with nothing to compare it to; `PLACEMENT_CHECKS.txt` says JLCPCB "makes one at review".
  - The footprint itself is right: `ts5usbc402.pdf` p. 23 (land pattern, top view) has columns 1 to 4 left to right, rows A to C
    top to bottom, 0.4 mm pitch, pads of 0.23 mm, mask 0.05 mm larger at most; the footprint has A1 at (-0.6, -0.4), A4 at (+0.6, -0.4),
    C1 at (-0.6, +0.4), pads 0.23, mask margin 0.04 (`fp0.py U1102`). The nets on the balls agree with p. 3 (A1 SEL1, A2 D+, A3 D-,
    A4 FLT, B1 VCC, B2 SEL2, B3 GND, B4 OE, C1 D2+, C2 D2-, C3 D1+, C4 D1-): see table 2.3.
  - Three things lean on the fab: (a) the mask web between two ball openings is 0.4 - 0.23 - 2 x 0.04 = 0.09 mm, under the 0.1 mm
    that JLCPCB usually keeps, so they may open the webs; (b) on U1202, U1302 and U1402 a via of the ball's own net (SWAPn,
    0.45/0.25 mm) stands 0.18 mm from ball A1's centre, so its hole reaches 0.06 mm into the ball's pad: sound only with
    "Epoxy Filled & Capped", which `FABRICATION_NOTES.txt` does ask for; (c) JLCPCB's stock was 117 on 2026-12-23 (`tools/jlc_cache.json`), 16 are needed.
- **Smallest fix:** none to the board. In the order: an assembly remark "U1102 ... U1803 (C2872261, 12-ball): ball A1 is at the
  silkscreen dot", and look at these eight first in "Confirm parts placement". Do not change "Via Covering".
- **Confidence:** the facts verified; that JLCPCB draws A1 where the dot is can only be seen in their preview.

### Notes (none changes the order)

- **N1. BSC014N04LS is a TDSON-8 FL** (one fused source lead; `bsc014n04ls.pdf` p. 1 and p. 11 fig. 2: one source pad 3.2 x 1.1 mm).
  Q200 and Q201 stand on KiCad's `TDSON-8-1` with three source pads of 0.85 x 0.5 mm. Pitch 1.27, the outer edge at 3.325 mm and the
  drain pad 4.41 x 4.55 mm are Infineon's own numbers, so it fits; the source's soldered area is 1.3 mm2 where Infineon draws 3.5 mm2,
  on the two parts that carry all 20 A. Rev B: one pad over pins 1 to 3. Verified.
- **N2. USB-C shell slots.** KiCad's `USB_C_Receptacle_HRO_TYPE-C-31-M-12` drills the front pair 0.6 x 1.2 mm; the maker's land
  drawing (`type-c-31-m-12.pdf`, "RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)") dimensions that pair 1.40 (and 1.70 for the land), for legs
  drawn "2-1.10" wide. 0.1 mm of play instead of 0.3. It is KiCad's stock pattern for this very part; I could not read the slot length out of JLCPCB's own
  pattern. Likely harmless.
- **N3. Plugs side by side.** Back edge: the jacks are 13.5 mm apart, so two 12 mm handles leave 1.5 mm; right edge: a 12 mm handle
  in J3100 (centre y 27.6) leaves 1.7 mm to the screw terminal above (to y 19.94) and 1.2 mm to the one below (from y 34.78); the terminal is 10.16 mm wide by Kefa's drawing ("P x 5.08"), the footprint's outline is Phoenix's, 12.16.
  Straight plugs up to 12 mm fit everywhere; a thicker or right-angle plug needs a free neighbour. USB-A 18.5 mm apart (16 mm plugs: 2.5 mm).
- **N4. The XT60 stands 7.9 mm over the back edge** (body y -7.9 to 10.4; stake slots 2.5 mm, pins 8.5 mm from the edge): intended
  (`gen/place/tiles.py` `XT_EDGE = 8.5`) and in the assembly remark. 10.4 mm of 18.3 mm of the body lies on the board.
- **N5. No centre-positive mark on the top silkscreen** at the twelve barrel jacks ("OUT n 12V 3A", "0.8-20V 5A 60W" only). The
  screw terminals and the XT60 have "+" and "-", and they are right (table 2.1).
- **N6. USB-A sockets are rated 1.5 A** (`ds1095.pdf`, note 4) and the silkscreen says "5V 2A"; `PLAN.md` line 143 knows.
- **N7. The BOM's footprint column** says `C_0402_1005Metric` for C301 C302 C351 C352 C401 C402, the board has `C_0402_RPi_wide`
  (same part C23733; the column is not used by JLCPCB). `bom_check.py`.
- **N8. AON7544's data sheet has no package drawing** (6 pages). The pin order (1-3 S, 4 G, 5-8 D, `aon7544.pdf` p. 1 top view) is
  right on the board; the land (TI's 3.3 x 3.3 NexFET) agrees with JLCPCB's own pattern for C315567 to 0.24 mm pad by pad.
- **N9. L300 L350 L400** (3.3 uH, two pads, no polarity): the file turns them 180 from what the pad numbers alone give. No effect.

## 2. Tables

### 2.1 Connectors, from the placed pads against the makers' drawings

| Connector | Drawing and its viewpoint | What the drawing says | What is on the board (`q.py`) | Verdict |
|---|---|---|---|---|
| **J200 XT60PW-M** | `xt60pw-m.pdf` p. 2: the right-hand view is into the mouth (cross-slotted pins seen end on), with the board at the left of the picture | square end up, chamfered end down in that picture; turned so the board is down: **square end (+) on the viewer's left**. Land: pins 7.20 apart, 2 x 2.90 (+0.1) holes, stakes 13.50 apart and 6.00 towards the mouth, slots 0.80 x 1.90 (+0.1), body 10.35 beyond the stakes | at (124.9, 8.5), rot 0, mouth towards the back edge (stakes at y 2.5, pins at y 8.5). Viewer's left is larger x: **pad 2 (132.1) = 12V_XT, pad 1 (124.9) = GND**. Holes 2.95, slots 0.85 x 1.95, rings 0.58 and 0.33 mm. Silkscreen "-" at pad 1, "+" at pad 2 | right. Agrees with KiCad's stock pattern ("-" pad 1, "+" pad 2) |
| **12 x DC-005-5A-2.0** | `dc-005-5a.pdf` "PCB LAYOUT TOP VIEW", mouth at the left; "SCHEMATIC" | 1 = centre pin (13.6 from the front), 2 = sleeve spring (7.7), 3 = switch (10.6 from the front and 4.7 to the side: below the axis in that top view, which is the viewer's right when looking into the mouth); slots 3 x 1.0 x 3.5 | J2100 (rot -90, mouth to the back edge): pad 1 (16.75, 13.0) **OUTn**, pad 2 (16.75, 7.1) **GND**, pad 3 (12.05, 10.0) unconnected; front face at y -0.6. J3100 (rot 180, mouth to the right edge): pad 1 (187.0, 27.6) **SUPn**, pad 2 (192.9) **GND**, pad 3 (190.0, 22.9). Slots 1.0 x 3.5, pads 1.9 x 4.4, slots of 1 and 2 across the axis, of 3 along it. Pad 3 is on the viewer's right looking into the mouth in both orientations (smaller x on the back edge, smaller y on the right edge), as drawn | right: centre positive on all twelve (J2100..J2800 OUT1..8, J3100..J3400 SUP1..4) |
| **4 x KF2EDGR-5.08-2P** | `kf2edgr.pdf`, third angle; "PCB LAYOUT" | holes 1.60 (+0.1), 5.08 apart, 1.30 from the back of a 12.2 deep body; no polarity of its own | J3101 at (190.5, 17.4) rot 90: **pad 1 (y 17.40) = SUP1, pad 2 (y 12.32) = GND**; holes 1.6, pads 2.6 x 3.6; body 189.25 to 201.35 (1.35 over the edge). Silkscreen "-" at y 12.3 and "+" at y 16.6, x 184.2, for all four | right; "+" is on the user's left when facing the right edge |
| **4 x USB-A DS1095** | `ds1095.pdf`: front view (tongue above the four springs: standard, contacts face the board); "RECOMMEND PCB LAYOUT" | 4 holes of 0.92 at 0 / 2.5 / 4.5 / 7.0, shell holes 2.30, 13.14 apart, 2.71 towards the mouth; the mouth 10.28 beyond the shell holes. USB: looking into a standard receptacle, pin 1 is at the left | J1100 at (19.75, 137.4) rot 0, mouth to the front edge: pad 1 (19.75) **VBUS1**, pad 2 (22.25) J1_DM, pad 3 (24.25) J1_DP, pad 4 (26.75) **GND**; shell (16.68 and 29.82, 140.11) GND, holes 0.92 and 2.30. Facing the front edge the viewer's left is smaller x: pad 1 | right. The mouth is 0.4 mm over the edge |
| **5 x USB-C TYPE-C-31-M-12** | `type-c-31-m-12.pdf` "RECOMMEND P.C.B LAYOUT (COMPONENT SIDE)", PCB edge at the bottom; signal table | left to right: A1/B12, A4/B9, B8, A5, B7, A6, A7, B6, A8, B5, B4/A9, B1/A12. A1/A12/B1/B12 GND, A4/A9/B4/B9 VBUS, A5 CC1, B5 CC2, A6/B6 D+, A7/B7 D-, A8/B8 SBU. Two 0.60 holes 5.79 from the edge | J1500 (rot 0, edge below): x - 97.25 = -3.25 A1/B12 GND, -2.45 A4/B9 VBUS5, -1.75 B8 nc, -1.25 A5 CC5A, -0.75 B7 J5_DM, -0.25 A6 J5_DP, +0.25 A7 J5_DM, +0.75 B6 J5_DP, +1.25 A8 nc, +1.75 B5 CC5B, +2.45 B4/A9 VBUS5, +3.25 B1/A12 GND. Holes 0.65 NPTH, 5.75 from the edge. Four shell slots on GND (PC_GND on J100) | right, the same order as the drawing. J100: A5 PC_CC1, B5 PC_CC2, D+ on A6 and B6, D- on A7 and B7. Slot length: N2 |
| **6 x SM03B-SRSS-TB, 2 x SM04B-SRSS-TB** | `debug-connector-specification.pdf` p. 3, "Side entry type": the view into the mouth (the tails are at the far side in the side view beside it), board down | Circuit No. 1 at the **left**. Debug: 1 SC/RX, 2 GND, 3 SD/TX. Qwiic: 1 GND, 2 3V3, 3 SDA, 4 SCL | all on the left edge, rot -90, mouth outwards (signal pads at x 5.1, mounting pads at x 1.225 on GND). Viewer's left is smaller y: pad 1. J300: SWCLK / GND / SWDIO. J301: DBG_RXJ / GND / DBG_TXJ. J350, J400: PRBn_J_SWCLK / GND / SWDIO. J351, J401: PRBn_J_TX / GND / PRBn_J_RX (a probe's TX on the target's RX pin). J720, J721: GND / QWn_3V3 / SDA / SCL. Silkscreen "CLK G IO", "RX G TX", "3V3 SDA SCL" in that order | right |
| **3 x 2x8 header** | KiCad's `PinHeader_2x08_P2.54mm_Vertical` | pin 1 square, odd pins one column | J600 (81.6, 41.4): odd pins VIN1..8 (left column), even GND; J601: VIN9..16; J700 (102.73, 66.4): row n = KnA, KnB. Silkscreen "VOLTS IN 1-8" with 1..8 beside the left column and G beside the right, "9-16" likewise, "CONTACTS" 1..8 on both sides, "35V MAX", "60V 0.8A" | right |

### 2.2 Polarised parts, from the placed pads (`polar.py`)

| Parts | Pads and nets found | Expectation | Verdict |
|---|---|---|---|
| C205 C206 C207 C208 C3105 C3205 C3305 C3405 (220 uF 25 V, 8 x 10) | 1 = 12V, 2 = GND | KiCad's CP_Elec: pad 1 is +; + on the higher voltage | right; "+" and the cut corners of the silkscreen at pad 1 (seen on C205, C244) |
| C243 C244 (220 uF 25 V) | 1 = 5V, 2 = GND | same | right |
| C3118 C3218 C3318 C3418 (100 uF 35 V) | 1 = SUPn, 2 = GND | same; 35 V on a 20 V output | right |
| D200 SMBJ24CA | 12V_IN / GND | bidirectional | no polarity |
| D201 SMBJ15A | 1 (K) = 12V, 2 (A) = GND | clamp: cathode on the rail | right |
| D202 BZT52C12 | 1 (K) = HGATE, 2 (A) = 12V_SW | gate clamp of Q201: cathode at the gate, anode at the source | right (Q201's source is 12V_SW) |
| 20 x SMF20A (D1100.. D1501.. D2100.. D3100..) | 1 (K) = VBUSn / OUTn / SUPn, 2 (A) = GND | cathode on the rail | all 20 right |
| 20 x SS34 (D1101.. D1502.. D2101.. D3101..) | 1 (K) = VBUSn / OUTn / SUPn, 2 (A) = GND | catch diode: cathode on the output | all 20 right |
| 16 x PESD24VF1BL | Jn_DP or Jn_DM / GND | bidirectional (`pesd24vf1bl.pdf` p. 1) | no polarity |
| 21 x WS2812B-2020 | 1 = the next LED's data, 2 = GND, 3 = data in, 4 = 5V; the chain runs D300 (LED_0 in) .. D1104 (output open) | `ws2812b-2020.pdf` p. 2: 1 DO, 2 GND, 3 DI, 4 VDD; the top view turned half round has 1 top left, 2 bottom left, 3 bottom right, 4 top right, as the footprint; pads 0.7 x 0.7 at (+-0.915, +-0.55) as recommended | all 21 right |
| U700..U707 GAQY212GS | 1 = CONTn_A, 2 = GND, 3 = KnA, 4 = KnB | 1 anode, 2 cathode, 3 and 4 the contact (`gaqy212gs.pdf` p. 1) | right |
| Q200 BSC014N04LS | 1-3 = 12V_IN, 4 = DGATE, 5 = 12V_MID | TDSON-8: 1-3 S, 4 G, 5-8 and tab D; ideal diode: source at the input, body diode conducts forwards | right |
| Q201 BSC014N04LS | 1-3 = 12V_SW, 4 = HGATE, 5 = 12V_MID | switch: source at the output, drains joined | right |
| Q3100 Q3200 Q3300 Q3400 AON7544 | 1-3 = Sn_SW1, 4 = Sn_HR, 5 = 12V | high side: drain on the input | right |
| Q3101 Q3201 Q3301 Q3401 AON7544 | 1-3 = GND, 4 = Sn_LG, 5 = Sn_SW1 | low side | right |
| Q1500 Q1600 Q1700 Q1800 2N7002 | 1 = UNLOCKn, 2 = GND, 3 = OV_Vn | 1 G, 2 S, 3 D | right |
| Q3102.. Q3403 2N7002 (8) | 1 = Sn_VCC, 2 = Sn_SCL or Sn_SDA, 3 = I2Cx_SCL or _SDA | gate on the chip's supply, source on the chip's side | right as a pattern |
| D351 D401 BAT54C | 1, 2 = PRBn_BOOT, 3 = PRB_BOOT_N | 1 and 2 anodes, 3 common cathode: the shared line pulls each BOOT low | right |
| D1500 D1600 D1700 D1800 BAT54C | 1 = ENA_Un, 2 = ENA_Vn, 3 = TRIPn | TRIP low pulls both enables low | right |
| D100 USBLC6-2SC6 | 1, 6 = PC_DP; 3, 4 = PC_DM; 2 = PC_GND; 5 = PC_5V | 1/6 I/O1, 3/4 I/O2, 2 GND, 5 VBUS | right |
| D350 D400 D720 D530 D531 SRV05-4 | 1, 3, 4, 6 = four lines; 2 = GND; 5 = open (D530, D531: 3V3) | 2 GND, 5 reference | right |
| U301 SN74AHCT1G125 (SOT-23-5) | 1 GND, 2 LED_DATA, 3 GND, 4 LED_5V, 5 5V | 1 OE, 2 A, 3 GND, 4 Y, 5 VCC | right |
| U351 U352 U401 U402 SN74LV1T34 (SC-70) | 1 nc, 2 in, 3 GND, 4 out, 5 3V3 | 1 NC, 2 A, 3 GND, 4 Y, 5 VCC | right |
| U720 U721 TPS2553 (SOT-23-6) | 1 3V3, 2 GND, 3 EN_QWn, 4 nc, 5 QWn_ILIM, 6 QWn_3V3 | 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT | right |
| U220 TPS62933P (SOT-583) | 1 nc, 2 EN_3V3, 3 12V, 4 GND, 5 SW_3V3, 6 BST_3V3, 7 PG_3V3, 8 FB_3V3 | 1 RT, 2 EN, 3 VIN, 4 GND, 5 SW, 6 BST, 7 PG (P variant), 8 FB | right |
| Y100 Y120 Y140 Y160 Y180 (24 MHz), Y300 Y350 Y400 (12 MHz) | 1 and 3 the crystal, 2 and 4 GND (PC_GND on Y100) | 3225, four pads | all 8 right |
| L230 L260 L3100.. L300.. , FB100 FB600, F200 | two pads | no polarity that matters | - |

Pictures looked at (`work/big/placed/`): `silk_back_L`, `silk_back_R`, `silk_front_L`, `silk_front_R`, `silk_right_T`, `silk_headers`
(silkscreen and mask), `cu_input`, `cu_sup1` (copper, silkscreen, fab). In them: the "+" and the cut corners of C205, C244 and C3118
are at pad 1; Q200's triangle is at its pad 1; the photo-relays' triangles are at pad 1 (top left for U700.., bottom right for the turned U701..);
"-" and "+" at the XT60 and at the screw terminals are at the ground pad and the positive pad.

### 2.3 Footprints against the makers' land patterns

| Part | Maker's drawing | Compared | Verdict |
|---|---|---|---|
| TPS55288, RPM0026A | `tps55288.pdf` p. 53 | 26 pads: left 2-6 at x -1.9 / -1.8375, y +-1.0, +-0.5, 0 (0.6 and 0.725 x 0.25); bottom 8-12 at x -1.125, -0.625, -0.125, +0.625, +1.125, y 1.6375 (0.25 x 0.625); top 20-23 at x +1.05, +0.25, -0.25, -1.05 (0.675 and 0.6 long); 24, 25, 26 at x -0.625, 0, +0.625 (0.375 x 1.425); corners 1, 7, 13, 19 at +-1.625 / +-1.675; pin 1 top left, counting anticlockwise in the top view | equal to the drawing, number for number (`fp0.py U3100`) |
| TPS259474L, RPW0010A | `tps25947.pdf` p. 73 | 2, 3, 8, 9 at (+-0.9, +-0.225) 0.6 x 0.25; 5 and 6 at x -+0.25, 0.3 x 2.4; corners 1, 4, 7, 10: a 0.6 x 0.3 foot at (+-0.9, +-0.7) and a 0.25 x 0.65 leg centred at x +-0.725 reaching y +-1.2 | equal (the polygons read from the `.kicad_mod`) |
| TPS56A37, RPA0010A | `tps56a37.pdf` p. 27 | 1-4 at x -1.4, y -0.75 .. +0.75; 5 (-0.93, 1.4); 6 (0.37, 0.85) 0.25 x 1.7; 7 (0.87, 1.4); 8 at x 0.95; 9 (-0.21, -0.65) 0.4 x 2.1; 10 (-0.93, -1.4) | equal; pad 8's comb not measured finger by finger |
| LM74800, DRR | `lm7480-q1.pdf` p. 44 not looked at as a picture; KiCad's WSON-12 3 x 3, EP 1.5 x 2.5 | pad 13 (exposed) is on its own net `unconnected-(U200-RTN-Pad13)`: it floats. Agrees with JLCPCB's own pattern for C3215600 to 0.03 mm over 13 pads | right as far as checked |
| TS5USBC402, YFP | `ts5usbc402.pdf` p. 23, p. 3 | see F1. Nets: A1 SWAPn, A2 Jn_DP, A3 Jn_DM, A4 GND (FLT, open drain, tied low: harmless), B1 3V3, B2 SWAPn, B3 GND, B4 DATA_OFFn, C1 HDn_DM, C2 HDn_DP, C3 HDn_DP, C4 HDn_DM (SEL low: straight; high: exchanged) | right |
| RP2354A QFN-60, USB2514B QFN-36, TCA6416A RTW, ADS131M08 TQFP-32, INA226 MSOP-10, ADuM3165 SSOP-20 | not against the makers' drawings | against JLCPCB's own land pattern of the very order code, pad by pad by number (`rot_check.py`): worst 0.13 mm of 61, 0.03 of 37, 0.09 of 25, 0.02 of 32, 0.25 of 10, 0.01 of 20 | count, pitch and pin 1 agree |
| BSC014N04LS | `bsc014n04ls.pdf` p. 11 | N1 | fits; source pad smaller than drawn |
| Cans, inductors | JLCPCB's patterns | 8 x 10: KiCad's pads 3.5 x 2.5 at +-3.25, JLCPCB's 4.6 x 1.6 at +-3.73; FXL1040 and MWSA1004S: 4.1 x 4.1 at +-4.75 against 3.0 x 3.5 at +-5.0 | the terminals land on both |

### 2.4 The order's files

- **BOM against the netlist** (`bom_check.py`): 109 lines, 1080 references, each exactly once; none missing, none extra, none marked "do not
  place" (the board's only footprints left out of BOM and placement are H1 to H5). Value, footprint and code agree with the netlist but for N7.
- **All 109 order codes looked up in `tools/jlc_cache.json`** (`bom_check.py -c`), not just 25. Every one is the part meant, in the
  package of the footprint, with the suffix meant: ADUM3165BRSZ-RL (SSOP-20), USB2514B-AEZC-TR (QFN-36), LM74800QDRRRQ1, INA226AIDGST,
  TPS56A37RPAR, TPS62933PDRLR (the P variant: pin 7 is power-good, and the net on it is PG_3V3), RP2354A, TCA6416ARTWR, TCA9539PWR,
  74HC4067PW, ADS131M08IPBSR, GAQY212GS, TPS2553DBVR (not the latching -1), TPS259474LRPWR, TS5USBC402YFPR, TPS55288RPMR, BSC014N04LS,
  AON7544, 2N7002, BAT54C,215, USBLC6-2SC6, SRV05-4, PESD24VF1BLYL, SMBJ24CA, SMBJ15A, SMF20A, SS34, BZT52C12, WS2812B-2020-V6,
  X322524MMB4SI (24 MHz, 10 pF), ABM8-272-T3 (12 MHz), DS1095-WNR0, TYPE-C-31-M-12, XT60PW-M, DC-005-5A-2.0, KF2EDGR-5.08-2P,
  SM03B/SM04B-SRSS-TB, FXL1040-4R7-M, FXL0630-4R7-M, MWSA1004S-3R3MT, AOTA-B201610S3R3-101-T, the shunts (1 m 3 W, 5 m 3 W, 10 m 1 W,
  20 m 1 W 1206), 75k and 10k 0.1 %, NCP15XH103F03RC. Capacitor ratings against the nets they are on: 25 V (22 uF 1206, 220 uF) on 12 V
  and up to 20 V; 35 V (100 uF) on SUPn; 50 V (1 uF 0603) on 12 V and SUPn; 10 V parts only on 3.3 V, 1.1 V and the converters' 5 V VCC.
- **Placement file:** 1080 rows, each reference once, all "Top". Positions are from the board's bottom left corner with y up, the
  same origin as the gerbers and the drill files (USB-C locating holes at Y 5.75 = 150 - 144.25). Small parts are at their footprint's
  origin; connectors are moved to JLCPCB's own zero (XT60 +3.6/+3.0, USB-A +3.5/-1.35, USB-C 1.57 towards its pads, jack 2.35, header 1.27/-8.89, terminal 2.54).
- **Rotations, derived again by me** (`rot_check.py`: JLCPCB's land pattern of each code turned until its pads lie on KiCad's footprint
  by pad number; CPL = KiCad's rotation + that angle; and `jlc_pins.py`: that their pad 1 is the same terminal as ours):
  49 kinds of part other than chip resistors, capacitors and beads: 47 agree with the file, L300.. differ by a half turn (N9, no polarity), C2872261 has no drawing (F1). Among them, with their pin names checked:
  cans +0 (their "+" and cut corners are at their pad 1, at the left, as KiCad's), SS34 / SMF20A / SMBJ15A / BZT52C12 +0 (their pad 1 is K),
  WS2812B +0 (1 DO, 2 GND, 3 DI, 4 VDD), 2N7002 and BAT54C +180, AON7544 +270, BSC014N04LS +270, GAQY212GS +90, INA226 +270,
  USB2514B +270, RP2354A +0, ADS131M08 +0, TCA6416A +0, TPS55288 +0, TPS259474L +0, TPS56A37 +270, LM74800 +0, crystals +0, USBLC6 and SRV05 +270, TPS2553 +180.
- **Gerbers** (`BenchPower_revA_gerbers.zip`, 16 files): F, In1 to In4, B copper; F and B mask, paste (B empty), silkscreen; Edge_Cuts
  (200 x 150, corners of 3 mm); PTH and NPTH drill files; the job file. Drills: 0.20 (325 vias with 0.35 pads, 36 under the hubs),
  0.25 (3428 vias with 0.45 or 0.6 pads, 27 under the RP2354A), 0.92, 1.0, 1.6, 2.3, 2.95; slots 0.6 (20, USB-C), 0.85 (2, XT60),
  1.0 (36, jacks); NPTH 0.65 (10) and 3.2 (5). Nothing under JLCPCB's 0.2 / 0.35 mm.

### 2.5 Mechanics (`mech.py`)

- Outline 200 x 150 mm, corners R 3. Holes of 3.2 mm at (4.5, 4.5), (195.5, 4.5), (4.5, 145.5), (195.5, 145.5) and (62, 80); the nearest
  part to any of them is J3101, its courtyard 3.7 mm from H2's centre.
- Overhang beyond the edge: XT60 7.9 mm (back); screw terminals 1.35 (right); jacks 0.65 (back and right); USB-C 0.55 (front, left);
  USB-A 0.44 (front). The JST-SH sockets end 0.47 mm inside the left edge. This is what the assembly remark says.
- No copper of any part other than a connector within 1.0 mm of the edge. No part under a connector's body: the only courtyards
  that overlap a connector's are R3107 R3207 R3307 R3407 with the supply jacks' (0.6 mm, beside pad 3, clear of the body from y 23.05).
- Plugs: N3.

### 2.6 Silkscreen as a user reads it

Back edge, left to right: "OUT 1" .. "OUT 8", each "12V 3A", under its own jack (J2100 = net OUT1 .. J2800 = OUT8), then "12V IN 20A"
with "-" and "+" at the XT60. Right edge, top to bottom: "SUP1" .. "SUP4", each with "-" above "+" beside its terminal and "0.8-20V 5A 60W" at
its jack. Front edge, left to right: "USB 1" .. "USB 4" ("5V 2A", USB-A, VBUS1..4), "USB 5" .. "USB 8" ("3A or SUP1" .. "SUP4", USB-C,
VBUS5..8). Left edge: Qwiic, SWD, UART with their pin names in pad order. The numbers run as the nets and `docs/COMMANDS.md` count.

## 3. Checked and found right (shortly)

Everything in tables 2.1 to 2.6. In one line each: XT60 "+" is pad 2 and has 12 V; all twelve jacks centre positive; terminals marked
as wired; USB-A pin 1 VBUS at the left looking in; USB-C pad order as the maker's; JST-SH circuit 1 at the left looking in; 14 cans,
43 diodes, 21 LEDs, 8 photo-relays, 22 MOSFETs, 8 crystals the right way round; three TI footprints of our own equal TI's drawings;
LM74800's exposed pad floats; BOM complete and the right parts; all placements on top with rotations I get independently; gerbers complete.

## 4. Not checked, and what would

- **TS5USBC402's orientation at JLCPCB** (F1): their placement preview.
- **Heights:** no part's height was compared with a neighbour's (a 10 mm can beside an 11 mm jack is of no consequence without a case).
- **USB-C and XT60 slot tolerances as JLCPCB mills them** (N2): JLCPCB's production file.
- **Footprints of RP2354A, USB2514B, TCA6416A, ADS131M08, LM74800 against the makers' own land drawings:** only against JLCPCB's
  patterns for the same codes; an hour with the five drawings.
- **TPS56A37's pad 8 comb and TPS55288's four corner pads, polygon by polygon:** positions agree; the polygons in the two `.kicad_mod` files against p. 27 and p. 53.
- **Pin functions of the ICs** beyond the small ones in table 2.2: other helpers' parts.
- **Paste apertures** (Infineon and TI give their own) and the `F.Paste` gerber: not looked at.
- **Three-dimensional fit of plugs** was computed from widths, not tried.

Scripts beside this report: `dump_board.py` (KiCad's Python), `q.py`, `fp0.py`, `polar.py`, `bom_check.py`, `rot_check.py`, `jlc_pins.py`, `mech.py`.
