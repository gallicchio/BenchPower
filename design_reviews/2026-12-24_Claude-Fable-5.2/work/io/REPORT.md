# Helper `io`: expanders, I2C, all-off, ADCs, multiplexers, contacts, LEDs, Qwiic, thermistors

Second review of BenchPower rev A, 2026-12-24. Everything here is from `~/pcbs/BenchPower/hardware/checks/netlist.net` (through `netdump.py`),
the routed board (`hardware/BenchPower.kicad_pcb`, read with KiCad's Python), the firmware's sources, and the makers' data sheets in
`datasheets/`, whose pin tables and package drawings were looked at as pictures (rendered into `work/big/io/`).

**Result: no blocker and no major finding in this part.** Two minor findings, both curable in firmware, and notes. Every pin of the
seven kinds of chip asked for is on the net its data sheet wants for the package that is ordered; every I2C address worked out from the
straps is the one the firmware uses, on the right bus, and none is used twice.

Scripts beside this file (each reads only the netlist, the board or firmware text; none writes into the project):

| Script | What it does | Result |
|---|---|---|
| `i2c_addresses.py` | every chip on both buses, address from its straps and the data sheets' tables, against `firmware/src/board_tables.c`; each monitor's shunt | 31 chips, 31 in the firmware, 0 faults |
| `expander_lines.py` | each of the 80 expander lines: what is at the other end, which resistor holds it while the pin is an input | below, section 2.3 |
| `chains.py` | LED chain order, multiplexer channels, ADC inputs to header pins, contacts: netlist against the firmware's tables | 0 faults |
| `pin_tables.py` | the data sheets' pin names (typed from the pictures) against the symbol's name of every pin of every such part | 0 different (`pin_tables.md`) |
| `board_look.py` (KiCad's Python) | pads' nets on the board against the netlist for 53 parts of this area; positions; track lengths; bypass distances | 0 different |

## 1. Findings, worst first

### F1. minor (firmware only): the controller's low level on the I2C buses is not guaranteed to be under the TPS55288's 0.4 V threshold

- **Place:** I2CA/I2CB, U300 pins 2 to 5 (GPIO0..3) with R309..R312 = 1 k; U3100..U3400 pins 5, 6 behind Q3102/3 .. Q3402/3; `firmware/src/hal_rp2350.c` (`bus_free`, `hal_init`: the pads' drive strength is never set for these four pins, so it is the reset value, 4 mA).
- **Evidence:** TPS55288 data sheet, electrical characteristics: "I2C input low threshold" V(I2C_L) **0.4 V minimum**, i.e. only a level under 0.4 V is certain to be read as low (high: 1.2 V). RP2350 data sheet, pad table (page 1336): VOL at IOVDD 3.3 V is "0 to 0.5 V" at "IOL = 2, 4, 8 or 12 mA depending on setting". The pull-up of 1 k makes the controller sink (3.33 - VOL) / 1 k = 2.9 to 3.3 mA; scaled from 0.5 V at 4 mA that is up to about 0.41 V. The pass transistor adds nothing (no current flows into the supply's pin). The INA226s and the expanders have 0.3 x VS = 1.0 V and do not care.
- **Why only minor:** real pads are far better than their worst case (a 4 mA pad is some 40 ohm: about 0.15 V at 3.3 mA), so the boards will work; it is a margin that is absent on paper for the four supplies only.
- **Smallest fix:** `gpio_set_drive_strength(pin, GPIO_DRIVE_STRENGTH_12MA)` for GPIO0..3 in `hal_init` (worst case then 0.5 V x 3.3 / 12 = 0.14 V). No board change. Do not raise the pull-ups instead: see N1.
- **Confidence:** the numbers verified; that it matters in silicon, unlikely.

### F2. minor (firmware only): the self-test's window for the 5 V rail can fail a board that is within tolerance

- **Place:** `firmware/src/board.c` `board_test`: `r5 > 4.9f && r5 < 5.5f`; `firmware/src/analog.c`: `analog_volts` takes the ADC's reference as 3.3 V; R504/R505 (10 k / 10 k), U505 Y10, GPIO26.
- **Evidence:** the reference is the 3.3 V rail itself, whose nominal value is 3.328 V (`gen/blocks.py` `rails`: 3.328 V, 3 %); the 5 V rail is 5.10 V, 2.5 %. The firmware computes 2 x node x 3.3 / AVDD: nominal 5.10 x 3.3 / 3.328 = **5.06 V**; with 5 V at -2.5 %, the divider 1 % off and 3.3 V at +3 %: 4.97 x 0.99 x 3.3 / 3.428 = **4.74 V**; with realistic spreads (5 V -1 %, divider -1 %, 3.3 V +2 %) 4.86 V. Both are under 4.9. The upper end is safe (5.40 V at the worst).
- **Smallest fix:** lower limit 4.7 V, or scale by the rail's nominal 3.328 V. No board change. (The thermistors and `LVL_3V3` are ratiometric and not touched by this.)
- **Confidence:** verified by arithmetic; how often it bites depends on the regulators' real spread.

### Notes (none changes the order)

- **N1. I2C at 400 kHz is used close to its limits, on purpose.** 1 k pull-ups, each wire 340 to 411 mm of 0.15 mm track with 30 to 44 vias (`board_look.py`) and 19 to 24 pins. Estimate: 16 chips' pins and 6 address pins at 3 to 8 pF (INA226 3 pF typical, TCA6416A 6 to 8 pF), two 2N7002 drains at about 25 pF, the controller's pin, 40 cm of track at about 0.8 pF/cm, vias: **about 240 pF** (the design's own figure is 200 pF). Rise 30 to 70 % = 0.847 x 1 k x 240 pF = **203 ns** of the 300 ns that fast mode allows; 350 pF would use all of it. Low-level current is 2.9 to 3.3 mA where the INA226 (VOL 0.4 V at 3 mA) and the TCA6416A (IOL 3 mA min at 0.4 V) are specified at 3 mA: 10 % over the test current, against input thresholds of 1.0 V. If a bus misbehaves at bring-up, `I2C_HZ 100000` in `hal_rp2350.c` is the first thing to try.
- **N2. WS2812B-2020-V6: "Supply voltage +3.3 to +5.3 V" is its maximum rating** (data sheet page 3), and `gen/lib.py` line 138 has `VDD=(3.3, 5.5, 6)`. The rail of 5.10 V, 2.5 % reaches 5.23 V: inside, by 70 mV. Correct the library's numbers so that the model's own check guards the right limit.
- **N3. TCA6416ARTWR's thermal pad is 2.45 +-0.1 mm** (data sheet, RTW0024B drawing and land pattern "(2.45)"); the footprint used is KiCad's `WQFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm`, whose pad is 2.6 mm (KiCad also has `..._EP2.45x2.45mm`). The land is 0.075 mm larger per side; the gap to the pins' lands stays 0.2 mm, and the paste is four 1.05 mm squares. Solderable as it is; JLCPCB's own drawing for C182336 lies on it to 0.09 mm (`mfg/release/PLACEMENT_CHECKS.txt`).
- **N4. Both ADCs are selected while the controller is in reset or in its boot ROM.** ADC_CS1_N, ADC_CS2_N and ADC_SYNC_N have no resistors; the RP2350's pads are pulled down after reset (36 to 113 k, input off). Both DOUT then drive ADC_MISO through R601 and R602 (100 R each). Two identical chips held in reset (SYNC/RESET low) and never clocked give the same level, so no current is expected, and 200 R bounds it at 16 mA if they did differ. A blank board sits in this state until it is programmed. A 100 k from each CS to 3V3 would remove the question; not needed for the order.
- **N5. ALLOFF_N while the controller is in reset or in its boot ROM** is R313 (10 k to 3V3) against GPIO19's pull-down of 36 to 113 k (RP2350 data sheet page 1336): 2.58 to 3.03 V. The expanders want 0.7 x 3.3 = 2.31 V for "not reset" (TCA6416A table 6.3: RESET referred to VCCI; TCA9539 the same to VCC). Margin 0.27 V at the worst; were it missed, the expanders would stay in reset, which is "everything off". The firmware switches the pull off (`open_drain`).
- **N6. The voltage inputs' gain leans on a typical figure.** The ADS131M08's input is 330 k x 4.096 MHz / fMOD "without accounting for device tolerance and change over temperature" (section 8.3.3, equation 4); at the 8.000 MHz clock (48 MHz / 6, `clock_gpio_init` on GPIO21 = GPOUT0; range 0.3 to 8.4 MHz, duty 50 %) that is 337.9 k, in parallel with 37.4 k: 33.67 k, gain 30.697 (`INPUT_GAIN 30.69725` agrees). A 10 % spread of the ADC's own resistance moves the reading by 1.0 %. The documents say so and give a calibration per input (`docs/COMMANDS.md` line 131); uncalibrated readings may be some per cent off.
- **N7. The eight CONT lines have no resistor of their own** (`expander_lines.py`: "NONE"): while the expander's pin is an input the photo-relay's LED holds the node within its forward voltage of ground at the pin's leakage of 1 uA at the most (TCA6416A IIH/IIL), a thousand times under the relay's release current (0.35 mA typical; "recovery LED voltage 0.7 V min"). Off is safe; the input may sit near 0.8 V and draw some tens of uA of supply current (delta ICCP).
- **N8. Qwiic pin 1's side could not be read from the JST page in `datasheets/sh-3.pdf`** (it marks circuit No. 1 only for the through-hole parts). The footprint is KiCad's own `JST_SH_SM04B-SRSS-TB`, unmirrored on the board (J720, J721 at the left edge, turned -90: the opening looks off the board, pad 1 = GND nearest the top), and JLCPCB's drawing for C160404 lies on it pad for pad by number (`mfg/release/FOOTPRINT_CHECK.txt`: ok). Nets: 1 GND, 2 QWn_3V3, 3 SDA, 4 SCL: the Qwiic order.

- **N9. The LED data cycle is exactly the data sheet's minimum.** WS2812B-2020-V6 page 5: "Data cycle: T0H + T0L, T1H + T1L >= 1.25 us"; the PIO program makes
  25 steps of 50 ns = 1.25 us, and at a 150 MHz system clock its divider is 7.5, so a bit is 187 or 188 system clocks: 1246.7 or 1253.3 ns. One step more
  of low (`T3 = 13` in `hal_rp2350.c`: 1.30 us, T1L 650 ns, T0L 1000 ns, the latter at its upper edge; or 12 and a divider for 52 ns steps) gives margin.
  These LEDs are known to take much shorter cycles; firmware only.

## 2. The tables asked for

### 2.1 Pins

Every pin's symbol name equals the data sheet's name for that pin number of the ordered package, for all 4 + 1 + 2 + 2 + 8 + 21 + 1 parts
(`pin_tables.py`), and every pad on the routed board carries the netlist's net (`board_look.py`). Sources looked at as pictures: TCA6416A
SCPS194F page 3 figure 5-2 (RTW) and page 4 table 5-1 (the RTW column is the PW column minus 3: RESET is 24, not 3); TCA9539 SCPS202C
page 3 (PW); ADS131M08 SBAS950B page 4 figure 5-1 (PBS) and page 5; 74HC4067 Nexperia rev 9 page 5 (PW, SOT355-1) and page 3; GAQY212GS
rev 1 pages 1 and 4; WS2812B-2020-V6 page 2; SN74AHCT1G125 SCLS378P page 3 (DBV).

Footprints against the drawings: KiCad's WQFN-24, TQFP-32, TSSOP-24, SO-4, SOT-23-5 and the LED's PLCC4 all number counter-clockwise from the
marked corner exactly as the drawings do. SO-4: pads 0.8 x 1.2 mm at 2.54 mm pitch, rows 6.0 mm apart = the maker's "recommended mounting pad".
WS2812B-2020: the data sheet's top view has 3 DI top left, 4 VDD bottom left, 2 GND top right, 1 DO bottom right; KiCad's footprint is that
turned by 180 degrees (1 top left, 2 bottom left, 3 bottom right, 4 top right), same handedness; pads 0.7 x 0.7 with gaps 1.13 and 0.40 mm as drawn.

Requirements and verdicts (the nets are in the generated tables that follow):

| Chip | Pin(s) | Requirement (data sheet) | As built | Verdict |
|---|---|---|---|---|
| TCA6416A | 23 VCCI, 21 VCCP | 1.65 to 5.5 V each; VCCI = the bus's supply | both 3V3, one 100 nF 2.0 to 2.3 mm from the pins | ok |
| | 18 ADDR | "directly to VCCP or ground" | GND (U500, U502), 3V3 (U501, U503) | ok |
| | 24 RESET | active low, pull-up to VCCI; VIH 0.7 x VCCI, pulse 4 ns | ALLOFF_N, R313 10 k to 3V3, C318 100 nF | ok |
| | 22 INT | open drain | open, the firmware polls | ok |
| | 19 SCL, 20 SDA | pull-up to VCCI | 1 k to 3V3 | ok |
| | P00..P17 | inputs at power-on and after RESET; IOH 10 mA; 5.5 V tolerant | section 2.3 | ok |
| | 9 GND, 25 pad | | GND | ok |
| TCA9539 | 24 VCC | 1.65 to 5.5 V | 3V3, 100 nF at 1.6 mm | ok |
| | 2 A1, 21 A0 | to VCC or ground | A1 = 3V3, A0 = GND: 0x76 | ok |
| | 3 RESET | active low; VIH 0.7 x VCC, pulse 6 ns | ALLOFF_N | ok |
| | 1 INT | open drain | open | ok |
| 74HC4067 | 24 VCC | 2 to 10 V | 3V3, 100 nF | ok |
| | 15 E | low = on | GND | ok |
| | 10, 11, 14, 13 S0..S3 | S0 is the lowest bit (table 3) | MUX_S0..S3 = GPIO14..17; the firmware writes `channel << PIN_MUX_S0` | ok |
| | 1 Z | | MUX1_OUT to GPIO26 (ADC0), MUX2_OUT to GPIO27 (ADC1), 100 pF each | ok |
| | Yn | within the rails, or clamp current under 20 mA | section 2.5; U505 Y14, Y15 to GND | ok |
| ADS131M08 | 15 AVDD | 2.7 to 3.6 V, 1 uF to AGND | 3V3_ADC behind FB600, C600/C604 1 uF at 1.8 mm | ok |
| | 26 DVDD | 2.7 to 3.6 V, 1 uF to DGND | 3V3 (3.43 V at the most), C601/C605 1 uF at 1.7 mm | ok |
| | 24 CAP | 220 nF to DGND | C602/C606 220 nF at 1.7 mm | ok |
| | 14 REFIN | internal reference: the tables are "with 100 nF tied to REFIN" | C603/C607 100 nF | ok |
| | 23 CLKIN | 0.3 to 8.4 MHz, duty 40 to 60 % | 8.000 MHz from GPIO21 through R600 33 R, both chips | ok |
| | 22 XTAL2, 27 NC | open | open | ok |
| | 16 SYNC/RESET | low for 2048 clocks or more: reset; 1 to 2047: synchronise | GPIO25, both chips; 300 us (2400 clocks) and 2 us (16 clocks) in `inputs.c` | ok (N4) |
| | 17 CS | one per chip; DOUT is high impedance while CS is high (8.5.1.1, 9.1.5) | GPIO9 and GPIO12 | ok (N4) |
| | 19 SCLK, 21 DIN, 20 DOUT | mode 1; SCLK period 40 ns or more | SPI1: GPIO10 SCK, GPIO11 TX, GPIO8 RX; 8 MHz; DOUT through 100 R each | ok |
| | 18 DRDY | may float, or a weak pull-up | U600: GPIO13; U601: R603 100 k to 3V3 | ok |
| | AINxP / AINxN | AGND - 1.6 V to AVDD + 0.3 V absolute, 10 mA | section 2.4 | ok |
| | 13, 28 AGND, 25 DGND | | GND | ok |
| GAQY212GS | 1 anode, 2 cathode | closes at 2.0 mA at the most; recommended 5 to 30 mA; VF 1.32 V typ, 1.5 max | 200 R from the expander's pin, cathode GND: 5.5 mA (VOH 2.6 V, VF 1.5 V) to 10 mA, 8.4 typical | ok |
| | 3, 4 | 60 V, 0.8 A, either polarity | KnA, KnB to J700 pins 2n-1, 2n, nothing else on the nets | ok |
| WS2812B-2020 | 4 VDD, 2 GND | 3.3 to 5.3 V | 5V (4.97 to 5.23 V), a 100 nF within 2.1 to 2.6 mm of each | ok (N2) |
| | 3 DI | high from 0.55 x VDD = 2.9 V | D300 from U301 at 5 V through R314 330 R; the others from the DO before | ok |
| | 1 DO | | to the next DI; the last (D1104) open | ok |
| SN74AHCT1G125 | 5 VCC | 4.5 to 5.5 V | 5V, C319 100 nF at 1.5 mm | ok |
| | 1 OE | low = on | GND | ok |
| | 2 A | high from 2.0 V, low to 0.8 V; 7 V whatever VCC | LED_DATA, GPIO18 (3.3 V; pulled down in reset) | ok |
| | 4 Y | | LED_5V | ok |

#### Generated: pin, data sheet name, net

**TCA6416A** (U500 U501 U502 U503; table for U500, the others checked the same way by the script)

| Pin | Data sheet | Net at U500 |
|---|---|---|
| 1 | P00 | EN_QW1 |
| 2 | P01 | EN_USB1 |
| 3 | P02 | EN_QW2 |
| 4 | P03 | EN_USB2 |
| 5 | P04 | DATA_OFF1 |
| 6 | P05 | SWAP1 |
| 7 | P06 | DATA_OFF2 |
| 8 | P07 | SWAP2 |
| 9 | GND | GND |
| 10 | P10 | EN_USB3 |
| 11 | P11 | SWAP3 |
| 12 | P12 | DATA_OFF3 |
| 13 | P13 | EN_USB4 |
| 14 | P14 | SWAP4 |
| 15 | P15 | DATA_OFF4 |
| 16 | P16 | HUBA_RST_N |
| 17 | P17 | HUBC_RST_N |
| 18 | ADDR | GND |
| 19 | SCL | I2CA_SCL |
| 20 | SDA | I2CA_SDA |
| 21 | VCCP | 3V3 |
| 22 | INT | open (INT pad 22) |
| 23 | VCCI | 3V3 |
| 24 | RESET | ALLOFF_N |
| 25 | EP | GND |

**TCA9539** (U504; table for U504, the others checked the same way by the script)

| Pin | Data sheet | Net at U504 |
|---|---|---|
| 1 | INT | open (INT pad 1) |
| 2 | A1 | 3V3 |
| 3 | RESET | ALLOFF_N |
| 4 | P00 | CC7A_1 |
| 5 | P01 | CC7B_2 |
| 6 | P02 | DATA_OFF7 |
| 7 | P03 | CC7B_1 |
| 8 | P04 | SWAP7 |
| 9 | P05 | CC7B_3 |
| 10 | P06 | CC8A_1 |
| 11 | P07 | CC7A_2 |
| 12 | GND | GND |
| 13 | P10 | CC8A_3 |
| 14 | P11 | CC8A_2 |
| 15 | P12 | CC8B_3 |
| 16 | P13 | CC8B_1 |
| 17 | P14 | SWAP8 |
| 18 | P15 | DATA_OFF8 |
| 19 | P16 | CC8B_2 |
| 20 | P17 | CC7A_3 |
| 21 | A0 | GND |
| 22 | SCL | I2CA_SCL |
| 23 | SDA | I2CA_SDA |
| 24 | VCC | 3V3 |

**74HC4067** (U505 U506; table for U505, the others checked the same way by the script)

| Pin | Data sheet | Net at U505 |
|---|---|---|
| 1 | Z | MUX1_OUT |
| 2 | Y7 | TEMP_AIR |
| 3 | Y6 | DM1_LVL |
| 4 | Y5 | DP1_LVL |
| 5 | Y4 | DM2_LVL |
| 6 | Y3 | DP2_LVL |
| 7 | Y2 | DM3_LVL |
| 8 | Y1 | DP3_LVL |
| 9 | Y0 | DM4_LVL |
| 10 | S0 | MUX_S0 |
| 11 | S1 | MUX_S1 |
| 12 | GND | GND |
| 13 | S3 | MUX_S3 |
| 14 | S2 | MUX_S2 |
| 15 | E | GND |
| 16 | Y15 | GND |
| 17 | Y14 | GND |
| 18 | Y13 | DP4_LVL |
| 19 | Y12 | TEMP_5V |
| 20 | Y11 | LVL_3V3 |
| 21 | Y10 | LVL_5V |
| 22 | Y9 | TEMP_SUP |
| 23 | Y8 | TEMP_IN |
| 24 | VCC | 3V3 |

**ADS131M08** (U600 U601; table for U600, the others checked the same way by the script)

| Pin | Data sheet | Net at U600 |
|---|---|---|
| 1 | AIN2P | AIN3 |
| 2 | AIN2N | GND |
| 3 | AIN3N | GND |
| 4 | AIN3P | AIN4 |
| 5 | AIN4P | AIN5 |
| 6 | AIN4N | GND |
| 7 | AIN5N | GND |
| 8 | AIN5P | AIN6 |
| 9 | AIN6P | AIN7 |
| 10 | AIN6N | GND |
| 11 | AIN7N | GND |
| 12 | AIN7P | AIN8 |
| 13 | AGND | GND |
| 14 | REFIN | REF1 |
| 15 | AVDD | 3V3_ADC |
| 16 | SYNC | ADC_SYNC_N |
| 17 | CS | ADC_CS1_N |
| 18 | DRDY | ADC_DRDY_N |
| 19 | SCLK | ADC_SCK |
| 20 | DOUT | ADC_SDO1 |
| 21 | DIN | ADC_MOSI |
| 22 | XTAL2 | open (XTAL2 pad 22) |
| 23 | CLKIN | ADC_CK |
| 24 | CAP | ADCAP1 |
| 25 | DGND | GND |
| 26 | DVDD | 3V3 |
| 27 | NCP | open (NCP pad 27) |
| 28 | AGND | GND |
| 29 | AIN0P | AIN1 |
| 30 | AIN0N | GND |
| 31 | AIN1N | GND |
| 32 | AIN1P | AIN2 |

**GAQY212GS** (U700 U701 U702 U703 U704 U705 U706 U707; table for U700, the others checked the same way by the script)

| Pin | Data sheet | Net at U700 |
|---|---|---|
| 1 | A | CONT1_A |
| 2 | K | GND |
| 3 | O1 | K1A |
| 4 | O2 | K1B |

**WS2812B-2020** (D300 D1104 D1204 D1304 D1404 D1505 D1605 D1705 ...; table for D300, the others checked the same way by the script)

| Pin | Data sheet | Net at D300 |
|---|---|---|
| 1 | DO | LED_1 |
| 2 | GND | GND |
| 3 | DI | LED_0 |
| 4 | VDD | 5V |

**SN74AHCT1G125** (U301; table for U301, the others checked the same way by the script)

| Pin | Data sheet | Net at U301 |
|---|---|---|
| 1 | OE | GND |
| 2 | A | LED_DATA |
| 3 | GND | GND |
| 4 | Y | LED_5V |
| 5 | VCC | 5V |

symbol names against the data sheets' for every pin of every such part: 0 different

### 2.2 I2C, complete (`python3 -B i2c_addresses.py`)

Tables used: TCA6416A table 8-3 (ADDR L 0x20, H 0x21); TCA9539 table 2 (A1 H, A0 L: 0x76); INA226 SBOS547 table 6-2 (0x40 + 4 x A1 + A0,
with GND, VS, SDA, SCL counting 0 to 3; DGS pin 1 is A1, pin 2 is A0, figure 4-1); TPS55288 table 7-2 (6.19 k: internal VCC, 74h, PFM;
24.9 k: internal VCC, 75h, PFM).

| Bus A: GPIO0 SDA, GPIO1 SCL (I2C0), R309 R310 1 k to 3V3 | Address | Bus B: GPIO2 SDA, GPIO3 SCL (I2C1), R311 R312 1 k to 3V3 | Address |
|---|---|---|---|
| U500 TCA6416A, ADDR = GND (X1) | 0x20 | U502 TCA6416A, ADDR = GND (X3) | 0x20 |
| U501 TCA6416A, ADDR = 3V3 (X2) | 0x21 | U503 TCA6416A, ADDR = 3V3 (X4) | 0x21 |
| U1101 U1201 U1301 U1401 INA226, A1 = GND, A0 = GND, 3V3, SDA, SCL (USB1..4) | 0x40..0x43 | U2101 U2201 U2301 U2401 INA226, the same straps (12V1..4) | 0x40..0x43 |
| U1502 U1602 U1702 U1802 INA226, A1 = 3V3, A0 = GND, 3V3, SDA, SCL (USB5..8) | 0x44..0x47 | U2501 U2601 U2701 U2801 INA226, the same straps (12V5..8) | 0x44..0x47 |
| U3301 U3401 INA226, A1 = SDA, A0 = GND, 3V3 (SUP3, SUP4) | 0x48, 0x49 | U3101 U3201 INA226, the same straps (SUP1, SUP2) | 0x48, 0x49 |
| U230 INA226, A1 = A0 = SDA (5V) | 0x4A | U201 INA226, A1 = A0 = SDA (IN) | 0x4A |
| U3300 TPS55288, MODE R3301 6k19, through Q3302 Q3303 (SUP3) | 0x74 | U3100 TPS55288, MODE R3101 6k19, through Q3102 Q3103 (SUP1) | 0x74 |
| U3400 TPS55288, MODE R3401 24k9, through Q3402 Q3403 (SUP4) | 0x75 | U3200 TPS55288, MODE R3201 24k9, through Q3202 Q3203 (SUP2) | 0x75 |
| U504 TCA9539, A1 = 3V3, A0 = GND (X5) | 0x76 | | |

- **Against the firmware:** `expanders`, `monitors` and `supplies` in `firmware/src/board_tables.c` name the same 31 (bus, address) pairs, and each
  monitor's shunt in the netlist (20, 10, 5, 1 milliohm) is the one its table entry divides by. No address twice on a bus.
- **Levels:** every INA226 has VS = 3V3 and every expander 3V3: VIH 0.7 x 3.3 = 2.31 V, VIL 0.99 V, on a 3.3 V bus. TPS55288: 1.2 V / 0.4 V (F1).
- **Chips without power:** none of the 27 others can be without supply while the bus is up: all are on 3V3, which also feeds the pull-ups and the
  controller. The four TPS55288 live on their own VCC (pin 19, 0 V when EN is low) and their pins stand only VCC + 0.3 V (absolute maximum
  table): each sits behind two 2N7002 with the gate on that VCC, source at the chip, drain at the bus. VCC at 0: transistor off, body diode
  (source to drain) reversed, the bus does not see the chip. VCC at 5 V: the chip's side follows the bus up to the lower of 3.3 V and
  VCC - Vth (2.7 V at the worst), over its 1.2 V; a low passes either way through the channel (5 to 7 ohm). Right way round.
- **Rise time, pull-ups, capacitance:** N1.
- The Qwiic sockets are not on these buses: GPIO4..7, bit-banged open drain at 100 kHz (`soft_i2c`), so the two hardware blocks are not shared.

### 2.3 The expanders and ALLOFF_N

**ALLOFF_N** (11 pins): RESET of all five expanders (U500..U503 pin 24, U504 pin 3); SW302 to GND; R313 10 k to 3V3; C318 100 nF; U300 pin 31
(GPIO19, only ever pulled low, also read); and the alert outputs (open drain, pin 3) of the two monitors that watch the whole unit, U201 (input)
and U230 (5 V rail). A low resets the registers: every port pin an input (TCA6416A 8.3.4 and figure 8-1 note A; TCA9539 logic diagram note B). Pulse 4 ns /
6 ns; the wire falls at once and rises with 10 k x 100 nF = 1 ms, passing 2.31 V after 1.2 ms; the firmware waits 3 ms before it believes the
chips are back (`outlet.c`, `WIRE_RISES_US`). At power-up the same RC holds RESET under the rising rail: an extra reset. 252 mm of track, held by
100 nF. Level while the controller is in reset: N5. INT pins: open (open drain; polled). The hubs are not switched off by this wire: their reset
lines are released by it.

**Each line while its pin is an input** (`python3 -B expander_lines.py` prints all 80):

| Lines | Chip | Other end | Held by | Rests |
|---|---|---|---|---|
| EN_USB1..8, EN_PSV5..8, EN_12V1..8, EN_SUP1..4 (24) | U500, U503, U502 | 10 k to the fuse's or converter's EN (with the monitor's alert, or a BAT54C) | 100 k to GND at EN | off |
| EN_QW1, EN_QW2 | U500 | TPS2553 EN (TPS2553DBVR: active high, auto retry: device table) | R721, R727 100 k to GND | off |
| DATA_OFF1..8 | U500, U501, U504 | TS5USBC402 OE (pad B4) | 100 k to 3V3 | data off |
| SWAP1..8 | U500, U501, U504 | TS5USBC402 SEL1, SEL2 | 100 k to GND | low |
| UNLOCK5..8 | U503 | gate of a 2N7002 | 100 k to GND | off |
| HUBA_RST_N, HUBC_RST_N | U500 | USB2514B RESET_N of U160, U180 | 47 k to PG_3V3 (R264 6k8 to 3V3) | hub runs once 3.3 V is good |
| CCnA_1..3, CCnB_1..3 (24) | U501, U504 | 34 k, 13k7, 3k4 to the CC node, then 2k2 to the socket | 100 k to GND at the node | open CC |
| CONT1..8 | U502 | 200 R to a photo-relay's LED | the LED itself (N7) | open contact |

`RESTS_LOW {0x090f, 0x0000, 0xffff, 0xffff, 0x0000}` in `board_tables.h` marks exactly the lines above that switch something on (X1 bits
0, 1, 2, 3, 8, 11; all of X3 and X4). Eight relays at 10 mA from U502 are 80 mA of the 160 mA allowed through VCCP.

### 2.4 The ADCs

- **Inputs** (`chains.py`): U600 AIN0..7 are VIN1..8 on J600 pins 1, 3, .. 15 and U601 AIN0..7 are VIN9..16 on J601, each even pin GND; every
  AINxN is GND; each AINxP has 1 M (0603) from the header, 37k4 and 1 nF to GND. The firmware's `volts[8 * chip + channel]` is that order. No input is unused.
- **Range and survival:** gain 30.697 (N6): full scale 1.2 V x 30.697 = 36.8 V. +60 V at the header is +1.95 V at the pin (limit AVDD + 0.3 =
  3.6 V); -44 V is -1.43 V (limit AGND - 1.6 V; -49 V would reach it). Even beyond, 1 M holds the current at 60 uA of the 10 mA allowed. The
  corner is 1 / (2 pi x 32.6 k x 1 nF) = 4.9 kHz.
- **Two on one SPI:** separate chip selects (GPIO9, GPIO12), common SCLK, DIN, SYNC and clock; "the DOUT pin remains high impedance when the CS
  pin is high, allowing the DOUT lines to be shared" (9.1.5). Only U600's DRDY is read; the firmware compares the two chips' status words instead.

### 2.5 The multiplexers (`chains.py`: all 30 channels as the firmware's `A_...` numbers)

| Mux | Channels | Source | Level |
|---|---|---|---|
| U505 (to GPIO26) | DP1..4_LVL, DM1..4_LVL | a USB data line through 100 k, 1 nF | 0 to 3.6 V |
| | TEMP_5V, TEMP_SUP, TEMP_IN, TEMP_AIR | 10 k to 3V3 over a 10 k NTC, 100 nF | 0 to 3.3 V |
| | LVL_5V, LVL_3V3 | 10 k / 10 k from the rail, 100 nF | 2.55 V, 1.66 V |
| | Y14, Y15 | GND | |
| U506 (to GPIO27) | DP5..8_LVL, DM5..8_LVL, CC5A..CC8B_LVL | the line through 100 k, 1 nF | CC: up to 5 V from a far source; 20 V if shorted to VBUS |

A level over 3V3 + 0.5 V at a Y pin opens the switch's clamp diode: from 5 V through 100 k that is 11 uA, from 20 V 160 uA, of the 20 mA allowed
(table 4). Settling: 100 pF at Z shares charge with the channel's 1 nF (a 9 % step towards the previous channel), then 100 k x 1.1 nF = 110 us;
the firmware waits 400 us (3.6 time constants: 0.25 % of the difference left). `adc_gpio_init` switches the pads' digital inputs off.

### 2.6 Contacts, LEDs, Qwiic, thermistors

- **Contacts** (`chains.py`): contact n = U(699+n), anode through R(699+n) 200 R from CONTn, the expander line the firmware's `contact_line[n-1]`
  names (X3 lines 44, 46, 43, 45, 42, 40, 41, 39); cathode GND; outputs alone on J700 pins 2n-1 and 2n.
- **LED chain:** GPIO18 -> U301 (5 V) -> R314 330 R -> D300 (status) -> 12V1..8 -> SUP1..4 -> USB8..1; 21 of 21 in one chain; the firmware's `led_of`
  = {20..13, 1..8, 9..12} and `LED_STATUS 0` are that order. The PIO's timing (0: 300 ns high, 950 low; 1: 650 high, 600 low; 50 ms between
  frames) is inside the data sheet's windows (page 5: T0H 220 to 380 ns, T1H, T0L, T1L 580 ns to 1 us, RES 280 us or more); the cycle: N9.
- **Qwiic:** J720, J721 pins 1 GND, 2 QWn_3V3, 3 SDA, 4 SCL; R722/R723, R728/R729 4k7 from SDA and SCL to the switched QWn_3V3 (so a socket
  that is off is not fed through its pull-ups); R724/R725, R730/R731 100 R to GPIO4..7; D720 SRV05-4 (IO pins 1, 3, 4, 6 on the four wires, pin 2
  GND, pin 5 open as intended: page 1 of its data sheet); U720, U721 TPS2553 with 80k6 (about 0.33 A) and 10 uF. N8 for pin 1.
- **Thermistors:** TH500..503 10 k NTC (B 3380 K in the firmware; Murata's XH code is 3350 to 3399 K) from the node to GND, 10 k to 3V3, 100 nF:
  1.65 V at 25 C. Open reads 3.3 V and shorted 0 V: both outside the firmware's 2 to 98 %, giving NaN, which `board_test` reports as TEMPn.


## 3. Checked and found right (shortly)

- Pin numbers of all seven chip kinds against the ordered packages; RTW against PW for the TCA6416A in particular (pin_tables.py; pictures).
- Board = netlist for the 53 parts of this area (board_look.py).
- 31 I2C addresses from straps = firmware's tables; shunt values (i2c_addresses.py).
- TPS55288 behind pass transistors the right way round; INA226 A0/A1 on SDA/SCL as table 6-2 allows.
- ALLOFF_N reaches all five expanders; nothing on it can drive it high; the firmware's waits cover the 1 ms rise.
- Every expander line has a defined level as an input (CONT by its LED); `RESTS_LOW` agrees.
- ADC: supplies, CAP, REFIN, clock source and frequency, SYNC/RESET pulse lengths, SPI pins on SPI1 and mode, separate CS, DOUT shared through 100 R, DRDY2 pulled up, channel order to header pins, absolute maxima at +60 / -44 V.
- Multiplexers: channel numbers, S0 as the lowest bit on GPIO14, Z to ADC0/ADC1, all levels' clamp currents.
- Photo-relays: polarity, current, pin order, footprint = maker's land; LEDs: pinout and handedness, chain order, supply, a capacitor each, 5 V data level; AHCT1G125 OE low, thresholds.
- Qwiic net order, pull-ups to the switched rail, clamp; thermistor divider and fault readings.
- Order codes in `mfg/release/BenchPower_revA_bom.csv` for these parts: C182336 TCA6416ARTWR, C131972 TCA9539PWR, C179326 74HC4067PW,118, C2862610 ADS131M08IPBSR, C7435107 GAQY212GS, C52917434 WS2812B-2020-V6, C7484 SN74AHCT1G125DBVR (names as in `mfg/release/COST.md` and `gen/lib.py`; not looked up at the seller).

## 4. Could not check

- **Qwiic pin 1's side** from JST's own drawing (N8): JST's drawing of SM04B-SRSS-TB with "Circuit No. 1", or a Qwiic cable held to the first board, settles it.
- **The capacitance of the I2C buses**: estimated, not solved (no field solver allowed). A scope on SDA at bring-up: 30 to 70 % in under 300 ns.
- **The ADS131M08's real input resistance** and its spread: the data sheet gives a typical only. The calibration measures it.
- **Whether two ADS131M08 held in reset with CS low drive DOUT to the same level** (N4): the data sheet does not say what DOUT shows in reset. A current probe or a look at ADC_MISO on a blank board.
- **JLCPCB's placement rotations** beyond what `mfg/release/PLACEMENT_CHECKS.txt` records from their drawings; I did not open their viewer.
- **The seller's listing behind each order code** (network not used).
- **The TPS55288's own SDA low level** when it answers: I found no figure in its data sheet; through 5 to 7 ohm of 2N7002 it adds 25 mV at 3.3 mA.
