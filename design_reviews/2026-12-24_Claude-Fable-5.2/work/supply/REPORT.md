# The four programmable supplies: helper `supply`, 2026-12-24

Read from the netlist (`hardware/checks/netlist.net` through `netdump.py`), the routed board (KiCad's Python, read only) and the makers' data sheets in `datasheets/`.
Scripts beside this file: `same.py` (channels 2 to 4 against 1, ports 6 to 8 against 5), `numbers.py` (all arithmetic below), `board_look.py`, `sense_route.py`,
`sense_zone.py` (the board). Page pictures are in `work/big/supply/`.

**No blocker and no major finding.** Every pin of the converter, both transistors' pads, the straps, the four addresses, the polarity of jack and terminal and the lock
are as the data sheets require. What follows would not change the order; findings 1 and 2 change a sentence in `docs/COMMANDS.md` or a line of firmware, and are worth a measurement at bring-up.

## 1. Findings, worst first

### F1. minor: the converter's own current limit is good to about +-0.2 A, not to its 50 mA step (likely)

- **Place:** U3100 pins 12, 13 across R3106 (10 mohm); `docs/COMMANDS.md` line 93 ("0.05 to 5 A, in steps of 0.05 ... it holds the current there"); `firmware/src/outlet.c` line 881 (0.5 A after `*RST`), line 397 (the monitor's guard at 1.2 x limit + 50 mA).
- **Evidence:** SLVSF01B 6.5, "Current loop regulation voltage" (page 8): 48 / 50 / 52 mV and 28 / 30 / 32 mV. The same +-2 mV at both points is an offset, not a gain error: +-0.2 A across 10 mohm at any setting.
  Nothing is given below 30 mV, and nothing at all for V(ISN) under 2 V (the condition is "2 V to 21 V"). There is no curve of limit against setting in the sheet.
- **What follows (est, `numbers.py` last block):** set 0.5 A: it limits somewhere from 0.3 to 0.7 A, and the monitor switches off at 0.65 A. Set 0.25 A: 0.05 to 0.45 A, monitor at 0.35 A.
  Set 0.05 A: 0 to 0.25 A; with the offset the wrong way the output may not rise at all. So at small limits a board inside its limit may see the voltage fall, or the outlet goes off instead of holding the current.
  The monitor (INA226, 10 uV of offset = 1 mA) is the accurate one, and it is hardware: nothing unsafe.
- **Smallest fix:** none in copper (10 mohm is what 5 A needs: 63.5 mV is the register's end). Measure the held current at 0.05, 0.25, 0.5 and 1 A at bring-up, at 5 V and at 1 V out; then say the accuracy in `COMMANDS.md`, and either raise the least limit or widen the guard at small limits.

### F2. note: between 5.02 and 5.89 V a locked port's fuse is on or off by its history (numbers verified, consequence suspected)

- **Place:** U1501 pin 2 (OVLO), R1505 37k4, R1506 10k; `firmware/src/outlet.c` lines 32, 33 (5.4 V may be told to a locked port; it is switched on when the supply reads under 5.52 V).
- **Evidence:** SLVSFC9C 6.5 (page 9): OVLO rising 1.183 / 1.20 / 1.223 V, falling 1.076 / 1.09 / 1.116 V. With 1 % resistors and +-0.1 uA: off above 5.516 / 5.688 / 5.896 V, **on again only below 5.017 / 5.167 / 5.381 V** (7.3.3, page 26: it waits for the falling threshold).
- **What follows:** a supply that was at 12 V and is brought to 5.2 to 5.4 V, then its USB-C port switched on locked: the firmware finds "under 5.52 V" and enables the fuse, whose pin stands at 1.10 to 1.16 V, inside the hysteresis. Whether a fuse coming out of shutdown starts as "over" there is not in the data sheet. If it does, the port stays dead with no error until the supply dips under about 5.17 V.
- **Settle it:** bring-up: SUP1 at 12 V, down to 5.4 V, `:PORT 5 ON` locked, does VBUS5 come? If not: let the firmware pass through 5.0 V first, or allow a locked port 5.0 V only.

### F3. note: design.py's check "compensation zero with 2200 uF on the jack ... crosses at 264 Hz and more" is the buck's figure

- **Place:** `gen/design.py` line 170. In boost the gain has the factor (1 - D) (SLVSF01B equation 19): at 20 V from 11.4 V the loop crosses at 264 x 0.57 = 150 Hz, **under** the zero at 169 Hz.
- By my estimate the margin is still about 40 to 50 degrees (the load's pole lies at 20 Hz and above, not at zero), and `sim/spice/loops.py` is said to cover it. The same line: "up to 11 kHz of bandwidth into the ceramics alone" uses the printed 230 uF; with the ceramics' loss under bias I get 16 to 24 kHz at 5 V (est), still under a tenth of 398 kHz (8.2.2.7). No change.

### F4. notes, one line each (none changes the order)

- **OVLO pin above its recommended 1.5 V:** 4.28 V at 20.3 V on a locked supply, 5.17 V at the converter's highest over-voltage threshold 24.5 V; absolute maximum 6.5 V (SLVSFC9C 6.1, 6.3). The pin table allows the pin as an active-low enable, so logic levels are meant to stand there. `design.py` line 80 knows it. Verified.
- **Coil in an overload:** the average limit is 10.4 A typical, about 12 A at the most (table: +15 % at 20 k), plus half the ripple with a coil 20 % low: 11.7 to 13.6 A peak, over the 10.4 A every piece holds, under the typical 15 A. `DESIGN_NUMBERS.md` says 11.7. In normal use (60 W enforced by the limit register) the peak is 7.5 A at worst.
- **INA226 with no input filter on a shunt that carries 398 kHz:** in boost at 20 V 3 A about 0.5 A rms of ripple passes R3106 (est: the capacitors behind the shunt against the six before it). The INA226 samples at 500 kHz +-30 % (SBOS547 6.4.2), so 398 kHz is inside the band; a piece whose rate lands within about 1 kHz of it shows a slow beat in the current reading. Suspected; look at the reading's noise at 20 V 3 A.
- **2 ms from EN to the first I2C write** (`outlet.c` line 466): the sheet gives no such time. VCC's 10 uF from a 60 mA regulator is up in under 0.9 ms; the MODE detection follows. If the first write is not answered at bring-up, this is where.
- **DISCHG stays set while the output is on** (`supply.c` MODE_BASE 0x30 | OE): 7.3.6 ties the sink to OE = 0. Confirm at bring-up that a supply that is on with no load does not draw the 100 mA (2 W at 20 V).
- **U1500 with its 5 V rail at 0 V and 20.3 V on VBSW** (the rail dies while a supply feeds the port): OUT - IN is 20.3 V, over the recommended VIN + 20, under the absolute VIN + 21 (22 above -10 C) (SLVSFC9C 6.1, 6.3).
- **SS34 against VOUT's -0.3 V:** D3101 holds SUP1 at -0.4 to -0.5 V under a reversed source; ISN's absolute minimum is -0.3 V. A transient case only; a reversed battery burns the diode first.
- **4.7 ohm in the upper gate** adds about 10 ns to its turn-off (6 ohm x 3.2 nC of Miller charge at 2.6 V); the sheet gives no dead time and TI's board has 1 ohm. Look at the no-load input current and the transistors' temperature at 5 V out.
- **The task named Q3102, Q3103 as discharge transistors: they are not.** They are the I2C pass transistors (gate on the converter's VCC). The discharge is the chip's own sink (40 to 170 mA) and R3107.

## 2. The tables

### 2.1 TPS55288RPMR, U3100 (26 pins; SLVSF01B figure 5-1 and table 5-1, pages 3 and 4, read as pictures)

The footprint `Texas_RPM0026A_VQFN-HR-26_3.5x4mm_P0.5mm` against the land pattern on page 53 (top view): pad 1 top left, 2 to 6 down the left at y -1.0 to +1.0, 7 bottom left,
8 to 12 along the bottom at x -1.125, -0.625, -0.125, +0.625, +1.125, 13 bottom right, 14 to 18 up the right, 19 top right, 20 to 23 along the top at x +1.05, +0.25, -0.25, -1.05,
bars 24, 25, 26 at x -0.625, 0, +0.625, each 0.375 x 1.425. All 26 agree in number and place with the drawing's dimensions. On the board the pads carry the nets of this table (`board_look.py`).

| Pin | Name | Net | What the sheet requires | Verdict |
|---|---|---|---|---|
| 1 | DR1L | S1_LG -> Q3101 gate | gate of the lower buck transistor | ok |
| 2 | DR1H | S1_HG -> R3108 4R7 -> Q3100 gate | gate of the upper buck transistor | ok |
| 3 | VIN | 12V | 2.7 to 36 V, 40 V absolute | ok |
| 4 | EN/UVLO | ENA_S1: R3104 10k from the expander (U503 P16), R3105 100k to ground, INA226 alert | over 1.26 V on, under 0.4 V shut down; 20 V absolute | ok: 3.0 V on, 0 V with no firmware |
| 5 | SCL | S1_SCL -> Q3102 source | at most VCC + 0.3 V | ok (2.3) |
| 6 | SDA | S1_SDA -> Q3103 source | at most VCC + 0.3 V | ok |
| 7 | DITH/SYNC | GND | to ground: no dithering | ok |
| 8 | FSW | R3100 49k9 to ground | 9.09 to 100 k | ok: 398 kHz |
| 9, 24 | PGND | GND | | ok |
| 10 | AGND | GND | | ok |
| 11, 26 | VOUT | S1_VO | 0.8 to 22 V, 25 V absolute | ok |
| 12 | ISP | S1_VO, by its own track to R3106 pad 1 | the converter's side of the shunt, within VOUT +-6 V | ok |
| 13 | ISN | SUP1, by its own track to R3106 pad 2 | the load's side | ok |
| 14 | FB/INT | open | with internal feedback (register 4 bit 7 = 0, the default) an open-drain fault output | ok: figure 8-1 leaves it open; the firmware never sets bit 7 (`supply.c`: R_FEEDBACK takes 0 to 3) |
| 15 | MODE | R3101 6k19 to ground (24k9 on U3200, U3400) | table 7-2 | ok: internal VCC, 0x74 (0x75), PFM |
| 16 | CDC | open | "20 k or floating" (6.5, V(CDC)); compensation is by register, 0 V by default | ok |
| 17 | ILIM | R3102 31k6 to ground | equation 5 | ok: 10.4 A |
| 18 | COMP | R3103 20k + C3116 47n to ground, C3117 100p to ground | 8.2.2.7 | ok |
| 19 | VCC | C3115 10 uF 10 V to ground; the two pass transistors' gates | more than 4.7 uF | ok |
| 20 | BOOT2 | C3107 100n to SW2 | 0.1 uF to SW2 | ok |
| 21, 25 | SW2 | L3100 pin 2; snubber R3109 2R2 + C3122 1n to ground | 25 V absolute | ok |
| 22 | BOOT1 | C3106 100n to SW1 | 0.1 uF to SW1 | ok |
| 23 | SW1 | L3100 pin 1, Q3100 source, Q3101 drain | | ok |

**The sense pins are Kelvin on the board** (`sense_route.py`, `sense_zone.py`): pad 12 has its own track through In2.Cu to a via in R3106's pad 1, the S1_VO pour is cut back 0.14 mm round it; pad 13 the same to pad 2. All four channels alike.

### 2.2 AON7544 (Q3100, Q3101) and 2N7002

AON7544 rev 0 page 1, picture: pins 1, 2, 3 source, 4 gate, 5 to 8 drain; 30 V, +-20 V gate, 8.5 mohm at 4.5 V, threshold 1.2 to 2.2 V.
KiCad's `VSON-8_3.3x3.3mm_P0.65mm_NexFET`: pads 1 to 4 on the left, top to bottom, pad 5 the large one with the four right-hand leads: the same order as the sheet's top view.
The sheet has no package drawing; `docs/LAND_CHECKS.md` line 20 compares the pattern with JLCPCB's for C315567.

| Part | Drain | Gate | Source | Role | Body diode |
|---|---|---|---|---|---|
| Q3100 | 12V | S1_HR (DR1H through 4R7) | S1_SW1 | upper (high side) | SW1 -> 12 V: blocks 12 V from the coil when off |
| Q3101 | S1_SW1 | S1_LG (DR1L) | GND | lower (low side) | GND -> SW1: free-wheels |

As figure 8-1 (page 35). Off, nothing passes either way: Q3100 blocks the input, the chip's upper boost transistor (diode SW2 -> VOUT) blocks the output.

2N7002 (CJ, C8545), sheet page 1: 1 gate, 2 source, 3 drain; 60 V, threshold 1 to 2.5 V.

| Part | Gate | Source | Drain | Role |
|---|---|---|---|---|
| Q3102, Q3103 | S1_VCC | S1_SCL, S1_SDA (the chip) | I2CB_SCL, I2CB_SDA | lets go of the bus when the chip has no VCC; diode chip -> bus, so the bus cannot lift the pin |
| Q1500 | UNLOCK5 (U503 P17, R1510 100k to ground) | GND | OV_V5 | on = unlocked: holds the fuse's OVLO pin at ground |

### 2.3 Straps, defaults, power-up

| What | Value | Result (`numbers.py`) | Source |
|---|---|---|---|
| FSW | 49k9 | 398 kHz | equation 3 |
| MODE | 6k19 / 24k9 | 55 to 69 mV / 222 to 277 mV at the pin, inside the windows 40 to 80 and 210 to 321 mV | 6.5 "MODE resistance detection", table 7-2 |
| ILIM | 31k6 | 10.4 A average (8.5 to 12 est); below 1.67 V out x 0.6 V(OUT): 5.0 A at 0.8 V | equation 5 |
| EN | 10k / 100k from 3.3 V | 3.0 V; 0 V with the expander's pin an input | 6.5: 1.15 / 1.23 V |
| Feedback | internal | pin 14 open | register 4, default 0x03 |
| Sense | 10 mohm | 0 to 6.35 A in 50 mA; 5 A default | register 2, default 0xE4 |
| Minimum on-time | | 160 ns needed at 0.8 V from 12.6 V; 130 ns at most | 6.5 |
| Coil for the inner loop | | over 3.0 uH; 3.76 uH with a coil 20 % low | 8.2.2.7 |

**Before any I2C write.** EN low (no firmware: 100k): shut down, under 10 uA, VCC 0 V, the pass transistors off, registers at their defaults, nothing at the output but R3107.
EN high, nothing written: VCC 5.2 V, the strap read, I2C answers, **OE = 0 (register 6 default 0x20): no switching, output off**, no discharge (DISCHG 0).
The defaults that a bare OE would give: reference 282 mV over ratio 0.0564 = **5.0 V**, limit 50 mV = **5 A**, hiccup on, PFM (table 7-12, page 34).

### 2.4 I2C (netlist, `same.py`)

| Chip | MODE resistor | Address | Bus | Its monitor | Port's monitor |
|---|---|---|---|---|---|
| U3100 | R3101 6k19 | 0x74 | B | U3101 A1 SDA, A0 GND: 0x48, B | U1502 A1 VS, A0 GND: 0x44, A |
| U3200 | R3201 24k9 | 0x75 | B | U3201 SDA, VS: 0x49, B | U1602 VS, VS: 0x45, A |
| U3300 | R3301 6k19 | 0x74 | A | U3301 0x48, A | U1702 VS, SDA: 0x46, A |
| U3400 | R3401 24k9 | 0x75 | A | U3401 0x49, A | U1802 VS, SCL: 0x47, A |

Bus A also holds 0x20, 0x21, 0x40 to 0x47, 0x4A and the TCA9539 U504 with A1 = 3V3 (pin 2), A0 = GND (pin 21): 0x76 (SCPS202C table 2), not 0x74 or 0x75. Bus B: 0x20, 0x21, 0x40 to 0x4A. No two alike. As `gen/pins.py` SUPPLY and MONITOR.
Pull-ups 1k to 3.3 V (R309 to R312): 2.9 mA at 0.4 V. The converter reads 0.4 / 1.2 V (6.5), its bus may be 1.7 to 5.5 V. Behind the pass transistor its pin reaches at least 5.0 - 2.5 = 2.5 V high, and never more than VCC - 1 V: the "VCC + 0.3 V" of 6.1 holds while VCC rises, falls or is 0.

### 2.5 The numbers (12 V in, 4.7 uH, 398 kHz; second figure: coil 20 % low and frequency 10 % low)

| Output | Coil average | Ripple | Peak | Against |
|---|---|---|---|---|
| 0.8 V 5 A | 5.0 A | 0.40 / 0.55 A | 5.2 / 5.3 A | the chip's own limit there is 5.0 A typical, 4.0 at least: 5 A only from 1.1 V (documented) |
| 5 V 5 A | 5.0 A | 1.56 / 2.17 A | 5.8 / 6.1 A | 10.4 A saturation, 7.5 A heating |
| 12 V 5 A | 5.4 A | buck-boost, under 2.6 A | under 6.7 A | |
| 20 V 3 A | 5.4 A (5.7 from 11.4 V) | 2.57 / 3.64 A | 6.7 / 7.5 A | 10.4 A; limit 10.4 A average clears 5.7 x 1.2 |

- Gate charge: 10.5 nC at 4.5 V at most, 12 nC at 5.2 V: 2 x 12 nC x 398 kHz = 9.6 mA of VCC's 60 mA; driver 1 A / 1.8 A (7.3.13); boot capacitor droops 0.12 V.
- Transistors: 30 V (36 V for 100 ns) on a 12.6 V bus; the upper one, on all the time above 12 V out: 0.38 W.
- Output capacitors: C12891 is CL31A226KAHNNNE, 22 uF **25 V** X5R (LCSC's page, read today): 20.3 V is 81 %; the chip's over-voltage threshold, 22.5 to 24.5 V, stays under 25. C3118: RVE 100 uF **35 V**, 0.6 ohm, 230 mA at 100 kHz. Of the 2.6 A rms of 20 V 3 A (equation 15) it takes about 60 mA: it stands behind the shunt and its own 0.6 ohm, against 13 mohm of ceramics.
- Compensation by equation 24 solved for the crossover: 9 kHz at 20 V 3 A (limit a fifth of the 73 kHz right-half-plane zero: 14.7 kHz), 12 kHz at 15.9 V, 16 to 24 kHz in buck (limit 40 kHz). Zero 169 Hz, pole 80 kHz.
- Sense resistor: C188070 is RLM12FTCMR010, **1 W** (LCSC's page): 0.25 W at 5 A, 0.40 W at the register's end.
- Snubber: 1 nF x 20.3 V squared x 398 kHz = 0.16 W in a 0.25 W 1206. Bleeder: 88 mW of 125.

### 2.6 The output side

| Case | What happens | Evidence |
|---|---|---|
| Off (EN low) | 4k7 (and the port's 47k4) empty 276 uF from 20 to 0.8 V in 3.8 s, 88 mW | `numbers.py` |
| Off by command (EN high, OE 0, DISCHG 1) | 40 to 170 mA sink: 53 ms typical, 132 at most; 3.4 W at 20 V for that long only: the firmware lets go after 200 ms (`outlet.c` EMPTY_US) | 6.5 I(DISCHG), 7.3.6 |
| A battery or another supply on the output, converter off | no path back: leakage into VOUT 20 uA at most; with the whole unit unpowered too (EN is low, the monitors' inputs bear 36 V without their supply) | 6.5 I(VOUT_LKG) |
| Output above the set value, converter on | PFM (the strap): it stops switching and takes no current (7.4.2); the firmware refuses to switch on onto 0.5 V more than its own | table 7-2, `outlet.c` line 468 |
| Two supplies joined | the higher one feeds, the lower one stops; each holds its own limit | as above |
| Output shorted | the average limit, then hiccup (76 ms off) below 0.8 V; the monitor switches EN off | 7.3.16; register 6 bit 5 |
| Over 22.5 to 24.5 V at VOUT | the chip stops; SMF20A (22.2 to 24.5 V at 1 mA) begins at the same height | 6.5 V(OVP) |

**Polarity.** Barrel jack J3100, DC-005-5A-2.0 drawing: terminal 1 the centre pin (13.6 mm from the front), 2 the sleeve's spring (7.7 mm), 3 the contact that opens.
Netlist: 1 SUP1, 2 GND, 3 open: **centre positive.** The footprint's pads lie as the drawing's "PCB layout top view" (1 and 2 5.9 mm apart, 3 4.7 mm to the side); on the board pad 2 is 7.1 mm from the edge at x = 200, pad 1 13.0 mm: the mouth is at the edge.
Screw terminal J3101: pad 1 SUP1 at y = 17.40, pad 2 GND at y = 12.32; the silk's "+" at y = 16.65 and "-" at y = 12.32 stand by the right pads, on all four.

### 2.7 The way to the USB-C port: the lock

SUP1 reaches VBUS5 through U1501 (TPS259474L) only; the net SUP1 has no other part that leads on (`netdump.py net SUP1`).

| Step | As built | Verdict |
|---|---|---|
| Fuse's OVLO pin 2 | OV_V5: R1505 37k4 from SUP1, R1506 10k to ground, Q1500 drain | ok |
| Transistor | Q1500 2N7002: gate UNLOCK5, source ground | on = pin at ground = no lock-out (pin table: "active low enable") |
| Expander line | U503 (TCA6416A) P17, an input after power-up and after ALLOFF_N (SCPS194F page 1: all channels inputs) | ok |
| Pull with no firmware | R1510 100k to ground: Q1500 off, **locked** | ok |
| Locked, rising | off above 5.516 / 5.688 / 5.896 V (1 %, +-0.1 uA, 80 nA through Q1500) | under the design's 5.9 V; `DESIGN_NUMBERS.md` has 5.52 / 5.69 / 5.893 |
| Locked, falling | on again below 5.017 / 5.167 / 5.381 V | see F2 |
| The firmware's 5.4 V + 1.5 % | 5.481 V, 35 mV under the lowest trip | ok |
| Speed | 1.2 us + 0.4 us; the converter slews at most 10 mV/us: 16 mV | ok |
| 20.3 V locked | pin at 4.28 V of 6.5 V absolute; off | ok: **20 V does not reach a locked port** |
| Unlocked | Q1500 with 3.3 V at the gate: about 80 ohm at worst, 42 mV at the pin with 20.3 V | ok |
| Fuse's limit | R1509 604R: 5.52 A; latches off (suffix L, circuit breaker; comparison table page 4) | ok |
| Its enable | R1507 10k, R1508 100k, BAT54C to the port's monitor alert: about 0.3 V when tripped, under 0.45 V | ok |

Absolute maxima at 20.3 V: fuse IN 28 V, OUT 28 V and VIN + 21 V, OVLO 6.5 V (4.28), monitor inputs 40 V, C1503 50 V, C1514 and C1507 25 V, D1501 stands off 20 V (breaks at 22.2 V), R1512 88 mW of 125. None over.

### 2.8 Power pins by voltage

| Part | Pin | Sees | Allowed |
|---|---|---|---|
| TPS55288 | VIN | 12 V (to 12.6) | 2.7 to 36, absolute 40 |
| | VOUT, SW2, ISP, ISN | to 20.3 V | 22, absolute 25 |
| | VCC | 5.2 V, its own | 6 |
| | EN | 3.0 V | absolute 20 |
| AON7544 | drain-source, gate | 12.6 V, 5.2 V | 30 V, +-20 V |
| INA226 (4 + 4) | VS; IN+, IN-, VBUS | 3.3 V; to 20.3 V | 2.7 to 5.5; 36 |
| TPS259474L U1501 | IN | 0 to 20.3 V (works from 2.7 V up) | 23, absolute 28 |
| 2N7002 | drain, gate | 3.3 V / 4.3 V, 5.4 V | 60 V, +-20 V |
| C3115 | | 5.4 V | 10 V |
| boot, snubber, 100n at VOUT | | 5.2 V, 25 V, 20.3 V | 50 V |
| C3105 220 uF | | 12.6 V | the can's voltage is not in the repository (not looked up) |

### 2.9 `gen/design.py`, this block, done again

| Name | Theirs | Mine | |
|---|---|---|---|
| `R_ILIM_SUP` | 31k6, 10.4 A | 10.44 A | same |
| `I_SUP_LOW` | 5.0 A at 0.8 V (4.0 at least), 6.3 A at 1.0 V | 5.01 (4.0), 6.27 | same |
| `R_BLEED`, `T_EMPTY` | 3.8 s; 53 ms, 132 at most | 3.8 s; 53, 132 ms | same |
| `IL_SUP` | 5.7 A, 2.6 A ripple, 7.0 A peak | 5.66, 2.61, 6.97; 7.5 with the coil 20 % low | same; the spread is not in theirs |
| `IL_SUP_LIMIT` | 11.7 A peak | 11.7; 13.6 with the limit 15 % high and the coil low | theirs is the typical one |
| `R_COMP` | zero 169 Hz, pole 80 kHz, "up to 11 kHz" | 169 Hz, 79.6 kHz; 16 to 24 kHz with the ceramics under bias (est) | F3 |
| check "2200 uF" | crosses at 264 Hz | 264 Hz in buck, 150 Hz in boost at 20 V | F3 |
| `C_SNUB` | 0.17 W | 0.16 W at 20.3 V | same |
| `R_OV_TOP` | 5.52 / 5.69 / 5.893 V | 5.516 / 5.688 / 5.896 V (with Q1500's 80 nA) | same |
| OVLO pin at 22 V | 4.64 V | 4.64 V | same |
| `R_ILM_SUP` | 604R, 5.52 A | 5.52 A | same |
| "5 A at low voltage" | 5.8 A peak | 5.78 A | same |

## 3. Checked and found right

- **Part and suffix:** TPS55288RPMR is the only variant of SLVSF01B. TPS259474LRPW: adjustable OVLO, circuit breaker, PG and PGTH, latch-off (comparison table, page 4); its pins 1 to 10 as table 5-1.
- **Channels 2, 3, 4 are wired as 1,** pin by pin, 45 parts each: the only differences are the MODE resistor, the monitor's A0 and the bus. Ports 6, 7, 8 as port 5 but for the monitor's A0 (`same.py`).
- **Off with no firmware:** EN by R3105, the lock by R1510, the port's two fuses by R1503 and R1508; U503's lines are inputs after reset.
- **Feedback, CDC, DITH, COMP, boot capacitors, VCC** as figure 8-1; the firmware's writes (`supply.c`) keep internal feedback, the strap's address and PFM, and mask the over-current flag while switching on, as 7.3.14 asks.
- **Diodes and cans the right way round:** D3100, D3101 cathode at SUP1; C3118, C3105 pad 1 positive.
- **The INA226's pins** 1 to 10 against its sheet's pin table; IN+ on the converter's side, IN- and VBUS on the jack's side; its alert pulls EN low directly.
- **Coil:** FXL1040-4R7-M, 20 mohm, 10.4 A / 15 A, 7.5 A / 9 A, 30 V (the series' table, row read as text).

## 4. Not checked, and what would

- **The placement file's rotations** for U3100 (VQFN-HR), the AON7544 and the cans (`mfg/jlc_rotation.py`): JLCPCB's own library is needed.
- **The AON7544's package dimensions:** its sheet has no drawing. The pattern was compared with JLCPCB's by the project; AOS's package outline for "DFN 3x3 EP" would settle it.
- **The layout of the switching loops, copper widths and heat:** looked only at the sense pins' routing. TI's SLVUBO4B and SLVAER0C were not read.
- **Loop margins and the ringing at the two switching nodes:** estimated by the sheet's equations only; `sim/spice/` was not run.
- **The current limit at small settings, the lock's state inside its hysteresis, the time from EN to the first answer, the sink with the output on, the INA226's beat:** not in any data sheet; each is one measurement at bring-up (F1, F2, F4).
- **The 220 uF can's voltage (C72497) and the TCA6416A's address pin:** another part of the review.
