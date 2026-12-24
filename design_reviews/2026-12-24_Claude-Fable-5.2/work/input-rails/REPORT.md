# input-rails: the 12 V input and the two fixed rails

Helper `input-rails`, 2026-12-24. Sources: `~/pcbs/BenchPower/hardware/checks/netlist.net` (through `netdump.py`), the routed board
(`board_dump.py` here, with KiCad's Python), the data sheets in `~/pcbs/BenchPower/datasheets/`, `gen/design.py`, `gen/blocks.py`,
`gen/lib.py`, `gen/passives.json`, `mfg/jlc_footprint_cache.json` (JLCPCB's own record of each order code: the maker's part number).
Pin tables, package drawings, the MOSFET's operating-area diagram, the inductor's table and the XT60's drawing were read as pictures
(`work/big/input-rails/`). Scripts beside this file: `pads.py` (a footprint's pads), `board_dump.py` (my parts on the routed board).

**Result: no blocker and no major finding in this part.** Every pin of the seven chips is on the net its data sheet asks for, the
footprints count their pads as the packages do, the exact variants ordered are the ones the circuit assumes, and the values in
`gen/design.py` recompute. What follows are four minor findings (none needs a board change) and notes.

## 1. Findings, worst first

### F1 (minor) The 5 V converter's own limit can lie under the monitor's 11 A trip, and its coil's guaranteed saturation lies under the converter's limits

- Place: U210 TPS56A37, L230 MWSA1004S-3R3MT, `gen/design.py` lines 86 to 92 (`RAIL5_TRIP = 11.0`, the check "5 V inductor saturation"), `firmware/src/outlet.c:29` (`RAIL_TRIP 11.0f`).
- Evidence: SLVSHC9 page 5, "CURRENT LIMIT": low-side valley limit **10 / 12 / 13.8 A**, high-side peak limit 12.75 / 15 / 17.25 A. Ripple
  5.1 x 6.9 / (12 x 3.3 uH x 500 kHz) = 1.78 A, so the converter limits at an output of valley + 0.89 A = **10.9 A (least), 12.9 (typical), 14.7 A (most)**.
  `design.py` compares the coil with the monitor's trip only (11 + 0.89 = 11.9 A < 12.8 A). The coil's table (Sunlord, page 8, row MWSA1004S-3R3MT,
  read as a picture): saturation 12.8 A in the column every piece holds, 16.0 typical; heating 9.5 / 11.0 A.
  - With a converter at the low end (10 A valley) the rail limits at 10.9 A, **before** the monitor's 11 A: the rail then sags, falls under 65 % and
    hiccups (256 us on, 10.5 x 4.7 ms = 49 ms off, section 6.3.6) instead of the latched "all off" with its reason. Nothing is damaged; the claim "above 11 A the monitor switches everything off" is not sure to hold.
  - With a converter at the high end the coil sees up to 13.8 A valley and about 14 to 15 A peak in an overload, over the 12.8 A that every piece holds
    (under the typical 16). It is a moulded powder coil (gentle loss), the valley limit cannot run away, and the hiccup ends it after 256 us; TI's own example takes a 15 A coil for the same chip (page 17).
- Smallest fix: no board change. Set the monitor's trip to 10.0 A (`RAIL5_TRIP`, `RAIL_TRIP`): it is then under every converter's limit (10.9 A at the least),
  still 25 % over the 8 A the firmware shares out, and the coil's check becomes 10.9 A of 12.8. Say in `DESIGN_NUMBERS.md` that in a dead short of the rail the converter's hiccup, not the coil's rating, is what holds.
- Confidence: verified (numbers); the consequence is a behaviour, not damage.

### F2 (minor) The fuse runs at 80 to 84 % of its rating at the unit's full current

- Place: F200 BSMD2410C-2250T (C49305069: `mfg/jlc_footprint_cache.json`), `firmware/src/outlet.c:28` (`INPUT_TRIP 21.0f`), `gen/design.py` `IN_A = 20`.
- Evidence: `fuse-2410.pdf` page 1: 100 % of rating for 4 hours at least, 200 % for 60 s at most; page 2: 25 A, 1.8 mohm cold, I2t 1187 A2s, 250 V, breaks 100 A.
  20 A is 80 %, the 21 A trip 84 %; the usual rule is 75 % at 25 C, less when warm (the sheet's derating curve is a picture I did not read off). 20 A2 x 1.8 mohm = 0.72 W cold in a 6 x 2.5 mm body.
  It holds by the table at 25 C; in a warm box over hours it may open with nothing wrong.
- Smallest fix: none before the order. If "an hour of everything" on the bench shows it warm, the same series' 30 A (BSMD2410C-2300T, same footprint, 1.6 mohm) is the part for 21 A: the XT60 is rated 35 A, the MOSFETs and the three-layer copper are not what the fuse protects first.
- Confidence: verified (ratings), likely (the nuisance).

### F3 (minor, a check in `gen/design.py`) The switch-on check takes the ceramics at half value where the MOSFET is stressed most

- Place: `gen/design.py` lines 199 to 205 (`c_bus`, `i_most`, "switch-on stays inside half the MOSFET's continuous operating area at 13.2 V").
- Evidence: the worst point is the start of the ramp (the whole input across Q201, the bus at 0 V), and there the 24 x 22 uF have their full value, not the half they keep at 12 V:
  8 x 220 uF x 1.2 + 24 x 22 uF x 1.1 = 2.69 mF, 75 uA / 0.9 uF x 2.69 mF = **0.224 A**, 53 % of the 0.42 A read at 13.2 V (the script has 0.198 A, 47 %, and its own limit is 50 %).
  Also C203 (CL10A105KB8NNNC, 1 uF 50 V X5R 0603) loses value with the 2 to 14 V it carries during the ramp (est. 30 to 40 % at 14 V; no curve at hand), which raises the current late in the ramp, where Q201 has little voltage left: at 7 V across it the area allows 1.5 A.
  My reading of diagram 3 (BSC014N04LS rev. 2.7, page 6, at 300 dpi): the DC line runs from 6.1 A at 3.6 V to 0.1 A at 27 V, slope -2.04: 5.0 A at 4 V, 0.53 A at 12 V, 0.44 A at 13.2 V. The script's 4.6 / 0.51 / 0.42 are a little lower: on the safe side.
- Consequence: none for the order; the real margin is about two (at 25 C case; at 50 C about 1.5).
- Smallest fix: `c_bus` with the ceramics whole in that check. Confidence: verified.

### F4 (note) What nothing limits: a short of the 12 V bus itself

- The LM74800 has no current sense. A short of the internal bus while on: the bench supply's limit or F200 (1187 A2s) ends it; Q200, Q201 (792 A pulsed, 1.4 mohm), R205 (3 W, 5 x for 5 s) stand that.
  D202 and R204 then do their work: C203 holds 24 V, the source falls to 0, the zener clamps gate to source at about 13 V with (24 - 13) / 100 = 0.11 A for 0.1 ms (HGATE to OUT may bear 15 V, SNOSD95C 7.1; the MOSFET 20 V).
- Switching ON into a shorted bus with a supply that can give tens of amperes would put Q201 in its linear region at 12 V (the area there: 5 A for 1 ms, 1 A for 10 ms). `bringup/BRINGUP.md` step 2 sets the supply to 1.5 A: keep that for every first power of a new board, and measure 12 V to GND with an ohmmeter first.

### Notes that change nothing

- N1. **3.3 V spread** is a little wider than the model's 3 %: FB 784 to 816 mV over -40 to 150 C (SLUSEA4D page 6), 31.6 k and 10 k at 1 %: 3.212 to 3.447 V (0 to 85 C: 3.228 to 3.430 V). Still under the 3.5 V that `design.py` checks.
- N2. **PG's pull-up** R264 6k8 is under TI's "10 k to 100 k" (9.3.8), 0.49 to 0.51 mA against V(OL) 0.3 V at 0.5 mA; the same paragraph says the pin sinks about 4 mA. Fine.
- N3. **3.3 V output capacitance**: on the net stand 3 x 22 uF, 4 x 10 uF, 3 x 4.7 uF, 4 x 1 uF, 96 x 100 nF, about 100 uF effective (est.), against table 10-2's "typical 40, minimum 15 uF"; the maximum is in an application report that is not in `datasheets/`. More capacitance lowers the crossover of this current-mode loop; I expect it stable. A 0.5 A load step on 3V3 with a scope on the bench settles it.
- N4. **C201** (CAP to VS) 220 nF 50 V X5R 0402 keeps perhaps 150 nF at 13 V (est.); the rule is 10 x (Ciss + Ciss) = 86 nF typical, 120 nF at the MOSFETs' maximum 6.02 nF (SNOSD95C 10.2.3.2; BSC014N04LS table 5). Enough.
- N5. **5 V output capacitance**: 5 x 22 uF before the shunt (about 75 uF at 5 V, est.), behind 5 mohm 2 x 220 uF cans and 8 x 1 uF + 22 x 100 nF. Table 7-2 allows 1 to 10 x 22 uF of ceramics (35 uF effective for two); the cans have their own resistance and damp. The bench's step test on C238 is the right one.
- N6. **Q200 against a negative surge**: with the bus charged (+12 V on its drain) and the input clamped by D200 at -38.9 V it would see 51 V, over its 40 V (it is avalanche rated, 170 mJ). A reversed 12 V or 24 V supply gives 24 or 36 V: fine. Only a car's transients would get there; TI's example has 60 V MOSFETs for that.
- N7. **C318 (100 nF on ALLOFF_N)** is discharged by an INA226's open-drain ALERT (U201.3, U230.3; "open-drain digital output current 10 mA" absolute, SBOS547C 5.1) with nothing in series: some tens of mA for a few microseconds, 0.5 uJ. Suspected only, and common practice; 100 ohm in series with the capacitor would end the question.
- N8. After the plug is pulled with no load the bus stays near 7 V for a long time (both converters stop at 6.6 to 7.5 V; what remains are the two 118 k dividers and leakages on 2.4 mF: est. a minute or more). Harmless: every output is off by then; the next switch-on ramps from there.
- N9. Start order of the two rails is not fixed: 5 V starts at a bus of 7.64 V (8.16 V at most), 3.3 V at 7.86 V (8.32 V at most), 4 ms apart at 55 V/s, either first within tolerance. While only 5 V is up, LVL_5V (5.1 V through 10 k / 10 k) feeds 0.4 mA into U505's input diode (20 mA allowed); nothing else of mine crosses.

## 2. Tables

### 2.1 U200 LM74800QDRRRQ1, WSON-12 (DRR). SNOSD95C page 3, figure 6-1 and table 6-1, as a picture

| Pin | Data sheet | Net (netlist) | What the data sheet asks | Verdict |
|---|---|---|---|---|
| 1 | DGATE | DGATE: Q200.4 only | gate of the ideal-diode MOSFET | ok |
| 2 | A | 12V_IN (Q200.1-3, behind F200) | anode: source of that MOSFET | ok |
| 3 | VSNS | 12V_IN | sense input, switched to SW inside | ok (as figure 10-1) |
| 4 | SW | IN_SW: R200 115k | top of the over-voltage ladder | ok |
| 5 | OV | IN_OV: R200 115k from SW, R201 10k to GND | 1.231 V rising (1.195 to 1.267), 1.13 V falling | ok: 15.39 V (14.67 to 16.13), back at 14.1 V |
| 6 | EN/UVLO | IN_UV: R202 69k8 from 12V_IN, R203 10k to GND | 1.231 V rising, 1.132 V falling; shutdown under 0.67 V typ. May go to V(A) when the input is reversed (7.1) | ok: on 9.82 V (9.37 to 10.29), off 9.03 V (8.56 to 9.41) |
| 7 | GND | GND | | ok |
| 8 | HGATE | HGATE: Q201.4, D202.1 (cathode), R204 100R to C203 1u to GND | gate of the cut-off MOSFET; C(dVdT) through R1 to GND (figures 9-3, 10-1: 100 ohm) | ok |
| 9 | OUT | 12V_SW: Q201.1-3, D202.2 (anode), R205.1, U201.10 | source of the cut-off MOSFET | ok |
| 10 | VS | 12V_MID + C200 100n to GND | "middle point of the common drain back to back MOSFET"; 100 nF to GND | ok |
| 11 | CAP | IN_CAP: C201 220n to 12V_MID | at least 0.1 uF between CAP and VS | ok (N4) |
| 12 | C | 12V_MID (Q200.5, Q201.5) | cathode: drain of the ideal-diode MOSFET | ok |
| 13, pad | RTN | `unconnected-(U200-RTN-Pad13)`; on the board the pad has that net too (`board_dump.py`) | "Leave exposed pad floating. Do Not connect to GND plane" (table 6-1, 10.4) | ok |

Footprint `Package_SON:WSON-12-1EP_3x3mm_P0.5mm_EP1.5x2.5mm`: pads 1 to 6 down the left, 7 to 12 up the right, pad 13 of 1.5 x 2.5 mm: figure 6-1's counting; land pattern DRR0012E on page 44 (0.25 wide, 0.5 pitch, 2.5 long pad).

### 2.2 Q200, Q201 BSC014N04LS, TDSON-8 FL. Rev. 2.7 page 1 (pin drawing) and page 10 (outline), as pictures

| Pad | Data sheet | Q200 net | Q201 net | Verdict |
|---|---|---|---|---|
| 1, 2, 3 | S | 12V_IN (= U200 A) | 12V_SW (= U200 OUT) | ok |
| 4 | G | DGATE | HGATE | ok |
| 5 (tab; the maker's 5 to 8) | D | 12V_MID | 12V_MID | ok: common drain |

Body diodes (anode at the source): Q200 conducts input to MID and blocks MID to input: the ideal diode. Q201 blocks MID to bus when off and lets the bus feed MID (so VS lives from the bus when the input is gone): the cut-off. Both as figure 10-1.
Footprint `Package_TO_SOT_SMD:TDSON-8-1`: pads 1 to 4 on one edge at 1.27 mm, pad 5 the tab side; the outline has 1 to 4 on one edge (1 at the index mark), 5 to 8 with the tab opposite: the same sense of counting (a quarter turn, no mirror). "FL" joins leads 1 to 3 inside the package; three pads on one net suit it. Lead tips at +-3.0 to 3.2 mm (E1 5.90 to 6.42), pads centred at 2.9, 0.85 long: on the leads.

### 2.3 U210 TPS56A37RPAR, VQFN-HR-10 (RPA). SLVSHC9 page 3 (figure 4-1, table 4-1) and page 27 (land pattern), as pictures

| Pin | Data sheet | Net | What the data sheet asks | Verdict |
|---|---|---|---|---|
| 1 | EN | EN_5V: R230 100k from 12V, R231 18k to GND | 1.18 V on (1.26 max), 1.07 V off, 1 uA + 3 uA; at most 5.5 V | ok: on at 7.64 V (8.16 max), off at 6.61 V; 1.98 V at 12.6 V, 3.8 V at D201's clamp |
| 2 | FB | FB_5V: R233 75k 0.1 % from 5V_L, R234 10k 0.1 % to GND, C241 150p across the top | 0.6 V; table 7-2: 73.2 k / 10 k, 150 pF (100 to 200) for 5 V | ok: 5.100 V (5.015 to 5.186) |
| 3 | AGND | GND | | ok |
| 4 | PG | not connected | open drain; may stay open | ok |
| 5 | SS | SS_5V: C234 47n to GND | t = C x 0.6 V / 6 uA | ok: 4.7 ms (TI's example has 47 nF) |
| 6 | SW | SW_5V: L230.1, C235.2 | | ok |
| 7 | BOOT | BST_5V: C235 100n (50 V) to SW | 0.1 uF, 10 V or more | ok |
| 8 | VIN | 12V + C230-C232 3 x 22u, C233 100n | 4.5 to 28 V; over 10 uF ceramic and 0.1 uF | ok |
| 9 | PGND | GND | | ok |
| 10 | MODE | MODE_5V: R232 52k3 to GND | "Connect this pin with a 52.3K resistor to AGND" | ok |

Footprint `BenchPower:Texas_RPA0010A_VQFN-HR-10_3x3mm`: every pad's centre and size equals the land pattern RPA0010A (pads 1 to 4 at x -1.4, pitch 0.5; 10 at (-0.93, -1.4); 5 at (-0.93, 1.4); 9 a strip 0.4 x 2.1 at x -0.21; 8 at x 0.95 with three fingers; 6 a strip 0.25 x 1.7 at x 0.37; 7 at (0.87, 1.4)); figure 4-1 is the same pattern turned a quarter, not mirrored.

### 2.4 U220 TPS62933PDRLR, SOT-583 (DRL). SLUSEA4D page 3, figure 7-2 and table 7-1, as a picture

| Pin | Data sheet (P version) | Net | What the data sheet asks | Verdict |
|---|---|---|---|---|
| 1 | RT | not connected | floating: 500 kHz (450 to 550) | ok |
| 2 | EN | EN_3V3: R260 100k from 12V, R261 18k to GND | 1.21 V on (1.28 max), 1.17 V off (1.1 min), 0.7 + 1.4 uA; at most 5.5 V | ok: on at 7.86 V (8.32 max), off at 7.46 V |
| 3 | VIN | 12V + C260 22u, C261 100n (1.2 mm from the pin) | 3.8 to 30 V; "a 100-nF capacitor connected directly to the VIN and GND pins" (10.3) | ok |
| 4 | GND | GND | | ok |
| 5 | SW | SW_3V3: L260.1, C262.2 | | ok |
| 6 | BST | BST_3V3: C262 100n (50 V) to SW | 100 nF, 16 V or more | ok |
| 7 | PG (SS on the versions without P) | PG_3V3: R264 6k8 to 3V3; U120.26, U140.26 (two hubs' RESET_N); R198, R199 47k to HUBA_RST_N, HUBC_RST_N | open drain, at most 5.5 V, low at 0.5 mA: 0.3 V | ok (N2) |
| 8 | FB | FB_3V3: R262 31k6 from 3V3, R263 10k to GND | 0.8 V; table 10-2: 31.3 k / 10 k, 4.7 uH at 500 kHz | ok: 3.328 V (N1) |

Footprint `Package_TO_SOT_SMD:SOT-583-8`: 1 to 4 down the left, 5 to 8 up the right: figure 7-2.

### 2.5 U201 and U230 INA226AIDGST, VSSOP-10 (DGS). SBOS547C page 3, figure 4-1 and table 4-1, as a picture

| Pin | Data sheet | U201 (input) | U230 (5 V rail) | What the data sheet asks | Verdict |
|---|---|---|---|---|---|
| 1 | A1 | I2CB_SDA | I2CA_SDA | table 6-2: A1 = SDA, A0 = SDA is 1001010 | ok: 0x4A, as `gen/pins.py` (`MONITOR["IN"]`, `["5V"]`) |
| 2 | A0 | I2CB_SDA | I2CA_SDA | | ok |
| 3 | Alert | ALLOFF_N | ALLOFF_N | open drain; off after power-up (register 06h resets to 0) | ok (N7) |
| 4 | SDA | I2CB_SDA | I2CA_SDA | at most 6 V | ok |
| 5 | SCL | I2CB_SCL | I2CA_SCL | at most VS + 0.3 V: pulled to the same 3V3 | ok |
| 6 | VS | 3V3 (+100n) | 3V3 (+100n) | 2.7 to 5.5 V | ok |
| 7 | GND | GND | GND | | ok |
| 8 | VBUS | 12V | 5V | 0 to 36 V | ok |
| 9 | IN- | 12V (load side of R205) | 5V (load side of R235) | "load side of shunt" | ok |
| 10 | IN+ | 12V_SW (supply side) | 5V_L (supply side) | "supply side of shunt" | ok |

Footprint `Package_SO:MSOP-10_3x3mm_P0.5mm`: 1 to 5 down the left, 6 to 10 up the right: figure 4-1. Other parts on ALLOFF_N: R313 10k to 3V3, C318 100n, SW302, U300.31, RESET of U500 to U504.
On the board the two sense wires of U201 leave R205's pads at their inner edges (picture `work/big/input-rails/shunt_fcu.png`).

### 2.6 The exact variants

| Ordered (JLCPCB's record of the code) | Siblings | What the circuit assumes | Verdict |
|---|---|---|---|
| LM74800QDRRRQ1 (C3215600) | LM74801: comparator only, no regulation of the forward drop (table, page 3) | either would do; the 800's regulated 10.5 mV is the gentler | ok |
| TPS56A37RPAR (C22392669) | one variant; pin-compatible TPS56637 6 A, TPS56837 8 A | 10 A, Eco-mode, 500 kHz with 52.3 k at MODE | ok |
| TPS62933PDRLR (C5219254) | 62933: SS at pin 7 (must not float); F: forced PWM; O: out-of-audio, PG; 62932: 2 A | PG at pin 7, fixed 2 ms soft start, PFM, 3 A | ok: pin 7 is used as PG |
| INA226AIDGST (C2653870) | DGSR: the same on a larger reel | | ok |
| BSC014N04LS (C2760081) | BSC014N04LSI: with a Schottky-like diode | logic level, 1.4 mohm at 10 V, +-20 V gate | ok |
| RVT1E221M0810 (C72497) | | 220 uF **25 V**, 8 x 10 | ok on 12 V and 5 V |
| CL31A226KAHNNNE (C12891) | | 22 uF 25 V X5R 1206 | ok |
| BSMD2410C-2250T, SMBJ24CA (Goodwork), SMBJ15A (Jingdao), BZT52C12 (MDD), HoJLR2512-3W-1mR-1%, RLP25FEGMR005 (3 W), MWSA1004S-3R3MT, FXL0630-4R7-M, NCP15XH103F03RC, XT60PW-M | | as `gen/lib.py` says | ok |

### 2.7 The LM74800 block against its typical application (figure 10-1) and what happens when

Same circuit as figure 10-1: common drain, VS and C at the middle, C(CAP) to VS, C(VS) and C(IN) 100 nF to GND, 100 ohm and C(dVdT) from HGATE to GND, the OV ladder from SW. Added: D202 (gate to source of Q201), the UVLO divider on EN.

| Case | What happens | Evidence |
|---|---|---|
| Plug-in, live | 12V_IN jumps; only C202 100 nF (50 V) and D200 there: rings to 2 x at most, under D200's 26.7 V. Q200's diode lifts MID (A over C stays under 5 V). C203 holds Q201's gate at 0 V through 100 ohm, so the edge cannot turn it on. HGATE starts when EN is over 9.82 V: 29 ms to the threshold (1 uF x 1.6 V / 55 uA), then the bus rises at 55 V/s (35 to 83): 0.13 A typ, 0.22 A most into 2.4 to 2.7 mF; 12 V after about 0.25 s; rails come up at a bus of 7.6 to 7.9 V, about 0.17 s after plug-in | 7.5 I(HGATE) 39 / 55 / 75 uA; equation 2 |
| Reversed input (-12 V) | D200 is bidirectional and blocks; Q200's diode blocks; DGATE is tied to A; EN sits at -1.5 V, allowed when A is negative; MID is held near 0 by Q201's diode. Q200 sees 12 V. Nothing flows | 7.1: A to -65 V; pins to V(A) |
| 15 V | Not cut off for sure (threshold 14.67 to 16.13 V). The bus is then 15 V: D201 stands 15 V (breaks at 16.7 V or more), cans 25 V, converters 28 V | `smbj15a.pdf` page 2, table 1 |
| 24 V | OV is 1.92 V before HGATE ever starts: the bus stays at 0 V. Q201 holds 24 V. D200 stands 24 V (breaks at 26.7 V or more); a ringing plug-in is clamped at 38.9 V, under Q201's 40 V and the capacitors' 50 V | `smbj24ca.pdf` page 3 |
| A supply that folds back | Needs 0.2 A for the bus, then about 1 A for some ms as both converters fill their rails, then the unit's own 0.2 A: any supply does. If the input falls under 9.03 V the cut-off opens and the next start is a slow ramp again: no fast chatter | |
| Short of the 12 V bus | F4 | |
| Input pulled | Q200 blocks back-flow in 0.5 us; EN falls, HGATE is tied to OUT and C203 follows the bus down through R204; the next plug-in ramps from wherever the bus is | 9.3.2.2 |
| Over-voltage while on | HGATE sinks 168 mA at least: the gate's 85 nC are gone in a microsecond; R204 keeps C203's 1 uF (0.12 A, 0.1 ms) from slowing it | 7.5 |

Gate drive against the MOSFETs' +-20 V: DGATE to A 10 to 13 V; HGATE to OUT 10 / 11.1 / 14.5 V, and D202 (11.4 to 12.7 V at 5 mA, generic BZT52C12 figures) takes the gate's 39 to 75 uA when the drive is higher. On-resistance is specified at 10 V and 4.5 V: fully on either way.

Q201 during switch-on: F3. With both converters starting at a bus of 7.6 to 7.9 V (4.1 to 5.6 V across Q201): about 0.5 A for the 5 V rail's 620 uF in 4.7 ms, 0.25 A for the 3.3 V rail, 0.2 A of ramp: 1 A of the 2.5 A the diagram allows for ever at 5.6 V (4.4 A for 10 ms). `design.py` assumes 1.5 A there: on the safe side.

### 2.8 The converters

| | U210, 5.1 V | U220, 3.3 V |
|---|---|---|
| Output, with tolerance | 0.6 V x 8.5 = 5.100 V; 0.591 to 0.609 V over temperature, 0.1 % resistors: 5.015 to 5.186 V | 0.8 V x 4.16 = 3.328 V; 3.212 to 3.447 V (N1) |
| Mode, frequency | MODE 52.3 k: Eco-mode, 500 kHz fixed | RT open: 500 kHz; P version: PFM |
| Inductor | 3.3 uH (table 7-2's value for 5 V). Ripple 1.78 A, 8.9 A peak and 8.02 A rms at 8 A. MWSA1004S-3R3MT: 12.8 A / 9.5 A at least. Against the chip's limits: F1 | 4.7 uH (table 10-2). Ripple 1.02 A (1.44 A at worst), 2.2 A peak at the 1.46 A load. FXL0630-4R7-M (`fxl1040.pdf` page 14): 7.5 A saturation, 5.5 A heating at least: over the chip's 5.8 A high-side limit, as 10.2.2.7 asks |
| Soft start | 47 nF: 4.7 ms | fixed 2 ms |
| Enable | on 7.64 V, off 6.61 V (1.0 V of hysteresis; TI asks over 0.5 V) | on 7.86 V, off 7.46 V |
| Output capacitance | N5 | N3 |
| Boot | 100 nF 50 V | 100 nF 50 V |
| Power good | open, unused | 6k8 to 3V3; holds two hubs (U120, U140) in reset directly, hubs A and C (U160, U180) through 47 k; high 70 us after FB passes 90 % |
| Loss, heat | 64 x (19.4 x 0.425 + 8.5 x 0.575) mohm x 1.4 + 0.48 + 0.1 = 1.76 W at 8 A: 93 C junction in a 40 C room at 30 C/W | small |

Start order: the cut-off ramps the bus; both dividers hang on the bus, so neither converter runs before 7.6 V. N9 for the order of the two.

### 2.9 Power pins by voltage

| Pin | The data sheet needs | Rail | Worst case of the rail | Verdict |
|---|---|---|---|---|
| U200 VS | 3 to 65 V, 70 V abs (SNOSD95C 7.3, 7.5) | 12V_MID | 11.4 to 12.6 V; 38.9 V at D200's clamp | ok |
| U200 A, VSNS, EN (through 69k8) | -60 to 65 V | 12V_IN | -24 to +38.9 V | ok |
| U210 VIN | 4.5 to 28 V, 32 V abs (SLVSHC9 5.1, 5.3) | 12V | 12.6 V; 16.13 V before the cut-off acts; 24.4 V at D201's clamp | ok |
| U220 VIN | 3.8 to 30 V, 32 V abs (SLUSEA4D 8.1, 8.3) | 12V | the same | ok |
| U210 EN, U220 EN | to 5.5 V, 6 V abs | dividers | 2.5 V at 16.13 V, 3.8 V at 24.4 V | ok |
| U220 PG | to 5.5 V | 3V3 | 3.45 V | ok |
| U201, U230 VS | 2.7 to 5.5 V, 6 V abs (SBOS547C 5.1) | 3V3 | 3.21 to 3.45 V | ok |
| U201 IN+, IN-, VBUS | 0 to 36 V, 40 V abs | 12V_SW, 12V | to 24.4 V | ok |
| U230 IN+, IN-, VBUS | the same | 5V_L, 5V | 5.19 V | ok |
| Q200, Q201 drain to source | 40 V | | 24 V (a 24 V supply), 38.9 V clamped; N6 | ok |
| Q200, Q201 gate to source | +-20 V | | 13 V; 14.5 V, clamped near 12.7 V by D202 | ok |

### 2.10 Ratings

| Part | Rating | What it sees | Verdict |
|---|---|---|---|
| C200, C202 100 nF | 50 V X7R (CL05B104KB54PNC) | 12.6 V; 38.9 V clamped | ok |
| C201 220 nF | 50 V X5R (GRM155R61H224KE01D) | 14.1 V at most (CAP to VS) | ok |
| C203 1 uF 0603 | 50 V X5R (CL10A105KB8NNNC) | bus + gate drive: 25 V, 29 V at the cut-off's limit | ok |
| C205-C208 (and the supplies' four) 220 uF | 25 V, 183 mA of ripple at 120 Hz (`rvt-220u.pdf` page 2, row 220 uF, column 25 V, 8 x 10) | 12.6 V (16.1 V); the converters' 500 kHz ripple goes into the 22 uF ceramics beside each (13 mohm against the cans' some tenths of an ohm): tens of mA in a can (est.) | ok |
| C243, C244 220 uF | 25 V | 5.2 V; behind the 5 mohm shunt: about 10 mA of ripple (est.) | ok |
| 22 uF 1206 | 25 V X5R | 12.6 V (16.1 V; 24.4 V clamped), 5.2 V, 3.45 V | ok |
| C234, C235, C262, C241, C233, C261 | 50 V | 0.9 V, 5 V, 5 V, 4.5 V, 12 V, 12 V | ok |
| D200 SMBJ24CA | stands 24 V, breaks 26.7 to 30.7 V, 38.9 V at 15.4 A | protects U200 (70 V), Q200/Q201 (40 V), C200/C202 (50 V) | ok |
| D201 SMBJ15A | stands 15 V, breaks 16.7 to 18.5 V, 24.4 V at 24.6 A | cut-off at 16.13 V at most, 0.57 V under its least breakdown; protects converters (32 V), cans (25 V), INA226 (40 V) | ok |
| D202 BZT52C12 | 12 V, 0.4 to 0.5 W (no sheet in `datasheets/`) | 75 uA for ever; 0.11 A for 0.1 ms in a bus short | ok |
| F200 | 25 A time-lag, 1187 A2s | 20 A, trip at 21 A | F2 |
| R205 1 mohm | 3 W (HoJLR2512-3W) | 0.40 W at 20 A; 20 mV (21 mV at the trip) of the INA226's 81.92 mV | ok |
| R235 5 mohm | 3 W (RLP25FEGMR005) | 0.32 W at 8 A, 0.6 W at 11 A, 1.1 W at the converter's highest limit; 55 mV at 11 A of 81.92 | ok |
| J200 XT60PW-M | 35 A, 80 V, 1.2 mohm | 20 A | ok |
| Q200, Q201 | 1.4 mohm at 10 V | 0.78 W each at 20 A, hot | ok |
| TH500-TH503 NCP15XH103F03RC | 10 k, B(25/50) 3380 K | 10 k to 3V3, 100 nF, U505 Y12, Y9, Y8, Y7 to MUX1_OUT to U300.40; `firmware/src/analog.c` uses 3380 and x / (1 - x) with the thermistor at the bottom: right | ok |

### 2.11 `gen/design.py` recomputed

| Value | The script | Mine | |
|---|---|---|---|
| `R_FB_5V` 75 k | 5.10 V; 5.015 to 5.186 | the same | agree |
| `L_5V` ripple, peak, rms | 1.78 A, 8.9 A, 8.0 A | the same | agree |
| 5 V inductor saturation | 11.9 A against 12.8 A | arithmetic right; the chip's own limits are not compared | F1 |
| `P_5V` | 1.8 W, 53 C | 1.76 W | agree |
| `R_FB_3V3` 31.6 k | 3.328 V, x 1.03 = 3.43 V at most | 3.212 to 3.447 V over the whole temperature range | N1 |
| 3.3 V ripple, worst peak | 1.02 A; 1.44 A, 2.18 A | the same | agree |
| `R_PG` | 0.49 mA | 0.49 mA (0.51 at most) | agree |
| `R_OVIN_TOP` 115 k | 15.4 V; 14.7 to 16.1 | 15.39 V; 14.67 to 16.13 (1 % each) | agree |
| `R_UVIN_TOP` 69.8 k | 9.8 V | 9.82 V on (9.37 to 10.29), 9.03 V off | agree |
| `P_INFET`, `P_INSH` | 0.78 W, 0.40 W | the same | agree |
| `I_INRUSH` | 0.13 A, 0.20 A most, 218 ms, 2.4 mF | 0.13 A; **0.22 A most** with the ceramics whole at the start | F3 |
| Operating area at 4 / 12 / 13.2 V | 4.6 / 0.51 / 0.42 A | 5.0 / 0.53 / 0.44 A | agree (theirs lower) |

## 3. Checked and found right (beyond the tables)

- **XT60's polarity.** Footprint pad 1 (x 0) is "-" and GND, pad 2 (x 7.2) is "+" and 12V_XT. Amass's drawing (`xt60pw-m.pdf` page 2, enlarged): the end view with the two pins shows the square cell above and the cell with cut corners below, tails to the left; that view is a first-angle projection of the plan beside it (the tails, the far side of the plan, lie next to it), so in the plan with the mouth to the left the square cell, "+" on every XT60, is at the top: turned to the footprint (mouth up) it is at the right, pad 2. On the board the mouth looks out over the top edge (J200 at y 8.5, body to y -7.9). A wrong reading would cost nothing but a refusal to start: reversal is blocked.
- **The fuse, the clamp and the order along the path**: J200.2, F200, then D200 and U200 behind the fuse, Q200, Q201, R205, then D201 and the bulk. D200 is bidirectional (it must be, for reversal); D201's cathode is on 12V.
- **Copper of the path** is zones on three layers with 31 to 105 vias each, pads joined solid (picture `in_fcu.png`); I did not compute it (another helper's).
- **The cans' polarity in the netlist**: pin 1 on 12V / 5V, pin 2 on GND (KiCad's CP footprints: pad 1 is "+").
- **INA226 with its supply off and the bus on**: "no special considerations for power-supply sequencing ... the bus voltage can be present with the supply voltage off" (SBOS547C page 10, 6.3.1).
- **Monitor ranges**: 21 A x 1 mohm = 21 mV and 11 A x 5 mohm = 55 mV, both inside 81.92 mV; one count is 2.5 mA and 0.5 mA.
- **MUX1's channels** in `gen/pins.py` equal the netlist at U505 (Y7 TEMP_AIR, Y8 TEMP_IN, Y9 TEMP_SUP, Y10 LVL_5V, Y11 LVL_3V3, Y12 TEMP_5V).
- **Thermistors' places**: TH502 between Q200 and Q201, TH500 4 mm from U210.

## 4. Not checked, and what would settle it

- **Loop stability of both converters with the real capacitor mix** (N3, N5): no model run. The bench's step tests (C238; add one on 3V3).
- **The capacitors' loss with voltage** (C203, C201, the 22 uF): estimates, no makers' curves at hand. Only F3's margin depends on it.
- **BZT52C12**: no data sheet in `datasheets/`; its knee at 50 uA is taken as within a volt of 12 V. A meter from Q201's gate to its source on the first board (expect 10 to 13 V).
- **The fuse's derating curve with temperature** (a picture in `fuse-2410.pdf` page 4, not read off).
- **The XT60's polarity** rests on reading the drawing's projection: a continuity test from the "+" of a mating plug to F200 before the first power.
- **TPS62933's largest allowed output capacitance** (in TI's application report, not here).
- **The copper's resistance and heat at 20 A**, the land patterns against JLCPCB's parts, and the placement turn of each part: other helpers'.
