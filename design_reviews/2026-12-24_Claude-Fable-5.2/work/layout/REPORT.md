# Layout: the copper of BenchPower rev A as routed

Helper `layout`, 2026-12-24. Board read: `~/pcbs/BenchPower/hardware/BenchPower.kicad_pcb` with KiCad's Python (`extract.py` writes
all pads, tracks, vias and filled zones to `work/big/layout/board.pkl`; every other script here reads that). Pictures are in
`~/pcbs/BenchPower/design_reviews/2026-12-24_Claude-Fable-5.2/work/big/layout/` (named below), drawn by `view.py`, one colour per net.
Coordinates: mm from the board's top left corner.

**No blocker and no major finding in the copper.** Nothing found that would leave the board dead or damage something, and nothing that
needs a change before the order. One minor point (a worst case the project's own table leaves out) and notes follow. What I did not look at is in section 4.

## 1. Findings, worst first

### L1 (minor): all 12 V for OUT 1 to 8 passes one 9.5 mm corridor of the thin 12 V plane; the project's table does not run that load

- **Place:** In3.Cu (12 V plane, 15.2 um), between the corner of the 3.3 V region at (119.2, 37.2) and the edge of the hole the input's
  via field makes in the plane at x = 128.8 (y 38 to 42). No other layer carries 12 V sideways here (F.Cu, In2, B.Cu have 12 V copper
  only at the shunt R205 and at each consumer).
- **Evidence:** `p12_dc.py` (a sheet model of the 12 V copper, 0.25 mm cells, 20 C copper; two bounds for cells cut by via holes):
  OUT 1 to 8 at 2.5 A each (20 A, allowed: each cell limits at 3 A, the input at 20 A):
  the plane carries 2.1 A/mm on average across the corridor and 3.2 to 4.2 A/mm at the corner (119.2, 37.2), 2.7 to 3.2 A/mm at (128.8, 41.0)
  (that is 140 to 270 A/mm2 in 15.2 um copper). Drop from R205 to OUT1's fuse 73 to 81 mV. Power in the 12 V copper 1.2 to 1.3 W in all,
  of which 0.15 W in the corridor (118..130, 38..48), 0.5 W in (100..130, 0..40), 0.4 W left of x = 100. Picture `p12_density_out1to8.png`
  (red is 3 A/mm and more), numbers in `p12_opt.txt`, `p12_pes.txt`.
  `docs/COPPER.md` has only "OUT 1 to 3 at 3, 3 and 2 A" on this side (8 A) and reports its worst place on F.Cu at 0.89 A/mm.
- **What it means:** the board works; 80 mV of 12 V is nothing, and 0.15 W in 1.2 cm2 between two ground planes is a few degrees. But
  by the yardstick COPPER.md uses for the 5 V plane (0.32 A/mm gives "10 C") this place would not pass, so the claim "20 A, ok" is
  made without its worst case.
- **Smallest fix (optional, no part changes):** in `gen/copper.py` cut the 3.3 V region's corner back (its edge now runs x = 119.2 for y > 37.2) or lay a 12 V pour on B.Cu or In2 over (112..128, 30..46) with a row of vias at each end;
  and add "OUT 1 to 7 at 3 A" to `sim/pi/dc.py`. If left as is: expect the area left of Q201 to be the warm place of the 12 V plane at full load.
- **Confidence:** geometry verified in the picture; currents computed (sheet model, vias taken as ideal ties), not measured.

### L2 (note, an error under 2 % in one limit): the TPS55288's ISN is taken from a via that also carries load current

- **Place:** R3106 pad 2 (SUP1), via at (172.4, 20.65), one of four vias standing in that pad; the ISN track leaves it on In2.Cu to U3100 pin 13.
  The same in supplies 2 to 4 (R3206, R3306, R3406). Picture `shunts4_F.png` (lower right), `s1_all_In2.png`.
- **Evidence:** `shunt` listing in my notes: "R3106 2 SUP1 ... vias in pad: (172.4, 21.55), (173.25, 20.65), (173.25, 21.55), (172.4, 20.65)";
  In2 track from (172.35, 20.65). These four vias and five more in the SUP1 pour (nine at the supply's end) feed the B.Cu lane to the USB-C port. Barrel from F.Cu to In2
  (0.63 mm of 0.25 mm hole, 20 um plating assumed): 0.67 mohm; at 0.37 A in that via (3.3 A shared equally by nine) 0.25 mV, against 33 mV across 10 mohm at 3.3 A:
  the converter's own current limit acts 0.7 % early when the USB-C port draws through the lane; under 2 % however the nine share. The INA226 (U3101) taps the pads on F.Cu
  from the inside and is not affected. ISP (via at (170.25, 20.6) in pad 1) carries no load current.
- **Fix:** none needed for the order. A later revision: take ISN from the pad's inner edge on F.Cu to its own via.
- **Confidence:** verified geometry, estimated size.

### Notes (would not change the order)

- **N1. Boost leg's output capacitor returns through the plane, not on top.** C3114 (100 nF, S1_VO at (165.65, 17.97), GND at (165.65, 18.93))
  stands 1.4 mm from U3100's VOUT pins 11, 12 and PGND pin 9, but the S1_VO pour runs between its ground pad and pins 9/10; the return is
  the via in C3114's ground pad, In1 0.21 mm below, and the three 0.2 mm vias in pad 24 (PGND) plus one each in pads 9 and 10. Loop about
  3 mm long and 0.21 mm high: under 1 nH by my estimate. TI's example (data sheet page 45, figure 10-1) returns on the top layer. Look at SW2's ringing at bring-up.
  Picture `s1_ic_F.png`.
- **N2. The 22 uF input capacitors of the 3.3 V converter and two of the 5 V converter's reach the IC only through the planes.**
  U220: only C261 (100 nF) shares top copper with VIN pin 3; C260 (22 uF) has its own 12 V pad with two vias (`u220_F.png`). U210: C233 (100 nF) and C230,
  C231 are in the 12 V pour at pin 8; C232's 12 V pad is an island inside the SW pour with two vias (`u210_F.png`). Usual and fine at 500 kHz to 1.2 MHz.
- **N3. Ground plane under the input column is perforated,** and F.Cu, In2 and B.Cu have no ground there: 263 vias of 12V_XT, 12V_IN, 12V_MID,
  12V_SW on a 0.9 mm (12V_SW: 0.8 mm) grid over x 128..138, y 10..41; webs of 0.15 mm in In1 and In4, the antipads of 12V_SW merged into one
  hole of 8.7 x 3.1 mm at (129.1, 37.9)-(137.8, 41.0). The return of everything right of it goes round: see the table in 2.2. It costs 7 mV at 20 A.
- **N4. XT60's negative pin J200.1 is on thermal spokes** (ground zones: thermal for through pads, gap 0.3 mm, spoke 1.0 mm; five ground layers, four spokes each).
  20 A through 20 spokes of 0.3 mm length: 0.011 mohm, 4 mW. Harmless; a solid connection would be the textbook choice. The positive pin and all
  surface pads are solid (zone connection "full").
- **N5. One piece of USB pair is wider apart than the rest:** HS_UP_DP/DM on B.Cu runs 13 mm with 0.27 to 0.28 mm between the legs (about 105 ohm by the
  formula below, against 92 to 98 for 0.15 mm); HD3 and J5 to J8 run at 0.18 to 0.19 mm. Inside USB's 90 ohm +-15 %; too short to matter at 480 Mbit/s.
- **N6. Via holes of different nets 0.30 mm apart wall to wall** (0.2 mm holes on 0.5 mm centres in neighbouring pins, 226 pairs under 0.45 mm;
  e.g. 12 V and GND in U220 pins 3 and 4 at (129.76, 74.75) and (129.76, 75.25)). The same as a 0.5 mm BGA fan-out; inside the project's own 0.25 mm rule.
- **N7. Solder mask between the balls of the eight TS5USBC402** (0.23 mm lands, margin 0.04, pitch 0.4): a web of 0.09 mm in the data; JLCPCB will
  likely open it into one window. The QFN-60's webs are 0.17 mm (lands 0.23 mm, margin 0). Not a copper matter; expect it in the production file review.
- **N8. Electrolytic C205 (8 x 10 mm can at (124.9, 35.7)) stands 0.8 mm from Q201's body** (7.4 mm centre to centre), beside the 20 A fuse and both input
  MOSFETs (about 3 W together at 20 A). It will run at the board's temperature there; a 105 C part is fine, an 85 C part less so. See 2.8.

## 2. The tables

### 2.1 Hot loops

| Converter | Loop (top copper) | Size | Ground under it (In1) | Boot capacitor | Feedback, sense | Vias in the heat pads | Pictures |
|---|---|---|---|---|---|---|---|
| U3100 buck leg (Q3100 high, Q3101 low; supplies 2 to 4 are the same tile: same via counts, checked) | C3104 100 nF 12 V pad (163.5, 26.13) -> Q3100 drain pad (1.2 mm) -> its sources (159.51, 26.7..28.0) -> SW1 pour -> Q3101 drain (160.57, 23.75) -> its sources (162.39, 23.4..24.7) -> ground pour -> C3104 ground pad (163.5, 25.17), 1.2 mm. C3100, C3101 22 uF in the same 12 V pour | about 4 x 3.5 mm, all on F.Cu, plane 0.21 mm below | solid: only antipads of single vias (largest: the four 12 V vias in Q3100's drain, 1.5 mm) | C3106 between pins 22 and 23, pads 0.8 mm from the pins | internal feedback (pin 14 open); ISP and ISN run side by side on In2 from vias in R3106's pads, 0.2 to 0.4 mm apart, 1.6 and 2.0 mm in plan from SW1/SW2 copper at the nearest, with In1 between | Q3100 drain: 4 (0.25 mm) to the 12 V plane; Q3101 drain (SW1): 0, right for a switching node; its three source pads one via each | `s1_F.png`, `s1_buck_F.png`, `s1_all_In1.png`, `s1_all_In2.png` |
| U3100 boost leg (inside the IC) | C3114 -> VOUT pins 11, 12, 26 -> SW2 pad 25 -> PGND pad 24, pins 9, 10 -> vias -> In1 -> via in C3114's ground pad (note N1) | 3 mm x 0.21 mm (through the plane) | solid | C3107 between pins 20 and 21, 0.8 mm | as above | pad 24 PGND: 3 (0.2 mm); pads 9, 10: 1 each; pad 26 VOUT: none, it joins the S1_VO pour on top (57 mm2). TI asks for vias under PGND and VOUT (page 44); VOUT has copper instead | `s1_ic_F.png` |
| U210 TPS56A37, 5.1 V 8 A | C233 100 nF (12 V at (184.7, 124.0)) -> VIN pad 8 -> SW -> PGND strip pad 9 (186.21, 121.1..123.2) -> top ground pour -> C233 ground pad, 0.5 mm | about 1.5 x 2 mm on F.Cu | solid apart from single antipads | C235 at pin 7, 1 mm | divider R233/R234/C241 at (188..190, 120..122); the FB node is 3.0 mm of track, 1.2 mm from SW copper at the nearest with the ground strip between; the 5V_L sense line comes from the output side of L230 round the 12 V pour and stays 1.9 mm and more from SW copper | pad 9 PGND: 4 (0.2 mm) plus 2 beside it and 1 in pin 3; pad 8 VIN: 20 vias in its 12 V pour, 2 of them in the pad | `u210_F.png`, `u210_ic_F.png`, `u210_zoom_F.png` |
| U220 TPS62933P, 3.3 V | C261 100 nF (128.6, 74.42) -> VIN pin 3 (1.1 mm) -> SW pin 5 -> GND pin 4 -> via and pour -> C261 ground pad (128.6, 75.38), 1.2 mm | about 1.2 x 1 mm | solid | C262 at pin 6, 1 mm | R262/R263 at (131..133, 72..74), FB node 2 mm long, 1.5 mm above the SW pour; the 3V3 sense is taken at the output capacitor C264 and led round the left | pin 3 and pin 4: one 0.2 mm via each in the pad (SOT-583 has no heat pad) | `u220_F.png` |
| U300, U350, U400 core regulators (L300, C301 in, C302 out, C300/R300 filter) | follows figure 4 of `hardware-design-with-rp2350.pdf` page 6 turned by 90 degrees: LX from pin 48 under C301/C302 to L300 pad 2; VIN pin 49 to C301; both capacitors' ground pads on an island of their own tied to pin 47 | 2.5 x 1.5 mm | **cut away under LX on In1** (rule area "no ground under LX_M", (57.6, 48.4)-(61.7, 49.7)), as `rp2350-datasheet.pdf` section 6.3.8.1 asks for boards of four layers and more | none (no boot pin) | FB pin 50 from the 1V1 island at C302, not under LX; C300's ground pad has its own via, apart from the island | island: 4 vias inside 1.2 mm (two beside the capacitors, one in each capacitor's ground pad; the data sheet says two adjacent vias at one point). Centre pad: the footprint's own 9 holes of 0.25 mm | `u300_reg_F.png`, `rp2350_p7-07.png` |

### 2.2 Paths that carry amperes

Assumed limits: 1 A in a 0.25 mm via through the board, 0.8 A in a 0.2 mm one (plating 18 to 20 um); copper 35 um outside, 15.2 um inside.

| Path | Narrowest copper | Vias at the layer changes | Plane necks | Judged |
|---|---|---|---|---|
| J200.2 -> F200 -> Q200 -> Q201 -> R205 (20 A) | three layers in parallel (F.Cu, In2, B.Cu), each about 9 mm wide; narrowest 12V_SW on F.Cu, about 4.3 mm, between Q201's sources (y 37.5) and R205 pad 1 (y 39.8), 2 mm long | 12V_XT 50, 12V_IN 77, 12V_MID 105 (25 in each drain pad), 12V_SW 31 (4 in R205 pad 1); F200's pads 9 each | none | agrees with `docs/COPPER.md` (4.23 A/mm at (133, 38), at most 0.99 A in a via); I did not recompute these four nets |
| R205 pad 2 -> 12 V plane | 12 V pour on F.Cu and In2 field (126.8..138.4, 45.3..57), 108 vias into In3 | 108 (3 in the pad): 0.19 A on average | **the corridor of finding L1** towards OUT 1 to 8; towards the supplies 1.3 A/mm at (137.5, 41.0), 0.4 W in all at 19.9 A | ok; L1 |
| 12 V plane -> each OUT cell | "12V into U2x00" pour 2.6 x 3.9 mm with 9 vias, then a neck of 0.4 mm into the fuse's 0.3 mm pad, and 3 vias (0.2 mm) in that pad | 9 + 3 for 3 A | neck 0.3 mm long: 0.2 mohm with the vias in parallel | ok (`efuse_u2100_F.png`) |
| Ground back to J200.1 (20 A) | converges on the pin over five layers: 1.05 A/mm at 3 mm radius | the pin's own barrel, 20 spokes (N4) | above the XT60 (134.0, 4.0): 2.9 to 4.2 A/mm summed over five layers (25 to 36 A/mm2), 2 mm long; between the via fields at y = 15.2: 1.9 to 2.4 A/mm | `gnd_dc.py`: supplies 1 to 3 at 60 W and the 5 V converter full (19.9 A): 6.0 to 6.9 mV worst, 0.11 to 0.12 W in the ground copper; of the current from the right 4.4 to 5.0 A passes above the XT60, 5.9 to 4.7 A through the perforated column, 9.6 to 10.2 A below y = 42. OUT 1 to 8 at 2.5 A: 5.8 mV, 0.09 W. **Not cut into strips: ok** |
| 5 V: R235 -> plane -> USB 1 to 8 (8 A) | In3 5 V region 42 mm high; my estimate 8 A over 25 mm clear height = 0.32 A/mm, the same as COPPER.md | R235 pad 2: 7 vias in the pad (1.1 A each if they carried all; the In2 field and its vias share) | not solved by me | plausible; taken from COPPER.md |
| Supply -> jack (5 A) | SUPn pour on F.Cu 170 mm2, solid to the jack's pin | none (top layer throughout) | none | ok |
| Supply -> USB-C port (3.3 A) | B.Cu lane, about 2 mm at its narrowest by COPPER.md's 1.6 to 2.0 A/mm | 9 at the supply's end (4 in R3x06 pad 2): 0.37 A each | not solved by me; 643.9 mm2 of lane over about 176 mm for supply 1: 32 to 43 mohm, 0.1 to 0.14 V, 0.35 W spread along it | agrees with COPPER.md's 106 mV |

### 2.3 Sense lines (all Kelvin)

| Shunt | IN+ leaves | IN- leaves | Picture |
|---|---|---|---|
| R1105 (USB-A cell 1, 20 mohm) | pad 1 at (21.15, 120.45), inner edge, load enters from above | pad 2 at (21.45, 122.7), inner edge, runs up between the pads | `shunts4_F.png` upper left |
| R2103 (12 V cell 1, 20 mohm) | pad 1 at (15.2, 25.55), inner corner | pad 2 at (14.85, 23.3), inner edge | upper right |
| R1511 (USB-C cell 5, 10 mohm) | pad 1 at (95.55, 121.05), inner edge | pad 2 at (95.85, 123.3), inner edge | lower left |
| R3106 (supply 1, 10 mohm), INA226 U3101 | pad 1 inner edge (170.2, 21.1), through a dead-end tongue of the S1_VO pour between the pads | pad 2 at (172.5, 21.7), inner corner | lower right |
| R3106, TPS55288 ISP/ISN | via in pad 1 at (170.25, 20.6), 0.2 mm from the inner edge; pad 12 is kept out of the VOUT pour by the rule area "ISP of U3100" | via in pad 2 at (172.4, 20.65): finding L2 | `s1_all_In2.png` |
| R205 (input, 1 mohm), U201 | pad 1 inner edge centre (132.3, 40.9) | pad 2 inner edge centre (132.3, 45.9), under the body | `shunt_in_F.png` |
| R235 (5 V, 5 mohm) | pad 1 inner edge centre (172.1, 123.0) | pad 2 inner edge centre (172.1, 128.1) | (listing only) |

### 2.4 USB pairs (`pairs.py`, output in `pairs.txt`)

- **Geometry:** 0.22 mm wide, 0.15 mm apart on F.Cu over In1 at 0.2104 mm, er 4.4. Single line by Hammerstad: w/h 1.05 (1.23 with thickness), e_eff 3.22, Z0 64 ohm
  (IPC-2141: 64.4), about 62 under mask; differential 2 Z0 (1 - 0.48 exp(-0.96 s/h)) = 94 to 98 ohm; closed formulas read high for tight pairs, so 90 to 95 is my estimate.
  Inside 90 +-15 %. Impedance control is in the order notes. No field solve done.
- **Longest, HC_UP (U120 pins 6, 7 to U180 pins 30, 31):** DP 129.42 mm (126.9 on F.Cu, 2.5 on B.Cu, 2 vias at (42.0, 50.6) and (44.2, 49.8): the legs are crossed there), DM 129.78 mm, no via.
  Skew 0.4 mm plus two barrels (3.1 mm): about 20 ps. Under it In1 is whole: the only places where the plane is not whole within 0.15 mm of a leg are single antipads
  (0.5 mm each, 12.0 mm of DP and 6.2 mm of DM in all, longest run 1.5 mm at (76.7..78.4, 85.6)). No slot, split or plane edge is crossed. Ground via 1.1 and 2.2 mm from the two signal vias.
  Legs 0.13 to 0.16 mm apart for 116 of 129 mm, apart by more than 0.5 mm for 12.9 mm (fan-outs and the crossing).
- **Through the isolator:** PC_DP 14.40 mm with 3 vias, PC_DM 16.46 mm with 5 (F.Cu, B.Cu and 1.5 mm on In2 each, joining J100's A and B rows and D100): about 35 ps at worst.
  All over PC_GND on In1/In4; ground vias 0.6 to 2.7 mm from the signal vias. H0_UP (U100 to U120): 18.27/18.26 mm on F.Cu, no via, plane whole but at U100's pins.
- **Others:** HA_UP 52.5/51.9 mm; HD1..8 30 to 56 mm on F.Cu; J1..8 18.7 mm (C ports 20.7/21.8). The DM leg of each HD pair has a loop of 2.2 mm and two 0.2 mm vias to the switch's second ball
  (C1 to C4) with the nearest ground via 2.0 to 2.4 mm away: a stub of 5 mm with the barrels, nothing at 480 Mbit/s. HD1_DM runs 3 mm along the edge of a row of antipads at (54.1, 100.6..104.0), not across it.
- **Adjacent layer splits:** no pair runs on In2 over the supply regions of In3 (only the PC pair is on In2, where In3 is empty). 43 nets on In2 pass from over one supply region to another; all are levels,
  enables, CC lines and ALLOFF_N.

### 2.5 Isolation

| Layer | PC copper to bench copper | Where |
|---|---|---|
| F.Cu | 5.04 mm | (23.9, 45.6), at U100's bench pins |
| In1, In4, B.Cu | 5.10 mm | (24.0, 42.7) |
| In2, In3 | 5.74 mm | In3 has no PC copper but via pads; the 12 V plane stays 5.74 mm off |

Parts with pads on both sides: U100 only (pins 1 to 10 PC, 11 to 20 bench). J100 has PC nets, two SBU pads without a net and its shell. No bench plane lies under a PC part.
There is no slot in the board under U100 (Edge.Cuts holds the outline only): the surface distance is the 5.04 mm of FR-4 and mask.

### 2.6 Ground and planes

- In1 and In4 are one piece each. Largest holes: 8.7 x 3.1 mm (12V_SW's vias), the XT60's pins (4.4 x 4.8), connector slots (4.7 x 2.5 and smaller). Under the QFNs and the DSBGAs only single antipads.
  `voids.py`, pictures `whole_In1.Cu.png`, `whole_In4.Cu.png`.
- Ground pours: F.Cu 404 pieces, In2 65, B.Cu 75. Every piece holds a ground via or a through pad, or touches one (the three large ones without a via hang on J601.16, J1300.SH, J600.14); the slivers of
  under 1.5 mm2 at the three core regulators abut the "regulator GND" zone of the same net. No floating piece found (`iso_mfg.py` and the follow-up in my notes).
- In3: 12 V 11954 mm2, 3.3 V 7987 mm2, 5 V 6353 mm2, each in one piece.
- Thermal reliefs: surface pads solid everywhere; through pads on spokes (N4). Small capacitors' ground pads are solid in pours or islands with a via in the pad; I did not count one-sided cases.

### 2.7 Manufacturing

| Item | In the board | Limit used | |
|---|---|---|---|
| Track | 0.12 mm (56 pieces: QW1_SCL_M, SUPn sense, a few others), 0.135 (CC6B_R), else 0.15 and up | JLCPCB six layers 0.09 mm | ok |
| Via | 3413 of 0.45/0.25, 325 of 0.35/0.20 (ring 0.075), 15 of 0.6/0.25 | "Min via hole size/diameter 0.2 mm/(0.3/0.35 mm)" **is in `mfg/release/FABRICATION_NOTES.txt`** | ok |
| Via in pad | 0.35 mm vias in pads 0.25 and 0.30 mm wide (hubs, U220, fuses, U210 pin 3): the via's ring is 0.025 to 0.05 mm wider than the pad each side, 0.175 to 0.2 mm to the next pad | filled and capped is ordered (note line "Via Covering") | ok |
| Hole to hole | same net 0.281 mm (hub centre pads' own holes to ground vias), different nets 0.300 mm (N6) | project rule 0.25 mm | ok |
| Via pad to via pad of another net | 0.127 mm | 0.09 mm | ok |
| Copper to edge | 0.30 mm (F.Cu, left, at J100), else 0.45 to 0.50 | 0.2 to 0.3 mm | ok |
| Smallest slot | J100's shell 0.6 x 1.2 mm; XT60 0.85 x 1.95 | 0.5 mm | ok |
| Mask webs | QFN-60 0.17 mm; DSBGA 0.09 mm (N7) | 0.1 mm | see N7 |
| Smallest copper gap, silkscreen over pads | not measured by me | | section 4 |

### 2.8 Heat (my estimates of dissipation; copper from the board)

| Part | Loss at full load | Copper and vias |
|---|---|---|
| F200 fuse, 20 A | about 1 W (2 to 3 mohm assumed) | pads 2.7 x 2.9 mm, 9 vias each into fields of 75 to 83 mm2 on three layers |
| Q200, Q201, 20 A | 0.6 to 0.75 W each (1.4 mohm, hot) | drain pads 4.55 x 4.41 mm with 25 vias each; 12V_MID 98 + 106 + 106 mm2 on F.Cu, In2, B.Cu, shared by both; NTC TH502 between them |
| R205, 20 A | 0.4 W | 4 and 3 vias in the pads, 12 V pour with 108 vias |
| U210, 8 A | 1.5 to 2 W | 7 ground vias at the IC, 20 vias in the 12 V pour, SW pour 45 mm2, 5V_L pour 88 mm2 |
| R235, 8 A | 0.32 W | 7 vias in pad 2 |
| U3x00 | 0.5 to 1 W | 5 PGND vias, VOUT pour 57 mm2 |
| Q3x00, Q3x01 | 0.2 to 0.4 W each | Q3x00: 4 vias in the drain to the 12 V plane, 12 V pour 18 to 20 mm2; Q3x01: SW1 pour 63 to 64 mm2 with the inductor's pad, 3 source vias |
| Electronic fuses at 3 A | 0.25 to 0.4 W (28 to 45 mohm) | 3 vias in the input pad, 9 in its pour; output pour 10.9 mm2 then the shunt and the outlet pour |
| Shunts 20 mohm at 3 A, 10 mohm at 5 A | 0.18 W, 0.25 W | 1206 pads in pours of 10 to 60 mm2 |
| U220 | 0.4 to 0.6 W | one via each in pins 3 and 4, small pours |

Beside something hot: C205 (N8), C207 11 mm from R205, C243/C244 9 mm from R235, C3x05 10.8 mm from L3x00 (centre to centre). Crystals: all more than 19 mm from any of the parts above.
The input column (x 128..138, y 6..47) takes about 3 W at 20 A on 4 cm2: the warmest place of the board. No thermal solve was done.

## 3. Checked and found right

- Buck loop of the supplies about 4 x 3.5 mm on one layer over solid ground; 100 nF at the FETs; boot capacitors at the pins (`s1_buck_F.png`).
- 5 V converter: PGND strip joined to the top pour and to C233's ground pad 0.5 mm away; FB divider behind the ground strip (`u210_zoom_F.png`).
- Core regulators follow Raspberry Pi's layout including the cut in layer 2 under LX and the separate ground of the filter capacitor.
- Every shunt looked at is tapped from the inside of its pads (2.3).
- Ground return to the XT60: 7 mV and 0.12 W at 20 A in the worse of two bounds; the planes are not cut into strips (2.2).
- USB pairs: no plane gap crossed, skew 20 to 35 ps, geometry near 90 ohm (2.4).
- Isolation 5.04 mm and more on every layer; nothing but U100 across (2.5).
- No floating ground copper; plane layers whole (2.6).
- The finer via option and filled, capped vias are in the order notes (2.7).
- Supplies 2 to 4 have the same vias in the same pads as supply 1 (`vip.py`).

## 4. Not checked, and what would

- **The smallest copper gap anywhere** and **silkscreen over pads**: not measured (KiCad's own DRC does; I was told not to rerun the project's checks).
- **Real impedance and eyes:** formulas only. JLCPCB's impedance report for the stack-up, or a TDR on a board.
- **Temperatures:** estimates of loss and copper only. A thermal camera at 20 A; first the input column and U210.
- **The 5 V plane, the supplies' lanes on B.Cu and the four input nets:** not solved by me; COPPER.md's figures are plausible against hand estimates.
- **Per-via currents:** my sheet models take vias as ideal ties.
- **Lands against the makers' drawings** (U210's shaped VIN pad, the DSBGA): not compared; another helper's part.
- **Polarity of L300/L350/L400 as JLCPCB places them** (the placement file turns them 180 degrees; `mfg/jlc_rotation.py` gives its reason): only a look at JLCPCB's placement preview settles it.
- **Solder mask webs as made** (N7): JLCPCB's production file.

## Scripts

`extract.py` (board to pickle, KiCad's Python), `view.py` (pictures), `q.py`, `vip.py` (vias in pads), `ras.py`, `voids.py`, `gnd_dc.py`, `p12_dc.py` (sheet solves),
`pairs.py`, `iso_mfg.py`; outputs `dump.txt`, `zones.txt`, `pairs.txt`, `iso_mfg.txt`, `p12_opt.txt`, `p12_pes.txt`.
