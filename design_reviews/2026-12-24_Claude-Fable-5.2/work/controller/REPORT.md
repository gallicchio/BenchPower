# Review of the three RP2354A and what hangs on them (helper `controller`, 2026-12-24)

Parts: U300 (controller), U350 and U400 (debug probes), their regulators, crystals, buttons, level shifters, debug sockets, clamps, and every net that
leaves a controller pin. Sources: `datasheets/rp2350-datasheet.pdf` (build of 2026-10-01; "DS" below, with the PDF's page numbers, one more than the printed ones), `hardware-design-with-rp2350.pdf`
(release 3, 2026-08-20; "HW", printed page numbers), `debug-connector-specification.pdf` (RP-003139-SP-4), the parts' data sheets, `hardware/checks/netlist.net`, the routed board.
Scripts beside this file: `pintable.py`, `place.py`, `local.py`, `board_vs_netlist.py` (all read only).

**No blocker and no major finding in this part.** The three chips are wired as Raspberry Pi's Minimal design is, pin for pin; the regulator's layout is theirs,
with the inductor's dot at the right end on the board and in the placement file; a blank board starts in the USB boot loader on all three chips with nothing held.

## 1. Findings, worst first

| # | Severity | Place | What | Evidence | Smallest fix | Confidence |
|---|---|---|---|---|---|---|
| 1 | minor (use, not the order) | J350/J351, J400/J401: R355-R357, R405-R407 | A probe's SWCLK, SWDIO and UART TX stand at 3.3 V behind 100 ohm when the target's supply is switched off by this very unit. A target whose pins are not fail-safe is fed through its pin's diode: up to (3.3 - 0.6) / (100 + 100) = 13 mA a pin, 27 mA if the target has no series resistor. The connector specification allows it (it demands fail-safe pins of the target, p. 2), and Raspberry Pi's own probe does the same; here the unit also switches the target's power, so "off" may not be off. | netlist: U350.7 -> R357 100R -> J351.1; U350.16 -> R355 -> J350.1; U350.18 -> R356 -> J350.3. Spec p. 2 "Hosts and targets ... MUST have 3.3V failsafe pads" | None on the board. In the firmware or the driver: hold the probe in reset (`PRBn_RUN` low: its pins go to 36-113 k pull-downs, DS p. 1338) while its target's outlet is off; say so in `docs/COMMANDS.md` | verified (circuit); the size of the effect depends on the target |
| 2 | note | J301: R307, R308 (4k7), U300.42/.43 | The controller's own UART is on GPIO28/GPIO29, the only two pins used that are **not** fault tolerant ("Digital IO / Analogue": pin voltage at most IOVDD + 0.5 V, DS p. 1336 table 1680; all other GPIO, RUN, SWCLK, SWDIO are FT: 3.63 V with IOVDD at 0 V). The specification wants fail-safe pins and 100 ohm; the board has 4k7, which limits a probe that drives pin 1 with this unit off to (3.3 - 0.6) / 4.7 k = 0.6 mA. It works at 115200 Bd (4.7 k x ~50 pF = 0.24 us against 8.7 us a bit). A host whose RX has a pull-up below 4.7 k x 2.5 / 0.8 = 15 k would not see a low; this board's own probes have 100 k (R358/R408): low = 0.15 V | netlist: U300.42 GPIO28 -> R308 4k7 -> J301.3; J301.1 -> R307 4k7 -> U300.43 GPIO29. DS p. 1333-1334 table 1674 (type of GPIO26-29 on QFN-60) | none; keep the baud rate at or under about 500 kBd | verified |
| 3 | note | ALLOFF_N: R313 10k, U300.31 | While U300 is in reset, blank or in the boot ROM, its pin pulls down with 36 to 113 k (DS p. 1338, RPD at 3.3 V; reset state "Pull-Down", p. 1333). Against R313 the wire stands at 0.78 to 0.92 x 3.3 V = 2.58 to 3.03 V; the expanders' RESET wants 0.7 x VCC = 2.31 V. It holds, with 0.27 V to spare at the worst chip, and an error would be on the safe side (everything off). The firmware switches the pull off (`open_drain()`, `hal_rp2350.c`) | netlist ALLOFF_N: R313.2(10k to 3V3) C318 SW302 U300.31 U500-U504 RESET, U201/U230 ALERT | none (4k7 at R313 would give 0.88 x VCC at the worst) | verified (numbers); the expanders' threshold is the other reviewer's |
| 4 | note | LED_DATA: U300.29 -> U301.2 | No resistor on this net: the AHCT buffer's input is held low only by the RP2354A's own pull-down, which exists once 3.3 V is up. With 5 V up and 3.3 V down the input floats (FT pad, high impedance) and the first LEDs may flash at power-up or power-down. Cosmetic | netlist LED_DATA: only U300.29 and U301.2; U301 VCC on 5V | none for this order (100 k to ground next time) | likely |
| 5 | note | L300, L350, L400 | The dot. On the board pad 1 carries 1V1 and the silkscreen dot is at pad 1, as in DS Fig. 26 (p. 412: "orientation indicator" at the VOUT end) and HW Fig. 4. The placement file turns the part 180 degrees from KiCad's angle (`mfg/jlc_rotation.py`, C42411119) because JLCPCB's drawing (`mfg/jlc_footprint_cache.json`: silk circle at x = 4012, their pad 2) has the dot at the other pad than Raspberry Pi's footprint: I worked L300 through (KiCad 90, CPL 270: their dot at (+0.7, -0.55) turned 270 lands on (+0.55, +0.70) from the centre, where our F.Fab dot is). What nobody here can see is whether JLCPCB's reel lies as their drawing says. A part turned round does not stop the chip: DS 6.3.8.3 says the output voltage is disturbed "at higher output currents and for higher load transients" | `place.py`: L300 at (58.5, 49.5) rot 90, pad 1 (58.5, 50.2) 1V1_M, pad 2 LX_M, dots at (59.2, 50.9) silk and (59.05, 50.2) fab; L350/L400 rot -90, pad 1 1V1_Px; CPL: L300 270, L350/L400 90 | In the order's remark and at the placement preview: "L300 L350 L400: the part's white dot at the silkscreen dot". At bring-up: look, and measure 1.1 V ripple on C304 | verified (board and file); the reel: not checkable |
| 6 | note | `firmware/src/board.c` `probe_restart()` | BOOT is held low for 20 ms after RUN is let go. The boot ROM reads QSPI_SS after its random-number step and after resetting the pads (DS p. 339-340), no time is given. If `:PROBe:BOOT` does not bring up the boot loader on the first board, lengthen it: firmware only. Holding BOOT low while the other probe runs is harmless: its QSPI_SS output wins against 1 k (HW p. 10: that is what the 1 k is for), 3 mA | netlist: SS_P1 -> R354 1k -> D351 (both anodes) -> PRB_BOOT_N (cathode) -> U300.36; R360 and R410 10k to 3V3 | none | verified (circuit); timing not checkable without the chip |
| 7 | note | the probes | A probe has no button and no SWD socket of its own (U350/U400 pins 24, 25 open, pulled up inside). Blank, it starts in the USB boot loader by itself. Once it holds a program, the only way back is the controller (`PRB_BOOT_N` with `PRBn_RUN`), so a controller without its program cannot reprogram a probe. Load the controller first | netlist | none | verified |
| 8 | note | `gen/lib.py` line 147 | The supply table of the RP2354A gives 3.0 V as the least for USB_OTP_VDD and has no VREG_AVDD; DS table 1688 (p. 1341-1342) says 3.135 V for both (and 2.97 V for QSPI_IOVDD of an RP2354). The rail is 3.328 V +-3 % = 3.228 V at least (`gen/design.py` line 118-120), so it holds by 0.09 V before the drop in the plane; no check says so | DS 6.3.7 p. 408, table 1688 | a `need()` in `gen/design.py` | verified |
| 9 | note | DS table 1679 (p. 1335) | The data sheet's own list of IOVDD pins for QFN-60 reads "11, 20, 30, 38, 45, 54": a misprint (54 is QSPI_IOVDD, 1 is IOVDD in Fig. 2, in Fig. 152 and in the Minimal design's schematic, HW p. 20). The board follows the figures: right | DS p. 16 Fig. 2 as a picture; HW Fig. 15 | none | verified |

## 2. Tables

### 2.1 All 60 pins and the pad (U300; U350 and U400 beside it)

The names in the second column were typed from DS Fig. 2 (p. 16, "RP2350 Pinout for QFN-60 7x7 mm", read as a picture, **not** the 80-pin figure on p. 17)
and compared by `pintable.py` with the symbol's pin names in KiCad's netlist for all three chips: **0 of 183 differ**. `board_vs_netlist.py`: the pads of
all parts 300 to 449 on the routed board carry the netlist's nets (474 pins, 0 differences).

| pin | data sheet (Fig. 2) | symbol | U300 net | U350 / U400 net | the guide and data sheet want | verdict |
|---:|---|---|---|---|---|---|
| 1 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 2 | GPIO0 | GPIO0 | I2CA_SDA | open | see the table of GPIOs | ok |
| 3 | GPIO1 | GPIO1 | I2CA_SCL | open | see the table of GPIOs | ok |
| 4 | GPIO2 | GPIO2 | I2CB_SDA | open | see the table of GPIOs | ok |
| 5 | GPIO3 | GPIO3 | I2CB_SCL | open | see the table of GPIOs | ok |
| 6 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 7 | GPIO4 | GPIO4 | QW1_SDA_M | PRB1_TX / PRB2_TX | see the table of GPIOs | ok |
| 8 | GPIO5 | GPIO5 | QW1_SCL_M | PRB1_RX / PRB2_RX | see the table of GPIOs | ok |
| 9 | GPIO6 | GPIO6 | QW2_SDA_M | open | see the table of GPIOs | ok |
| 10 | GPIO7 | GPIO7 | QW2_SCL_M | open | see the table of GPIOs | ok |
| 11 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 12 | GPIO8 | GPIO8 | ADC_MISO | open | see the table of GPIOs | ok |
| 13 | GPIO9 | GPIO9 | ADC_CS1_N | open | see the table of GPIOs | ok |
| 14 | GPIO10 | GPIO10 | ADC_SCK | open | see the table of GPIOs | ok |
| 15 | GPIO11 | GPIO11 | ADC_MOSI | open | see the table of GPIOs | ok |
| 16 | GPIO12 | GPIO12 | ADC_CS2_N | PRB1_SWCLK / PRB2_SWCLK | see the table of GPIOs | ok |
| 17 | GPIO13 | GPIO13 | ADC_DRDY_N | PRB1_SWDI / PRB2_SWDI | see the table of GPIOs | ok |
| 18 | GPIO14 | GPIO14 | MUX_S0 | PRB1_SWDIO / PRB2_SWDIO | see the table of GPIOs | ok |
| 19 | GPIO15 | GPIO15 | MUX_S1 | open | see the table of GPIOs | ok |
| 20 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 21 | XIN | XIN | XI_M | XI_P1 / XI_P2 | crystal, 15 pF | ok |
| 22 | XOUT | XOUT | XO_M | XO_P1 / XO_P2 | 1 k, then crystal and 15 pF | ok |
| 23 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 24 | SWCLK | SWCLK | SWCLK_M | open | debug socket pin 1 (100 ohm) | ok |
| 25 | SWDIO | SWDIO | SWDIO_M | open | debug socket pin 3 (100 ohm) | ok |
| 26 | RUN | RUN | RUN_M | PRB1_RUN / PRB2_RUN | pulled up inside; a switch to ground | ok |
| 27 | GPIO16 | GPIO16 | MUX_S2 | open | see the table of GPIOs | ok |
| 28 | GPIO17 | GPIO17 | MUX_S3 | open | see the table of GPIOs | ok |
| 29 | GPIO18 | GPIO18 | LED_DATA | open | see the table of GPIOs | ok |
| 30 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 31 | GPIO19 | GPIO19 | ALLOFF_N | open | see the table of GPIOs | ok |
| 32 | GPIO20 | GPIO20 | HOST_PRESENT | open | see the table of GPIOs | ok |
| 33 | GPIO21 | GPIO21 | ADC_MCLK | open | see the table of GPIOs | ok |
| 34 | GPIO22 | GPIO22 | PRB1_RUN | open | see the table of GPIOs | ok |
| 35 | GPIO23 | GPIO23 | PRB2_RUN | open | see the table of GPIOs | ok |
| 36 | GPIO24 | GPIO24 | PRB_BOOT_N | open | see the table of GPIOs | ok |
| 37 | GPIO25 | GPIO25 | ADC_SYNC_N | open | see the table of GPIOs | ok |
| 38 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 39 | DVDD | DVDD | 1V1_M | 1V1_P1 / 1V1_P2 | 1.1 V from the regulator; 100 nF (4.7 uF at pin 23) | ok |
| 40 | GPIO26_ADC0 | GPIO26 | MUX1_OUT | open | see the table of GPIOs | ok |
| 41 | GPIO27_ADC1 | GPIO27 | MUX2_OUT | open | see the table of GPIOs | ok |
| 42 | GPIO28_ADC2 | GPIO28 | DBG_TX | open | see the table of GPIOs | ok |
| 43 | GPIO29_ADC3 | GPIO29 | DBG_RX | open | see the table of GPIOs | ok |
| 44 | ADC_AVDD | ADC_AVDD | 3V3 | 3V3 | 3.3 V, 100 nF | ok |
| 45 | IOVDD | IOVDD | 3V3 | 3V3 | 3.3 V, 100 nF at the pin | ok |
| 46 | VREG_AVDD | VREG_AVDD | AV_M | AV_P1 / AV_P2 | 3.3 V through 33 ohm, 4.7 uF to ground | ok |
| 47 | VREG_PGND | VREG_PGND | GND | GND | ground | ok |
| 48 | VREG_LX | VREG_LX | LX_M | LX_P1 / LX_P2 | 3.3 uH to 1.1 V | ok |
| 49 | VREG_VIN | VREG_VIN | 3V3 | 3V3 | 3.3 V, 4.7 uF at the pin | ok |
| 50 | VREG_FB | VREG_FB | 1V1_M | 1V1_P1 / 1V1_P2 | the 1.1 V at the output capacitor | ok |
| 51 | USB_DM | USB_DM | M_UDM | P1_UDM / P2_UDM | 27 ohm in series | ok |
| 52 | USB_DP | USB_DP | M_UDP | P1_UDP / P2_UDP | 27 ohm in series | ok |
| 53 | USB_OTP_VDD | USB_OTP_VDD | 3V3 | 3V3 | 3.3 V (3.135 V at least), 100 nF | ok |
| 54 | QSPI_IOVDD | QSPI_IOVDD | 3V3 | 3V3 | 3.3 V (RP2354: 2.97 V at least), 100 nF | ok |
| 55 | QSPI_SD3 | QSPI_SD3 | open | open | open (flash inside) | ok |
| 56 | QSPI_SCLK | QSPI_SCLK | open | open | open (flash inside) | ok |
| 57 | QSPI_SD0 | QSPI_SD0 | open | open | open (flash inside) | ok |
| 58 | QSPI_SD2 | QSPI_SD2 | open | open | open (flash inside) | ok |
| 59 | QSPI_SD1 | QSPI_SD1 | open | open | open (flash inside) | ok |
| 60 | QSPI_SS | QSPI_SS | SS_M | SS_P1 / SS_P2 | 1 k to the BOOTSEL switch; nothing else (flash inside) | ok |
| 61 | GND | GND | GND | GND | ground | ok |

What hangs on the non-GPIO pins, against the guide (HW Fig. 3, 6, 8, 10, 11, 14, 15; DS Fig. 22 p. 409):

| Pins | Wanted | U300 (U350, U400 alike but for the names) | Verdict |
|---|---|---|---|
| IOVDD 1, 11, 20, 30, 38, 45; ADC_AVDD 44; USB_OTP_VDD 53; QSPI_IOVDD 54 | 3.3 V, one 100 nF each (the guide lets 53 and 54 share one) | all on 3V3; nine 100 nF C306-C314, each 1.8 mm from its pin, the two for pins 53 and 54 at 2.3 and 3.3 mm (`local.py`) | ok |
| DVDD 6, 23, 39; VREG_FB 50 | the regulator's output; 100 nF at 6 and 39, a second 4.7 uF at pin 23 (DS 6.3.8.1) | one net 1V1_M with L300.1, C302 (4u7, output), C303 at pin 6, C305 at pin 39, C304 4u7 at pin 23 | ok |
| VREG_VIN 49 | 3.3 V with 4.7 uF between pins 49 and 47 | 3V3, C301 4u7 (`C_0402_RPi_wide`) with its pads over pins 49 and 47 | ok |
| VREG_AVDD 46 | 33 ohm from 3.3 V, 4.7 uF to ground | R300 33R, C300 4u7 | ok |
| VREG_LX 48, VREG_PGND 47 | 3.3 uH AOTA-B201610S3R3-101-T to the output; ground | L300.2; GND | ok |
| QSPI_SS 60 | flash inside: only the BOOTSEL circuit, 1 k to a switch to ground (HW 3.1; DS 14.3 p. 1328-1329). No pull-up needed (inside, "Pull-Up" at reset, DS p. 1334) | U300: R304 1k -> SW300 -> GND. Probes: R354/R404 1k -> BAT54C (both anodes) -> PRB_BOOT_N | ok |
| QSPI_SD0-SD3, SCLK 55-59 | open ("minimise the track length", DS 14.3). SD1 low at reset = USB boot loader, pulled down inside | open on all three | ok |
| RUN 26 | pulled up inside (32-86 k); the guide: a switch (through 1 k) to ground | U300: SW301 to ground, C317 100 nF (rise 3 to 9 ms), no resistor. Probes: 10 k up (R361/R411) and U300's open-drain pin | ok |
| XIN 21, XOUT 22 | ABM8-272-T3, 15 pF + 15 pF, 1 k from XOUT (HW Fig. 10) | Y300.1 = XIN with C315 15p; XOUT -> R303 1k -> Y300.3 with C316 15p; Y300.2 and .4 ground | ok |
| USB_DP 52, USB_DM 51 | 27 ohm each, close | R301 (DP), R302 (DM), 3.6 and 3.8 mm from the pins | ok |
| SWCLK 24, SWDIO 25 | to the socket; the specification recommends 100 ohm at a target | U300: R305, R306 100R to J300.1 and J300.3. Probes: open (pulled up inside) | ok |
| pad 61 | ground, with vias | GND, nine vias in the footprint | ok |

**The footprint** `RP2350A_QFN-60_7x7mm_P0.4mm_RPi`: pad 1 at (-3.45, -2.8), 1 to 15 down the left side, 16 to 30 along the bottom left to right, 31 to 45 up the right
side, 46 to 60 along the top right to left: counter-clockwise seen from above, as DS Fig. 2 and the package drawing (Fig. 147, p. 1325). Pitch 0.4, pads 0.7 x 0.23
with their centres 3.45 from the middle (3.10 to 3.80; the package's leads end at 3.5, 0.4 long), pad 61 3.4 x 3.4. The data sheet's own land (Fig. 148, p. 1326) is
0.875 x 0.20 from 3.0 to 3.875: ours is Raspberry Pi's KiCad footprint from the Minimal design, a little shorter inside. JLCPCB's part C41378174 is named RP2354A in
their catalogue (`mfg/release/COST.md`, asked 2026-12-24).

### 2.2 U300's GPIO against what the firmware does with them

Function table: DS table 3, p. 18-19 (read as pictures). Reset state of every GPIO: pull-down (DS table 1674). FT = fault tolerant: 5.5 V with IOVDD at 3.3 V, 3.63 V with IOVDD at 0.

| GPIO | pin | net | firmware (`hal_rp2350.c`) | the pin has it? | level when U300 is in reset | verdict |
|---:|---:|---|---|---|---|---|
| 0, 1 | 2, 3 | I2CA_SDA, I2CA_SCL | `i2c0`, 400 kHz | F3: I2C0 SDA, I2C0 SCL | high by 1 k (3.2 V against the pull-down) | ok |
| 2, 3 | 4, 5 | I2CB_SDA, I2CB_SCL | `i2c1` | F3: I2C1 SDA, I2C1 SCL | high by 1 k | ok |
| 4, 5 | 7, 8 | QW1_SDA_M, QW1_SCL_M | plain pins, bit-banged open drain (the two I2C blocks are taken; these pins would be I2C0 again) | SIO anywhere | by the socket's 4k7 to its switched supply | ok |
| 6, 7 | 9, 10 | QW2_SDA_M, QW2_SCL_M | the same | SIO | the same | ok |
| 8 | 12 | ADC_MISO | `spi1` RX, pulled up | F1: SPI1 RX | low (pull-down), through 100 ohm from each ADC | ok |
| 9 | 13 | ADC_CS1_N | plain output | SIO (F1 would be SPI1 CSn) | low: ADC 1 selected, no clock: harmless | ok |
| 10 | 14 | ADC_SCK | `spi1` SCK, 8 MHz, mode 1 | F1: SPI1 SCK | low | ok |
| 11 | 15 | ADC_MOSI | `spi1` TX | F1: SPI1 TX | low | ok |
| 12 | 16 | ADC_CS2_N | plain output | SIO | low | ok |
| 13 | 17 | ADC_DRDY_N | plain input | SIO | driven by U600 | ok |
| 14-17 | 18, 19, 27, 28 | MUX_S0-S3 | plain outputs, four in a row (`gpio_put_masked`) | SIO | low: channel 0 | ok |
| 18 | 29 | LED_DATA | PIO0, side-set | PIO anywhere | low (finding 4) | ok |
| 19 | 31 | ALLOFF_N | open drain, only ever low | SIO | high by 10 k (finding 3) | ok |
| 20 | 32 | HOST_PRESENT | plain input | SIO | driven by the isolator's PGOOD, which is on 3V3 | ok |
| 21 | 33 | ADC_MCLK | `clock_gpio_init(21, clk_usb, 6)`: 8 MHz | F9: CLOCK GPOUT0 (GPOUT0 is on 13 and 21 only) | low | ok |
| 22, 23 | 34, 35 | PRB1_RUN, PRB2_RUN | open drain | SIO | high by 10 k: 2.64 V at the worst, RUN wants 2.0 V | ok |
| 24 | 36 | PRB_BOOT_N | open drain | SIO | high by 5 k: the diodes are off | ok |
| 25 | 37 | ADC_SYNC_N | plain output | SIO | low: both ADCs held in reset | ok |
| 26, 27 | 40, 41 | MUX1_OUT, MUX2_OUT | `adc_gpio_init`, inputs 0 and 1 | ADC0, ADC1 (QFN-60: ADC on 26-29 only). Not FT: the 74HC4067 in front runs from 3V3, so it cannot pass more | - | ok |
| 28, 29 | 42, 43 | DBG_TX, DBG_RX | not used by the program (the socket is there) | F2: UART0 TX, UART0 RX. Not FT (finding 2) | low | ok |

The build stops if a pin moves off its function: the `_Static_assert` lines at the top of `hal_rp2350.c` (SPI by fours, I2C parity, ADC 26/27, GPOUT0 on 21).
No pin of a controller is driven from another supply while 3.3 V is off: every driver of a controller pin is on 3V3 (hubs, isolator side 2, ADS131M08 DVDD,
74HC4067, expanders, INA226 open drains, SN74LV1T34) except what a person plugs into J300/J301 (FT pins, or 4k7) and the Qwiic sockets (FT pins behind 100 ohm).

### 2.3 A probe's pins against debugprobe

`firmware/.deps/debugprobe/include/board_debug_probe_config.h` (commit 262f962), selected by `RASPBERRYPI_DEBUG_PROBE` in `firmware/boards/benchpower_probe.h`.

| debugprobe | GPIO | pin | net | function there | verdict |
|---|---:|---:|---|---|---|
| `PROBE_PIN_SWCLK` 12 | 12 | 16 | PRBn_SWCLK -> 100R -> socket pin 1 | PIO | ok |
| `PROBE_PIN_SWDI` 13 | 13 | 17 | from U351/U401 Y (SN74LV1T34), whose A is socket pin 3 | PIO | ok |
| `PROBE_PIN_SWDIO` 14 | 14 | 18 | PRBn_SWDIO -> 100R -> socket pin 3 | PIO | ok |
| `PROBE_UART_TX` 4, `uart1` | 4 | 7 | PRBn_TX -> 100R -> UART socket pin 1 | F2: UART1 TX | ok |
| `PROBE_UART_RX` 5, `uart1` | 5 | 8 | from U352/U402 Y, whose A is UART socket pin 3 | F2: UART1 RX | ok |
| five LEDs | 18-22 (the board header) | 29, 31-34 | open | - | ok |

### 2.4 The debug sockets (JST SH 3-pin, SM03B-SRSS-TB, C160403)

Specification p. 1-2: pin 1 = SC, or UART RX **of the target**; pin 2 ground; pin 3 = SD, or UART TX of the target; the cable is straight; 100 ohm at each IC pin.

| Socket | Role | Pin 1 | Pin 3 | Verdict |
|---|---|---|---|---|
| J300 | target: U300's SWD | DBG_SWCLK <- 100R - SWCLK | DBG_SWDIO - 100R - SWDIO | ok |
| J301 | target: U300's UART | DBG_RXJ - 4k7 -> GPIO29 (UART0 RX) | DBG_TXJ <- 4k7 - GPIO28 (UART0 TX) | ok (finding 2) |
| J350, J400 | host: SWD | SWCLK out: GPIO12 - 100R | SWDIO: GPIO14 - 100R, and to the LV1T34 -> GPIO13; 100 k to 3V3 | ok |
| J351, J401 | host: UART | host TX: GPIO4 - 100R (into the target's RX) | host RX: LV1T34 -> GPIO5; 100 k to 3V3 | ok |

- **SN74LV1T34DCKR** (C78541): pins 1 NC, 2 A, 3 GND, 4 Y, 5 VCC (data sheet p. 4 Fig. 5-1): as wired. VCC 3V3. At 3.0 to 3.3 V: VIH 1.39 V, VIL 0.65 V over
  temperature (p. 6, table 6.5; 1.48 V at 3.6 V). A 1.8 V target (1.62 V at least, unloaded but for the 100 k) is read as high: the specification's demand on
  pin 3 of a host (p. 3) is met with 0.2 V. Input 0 to 5.5 V whatever VCC is, 7 V at most (p. 5): a 5 V target and an unpowered unit are both stood. Its output
  goes to the probe's own pin, never to the target. With the target off and its pins fail-safe, R358/R359 (100 k) hold the inputs high: the UART idles, SWDIO reads 1.
- **SRV05-4** (C7420376, Hongjiacheng): I/O on 1, 3, 4, 6, ground 2, rail 5 (data sheet p. 1 diagram): as wired. Pin 5 is left open on purpose: no diode path
  from a socket into 3V3; the clamp then stands at a diode above its own breakdown (6.0 V at least, data sheet p. 2). 1 pF a line.
- **BAT54C** (C37704): 1 and 2 anodes, 3 common cathode (data sheet pinning table): anodes on a probe's BOOT, cathode on PRB_BOOT_N: each probe has its own
  package (D351, D401), so the two QSPI_SS never meet. Low level at QSPI_SS when U300 pulls: 0.05 + 0.32 (the diode's most at 1 mA; 0.24 at 0.1 mA: the data sheet's table of characteristics) + 1 k x 0.1 mA = 0.47 V at the worst, 0.8 V allowed (DS table 1683).
- **SN74AHCT1G125DBVR** (C7484, U301): 1 /OE (ground: on), 2 A, 3 GND, 4 Y, 5 VCC (data sheet p. 3): as wired; VCC 5 V, VIH 2.0 V from a 3.3 V pin.

### 2.5 Supplies by voltage, and their order

| Voltage | Pins (each chip) | Source | DS range (table 1688) |
|---|---|---|---|
| 3.3 V | IOVDD x6, ADC_AVDD, USB_OTP_VDD, QSPI_IOVDD, VREG_VIN | 3V3 rail (3.228 to 3.428 V) | IOVDD 1.62-3.63; QSPI_IOVDD (RP2354) 2.97-3.63; USB_OTP_VDD 3.135-3.63; VREG_VIN 2.7-5.5 |
| 3.3 V filtered | VREG_AVDD | 3V3 through 33 ohm (0.2 mA: 7 mV) | 3.135-3.63 |
| 1.1 V | DVDD x3, VREG_FB | the chip's own regulator, one for each chip (1V1_M, 1V1_P1, 1V1_P2: three separate nets) | 1.05-1.16 |

Order (DS 6.1.8, p. 402): only VREG_VIN and VREG_AVDD must come together, and they are one rail. DVDD rising after ADC_AVDD is "acceptable behaviour". Nothing to sequence.

## 3. Checked and found right

- **Regulator, part by part** (HW 2.1, Fig. 3 and 4; DS 6.3.7-6.3.8, Fig. 22, 26, 27): 3.3 uH AOTA-B201610S3R3-101-T (C42411119, so named in JLCPCB's catalogue);
  CIN 4.7 uF over pins 49/47, COUT 4.7 uF next to it, both in Raspberry Pi's `C_0402_RPi_wide`; the inductor's pad 1 on the output, pad 2 on LX; RFILT/CFILT
  33 ohm / 4.7 uF to the side; VREG_FB on the output net; a second 4.7 uF at pin 23. In the chip's own frame the parts of all three chips sit at the same
  places (`local.py`: L pads at (1.30, -7.20) and (2.70, -7.20), COUT at y = -5.65, CIN at y = -4.61, all on the chip's side, none on the back). The first inner
  layer is cut away under the LX pad and trace (picture `work/big/controller/reg_in1.png`), as DS Fig. 27 asks.
- **Crystal**: ABM8-272-T3 (C20625731, so named by JLCPCB): crystal between pads 1 and 3, pads 2 and 4 the lid (data sheet p. 2, bottom view). KiCad's
  `Crystal_SMD_3225-4Pin` has 1 and 3 on a diagonal; a half turn keeps the diagonal. 15 pF + 15 pF and 1 k on XOUT: HW Fig. 10 exactly.
- **Blank chip**: no image in the flash -> "Prepare for BOOTSEL" -> SD1 low (pulled down inside, the flash die keeps it high-Z) -> USB boot loader (DS p. 340-341,
  14.3). It needs the 12 MHz crystal (DS 5.2.8.1) and nothing else. All three do this by themselves on a new board.
- **A blank or resetting controller does not hold a probe**: its pins 34-36 are 36 k or more to ground against 10 k, 10 k and 5 k to 3V3. It does not reset the
  probes when it restarts or sits in its boot loader. PRB_BOOT_N is U300's GPIO24, not its own QSPI_SS (that goes only to R304 and SW300): the controller's flash
  is not touched by it.
- **USB**: U300 DP(52)-R301-U120.9 (USBDP_DN4), DM(51)-R302-U120.8 (USBDM_DN4); U350 DP-R351-U140.2 (DP_DN1), DM-R352-U140.1; U400 DP-R401-U140.4 (DP_DN2),
  DM-R402-U140.3 (USB2514B pin list in `datasheets/txt/usb2514b.txt` l. 458-465). D+ to D+, nothing else on the six nets. Pull-up and pull-downs are inside the chips.
- **Firmware's board files**: `PICO_RP2350A 1`, 2 MB, W25Q080 stage (the flash die is a W25Q16JV, DS 14.3), crystal start-up multiplier 64 as Pico 2.

## 4. Not checked, and what would

- How JLCPCB's reel of the inductor lies against their drawing (finding 5): their placement preview shows only the drawing. A photograph, or the first board.
- The time from RUN to the boot ROM's reading of QSPI_SS (finding 6): first board, `:PROBe:BOOT 1`.
- The copper of the regulator against Raspberry Pi's KiCad file coordinate by coordinate: I compared the part positions and looked at two pictures; I did not open their file.
- The stepping of the chips JLCPCB holds (the firmware allows A2). Erratum E9 (on A2 chips an enabled input that is held low only by the chip's
  own pull-down drifts up) would matter on no net here: no input relies on the chip's pull-down (in reset the inputs are disabled; the program's inputs are driven or pulled by resistors).
- Whether the series resistors sit "very close to the IC pins" as the connector specification asks (R305/R306, R355-R357): not measured; at these speeds it changes nothing.
- The isolator's PGOOD and the hubs' straps, the I2C buses' loads, the ADCs: other helpers' parts; I followed the controller's pins only to the first part.
