# Electrical review of the first revision, 2026-12-23

By a Claude agent that did not design the board. Every connection below was taken by script from
`hardware/checks/netlist.net` (SHA-256 begins `624f9f913ce6`), which had the same 1041 parts, values and pins as `build/model.json` when the review began.
Ratings are from the PDFs in `datasheets/`; page numbers are printed ones. What is from memory says so.
Data sheets for the MOSFETs, LEDs, relays and inductors arrived during the review and were read too.

No power pin, polarity or address was found wrong. The one fault that could damage the board (finding 1) was being corrected while this was written:
`build/model.json` then had 1 uF for C203, the netlist still 100 nF. The only other difference was J200's footprint, which was not reviewed.

## Findings, worst first

| # | Severity | Refs and nets | In one line |
|---|---|---|---|
| 1 | **damage** (netlist; the model has the cure) | Q201, C203 on `HG_SLOW`, U200, `12V` | With C203 at 100 nF, every switch-on puts 1.1 to 2.3 A through Q201 at 12 V for 10 to 22 ms. Its sheet allows 1.1 A for 10 ms. With 1 uF it is inside: make sure the order has it. |
| 2 | function lost, **I am not sure** | U3100, U3200 (`I2CB_*`), U3300, U3400 (`I2CA_*`), R309 to R312 | With a supply off, its SCL and SDA stand at 3.3 V while its VCC is off; the data sheet allows VCC + 0.3 V. If the pins clamp, both I2C buses sag or stick, and every output is switched through them. |
| 3 | function lost, at times | `PRB_BOOT_N`: R354, R404, U350.60, U400.60, U300.36 | The two probes' boot-select pins are joined through 2 k with no pull-up: a probe that reads its flash can put the other, starting, into BOOTSEL. |
| 4 | margin | `PRB1_RUN`, `PRB2_RUN`: U300.34, .35, U350.26, U400.26 | No pull-up: while the controller is blank or in reset, its pull-down holds the probes' RUN at 1.0 to 2.6 V, neither high nor low. |
| 5 | margin, **I am not sure** | `HGATE`, C203, U200.8, U200.9 | At every power-off C203 holds the gate up while `12V` falls to 9 V: HGATE to OUT reaches 14.1 V typically and 17.5 V at worst; the absolute maximum is 15 V. 1 uF makes it harder on U200 than 100 nF. |
| 6 | margin | the 21 WS2812B on `5V`, R233 | The LEDs' maximum supply is 5.3 V; the rail is 5.21 V, and up to 5.34 V. |
| 7 | margin | R1517, R1522 and their copies; the twenty TPS259474L | 20 V from a board while this unit has no power: the CC resistor takes about 155 mW of its 125 mW, and the fuses are 1 V from their absolute maximum. |
| 8 | margin | C236 to C240, C243, C244, U210 | The 5 V converter has 550 uF at its output; the data sheet's table ends at 220 uF. |
| 9 | note | C201 on `IN_CAP` | The charge-pump capacitor is 100 nF; the rule gives 86 nF for typical MOSFETs and 120 nF for the largest. |
| 10 | note | U350, U400, `bringup/BRINGUP.md` | The probes are wired like the Raspberry Pi Debug Probe, not like "debugprobe on a Pico 2": the ready-made file for the Pico 2 would drive unconnected SWD pins (from memory). |
| 11 | note | `ALLOFF_N`, `PG_3V3` | `PLAN.md` says the 3.3 V power-good holds the expanders' RESET at power-up. In the netlist it does not. |
| 12 | note | `I2CA_*`, `I2CB_*` | 2.2 k is slow for 400 kHz if a bus has over 160 pF (estimate: 150 to 200 pF). |
| 13 | note | U3100 to U3400 | Below 1 V out the inductor limit falls to 5.0 A at 0.8 V; with 1000 uF on a 20 V output the phase margin is about 31 degrees. |

## The findings in full

### 1. The input MOSFET at switch-on

**Evidence.** LM7480-Q1 equation 2 (page 16): inrush = C(bus) x I(HGATE) / C203. I(HGATE) is 39 / 55 / 75 uA. The bus has 8 x 220 uF and 24 x 22 uF, about 2.0 mF with the
ceramics at half. In the netlist C203 is 100 nF (`HG_SLOW` to ground, behind R204), X7R, 0402, at 12 to 25 V, where I estimate 65 to 100 nF.
Typical: 0.55 V/ms, 1.1 A for 22 ms. Worst: 1.15 V/ms, 2.3 A for 10 ms. At the start all 12 V are across Q201 (`12V_MID` to `12V_SW`).
BSC014N04LS rev. 2.7, diagram 3 (page 6), at 12 V: about 1.1 A for 10 ms, 0.5 A for ever. So a typical board is at the edge and a bad one at twice the limit, each time 12 V comes.

**Fix.** The model's 1 uF, 50 V, 0603: 0.11 to 0.25 A, inside the continuous limit. The converters start at about 7.6 V and draw up to 1.5 A (`docs/DESIGN_NUMBERS.md`) with 4 to 5 V across Q201 for about 75 ms.
The diagram allows about 2.6 A at 5.3 V for ever, so that fits too. **Redraw the schematic and export the netlist before ordering**, or the order will have 100 nF.
**Confidence:** high for the arithmetic; that a board fails at the first switch-on with 100 nF, low.

### 2. The TPS55288's bus pins with its VCC off

**Evidence.** SLVSF01B, section 6.1 (page 5) has two rows for the same pins: "VCC, DRL1, SCL, SDA, ...: -0.3 to 6 V" and
"DRL1, SCL, SDA, ILIM, FSW, COMP, FB/INT, MODE, CDC, DITH/SYNC: -0.3 to **VCC + 0.3 V**". The TPS55289's sheet has the same row.
Section 7.3.6: with EN under 0.4 V "all functions are disabled"; the shutdown current is 6.8 uA, so VCC (the internal regulator) is most
likely at 0 V. In the netlist EN is held low by 100 k (R3105, R3205, R3305, R3405), and the firmware leaves it low while a supply is off.
SCL and SDA go straight to the bus: U3100 and U3200 pins 5 and 6 to `I2CB_SCL`/`I2CB_SDA`, U3300 and U3400 to `I2CA_*`, with 2.2 k to 3.3 V.

**What is certain:** in the board's ordinary state the rating as written is exceeded. **What is not:** whether anything happens.

- No diode to VCC inside (the 6 V row suggests it): nothing happens.
- A diode: each bus first charges two 4.7 uF VCC capacitors (C3115 ...) through 2.2 k, some 15 to 20 ms, then idles near VCC + 0.6 V. It may work,
  with the first transfers failing.
- A diode and a VCC that draws over about 1 mA: both buses stay low. The enables of the supplies come from X4 on bus B, so nothing can free them.

**Fix, any one:**
- Before ordering: one TPS55288 with 12 V on VIN, EN at ground and 2.2 k from 3.3 V to SCL. Measure SCL and VCC. If SCL is 3.3 V and VCC is 0 V, close this.
- In the circuit, per supply: two N-MOSFETs (2N7002, already on the BOM), gates at that chip's VCC, drains at the bus, sources at the chip's SCL and SDA.
  They are off while VCC is off. At 5.2 V on the gate the chip sees over 2.5 V, and it needs 1.2 V.
- Holding EN high instead (the output-enable bit is 0 at reset) also works, but breaks the rule that every enable has a pull-down.

**Confidence:** that the rating is exceeded, high. That it stops the buses: about one in seven, a guess.

### 3. The probes' shared boot strap

**Evidence.** The whole net `PRB_BOOT_N` is R354.2, R404.2 and U300.36 (GPIO24). R354.1 is `SS_P1` (U350.60), R404.1 is `SS_P2` (U400.60), both 1 k.
RP2350 data sheet, section 5.2.8 (pages 344 and 345): the bootrom samples CSn shortly after reset with only the internal pull-up, and
"a 4.7 k resistance to ground ... reliably creates a low". The other probe's CSn driver is a low through 2 k. It is low whenever that probe reads its flash.

- *Both start together* (power-up, or `hal_init` releasing both RUN lines): the one that is ahead starts to read its flash while the other samples.
- *One is restarted* by `:PROBe:RESet` while the other runs: the same, by chance.
- *The controller is blank or in reset:* GPIO24's pull-down (36 to 113 k) works against the two pull-ups (32 to 86 k each): 1.5 V at worst, 2.2 V typically.
  A high needs 2.0 V.

The probe then appears as a USB drive and not as a probe, until it is restarted.

**Fix.** One BAT54C (already on the BOM): its anodes at R354.2 and R404.2, its cathode at `PRB_BOOT_N`; and 10 k from `PRB_BOOT_N` to 3.3 V.
The low is then about 0.5 V, under the 0.8 V needed.

**Confidence:** the coupling, certain. How often it happens depends on timing that I cannot compute.

### 4. The probes' RUN lines float at half level

**Evidence.** `PRB1_RUN` is only U300.34 and U350.26; `PRB2_RUN` only U300.35 and U400.26. RUN has an internal pull-up; the controller's GPIO22 and 23 have
their pull-down on after reset. RP2350 table 1683: 32 to 86 k against 36 to 113 k gives 0.97 to 2.57 V, 1.65 V typically. Low is under 0.8 V, high over 2.0 V.
So the probes' state is undefined until the controller's firmware runs, and a controller restart or update may reset a probe that is in use.

**Fix.** 10 k from each to 3.3 V: at least 2.6 V. The firmware drives these lines low or not at all, so it does not change.
**Confidence:** high.

### 5. The gate capacitor at power-off

**Evidence.** LM7480-Q1: HGATE to OUT is 10 / 11.1 / 14.5 V when on, 15 V absolute maximum (section 7.1). C203 goes from the gate, through R204, to **ground**. When the 12 V input is removed,
`12V_IN` and `12V` fall together, and U200 holds HGATE on until its enable falls, at 9.0 V in (R202 and its 10 k). C203 keeps the gate where it was, so HGATE to OUT rises by the 3 V that OUT has lost.
Its driver only sources current there; the sheet names no clamp. TI's own figure 9-3 has the same capacitor to ground, but 10 nF, a tenth of the charge-pump capacitor. Here it is ten times that capacitor.
If the pin discharges into CAP, CAP to VS also passes its 15 V. Q201 itself allows 20 V.

**Fix.** A 12 V Zener diode, anode at `12V_SW` and cathode at `HGATE`. The driver gives 75 uA at most, so the Zener costs nothing when on, and it takes C203's charge through R204.
**Confidence:** high that the rating is passed on paper; low that it does harm.

### 6. The LEDs' supply

**Evidence.** WS2812B-2020-V6, "Maximum Rated Values" (page 3): supply +3.3 to +5.3 V. All 21 have VDD on `5V`, which R233 and R234 (76k8 over 10 k, 0.6 V) set to 5.21 V, 5.34 V at most by `docs/DESIGN_NUMBERS.md`.

**Fix.** 75 k for R233: 5.10 V, 5.23 V at most. A USB-C port at 3 A then gets 4.80 V at worst; USB-C asks 4.75 V. **Confidence:** high; the LEDs would most likely live anyway.

### 7. 20 V from a board while the unit has no 12 V

**Evidence.** `PLAN.md` section 4 works these out with the unit on. Off:

- *CC wire:* R1517 (2.2 k, 0805, 125 mW) leads to D530, whose pin 5 is the 3.3 V rail, now near 0 V. The clamp is at 1 to 1.7 V, not 4 V:
  8.4 mA and 152 to 164 mW. The same holds for all eight CC wires.
- *VBUS or a 12 V jack:* TPS25947 section 6.1: the output may be at most the smaller of 28 V and VIN + 21 V. With VIN at 0 that is 21 V. The clamp there (SMF20A) starts at 22.2 V.

**Fix.** 1206 for the CC resistors, or accept it and say so in `PLAN.md`. For the fuses, say "20 V, not more, with the unit off".
**Confidence:** high.

### 8. The 5 V converter's output capacitance

**Evidence.** TPS56A37 table 7-2 (page 16), 5 V: 22 uF x 1 to x 10. The board has 5 x 22 uF on `5V_L`, then R235 (5 mohm), then C243 and C244, 220 uF each.
Note 3 there allows more "by careful tuning the feedforward compensation". The electrolytics' own resistance and the shunt separate them from the loop, so I expect it to be stable.
**Fix.** None now. On the first board, look at 5 V while a port with a load switches. If it rings, leave out C243 or C244.
**Confidence:** that it exceeds the table, high; that it is a problem, low.

### 9. The charge pump's capacitor

LM7480-Q1 section 10.2.3.2 (page 23): at least 0.1 uF, and at least 10 x (Ciss of Q1 + Ciss of Q2). BSC014N04LS table 5: 4.3 nF typical, 6.02 nF at most. C201 is 100 nF, a little less at 13 V.
**Fix.** 220 nF, 50 V, 0402, already on the BOM; with finding 5 open, more here helps there too. **Confidence:** high; I expect 100 nF to work.

### 10. Which debugprobe

The netlist has SWCLK on GPIO12, SWDIO in on 13 (through U351, U401), SWDIO out on 14, UART TX on 4 and RX on 5.
**From memory**, that is the Raspberry Pi Debug Probe's own pin list; the builds for a Pico and a Pico 2 use SWCLK on 2 and SWDIO on 3, with the UART on 4 and 5.
So the released Pico 2 file would give a working UART and a dead SWD, and the released Debug Probe file is for the RP2040. A build for the RP2350 with the Debug Probe's pins is needed.
`bringup/BRINGUP.md` says only "load Raspberry Pi's debugprobe". **Fix.** Build it before the boards arrive, and name the file there.

### 11. What holds the expanders in reset

`ALLOFF_N` is C318, R313 (10 k), SW302, U201.3, U230.3, U300.31 and the five expanders' RESET. `PG_3V3` is U220.7, R264, R198, R199, U120.26 and U140.26.
They do not meet. The expanders have their own power-on reset, all lines are inputs after it, and every enable has its resistor, so I see no fault.
**Fix.** Correct `PLAN.md` section 3, item 2.

### 12. I2C rise time

2.2 k and 150 to 200 pF (my estimate for about 15 chips and long tracks) give 280 to 373 ns. Fast mode allows 300 ns. **Fix.** If a scope shows over 300 ns, run at 200 kHz, or fit 1.5 k (2.2 mA, within the 3 mA limit).

### 13. The supplies at their corners

SLVSF01B equation 5: the average inductor limit is min(1, 0.6 x VOUT) x 330000 / 31.6 k: 10.4 A from 1.7 V up, 6.3 A at 1 V, 5.0 A at 0.8 V. So 5 A at 0.8 V is right at the limit.
The loop with the board's own capacitors has about 77 degrees at 20 V, 3 A, 10.8 V in; a board that brings 1000 uF lowers it to about 31.

## The three most likely reasons it would not work at first

1. **USB at 480 Mbit/s through the isolator and hubs.** Everything the PC sees passes U100, U120 and one more hub. *For a fault:* no way round it; the isolator's crystal must start in 0.3 ms;
   two hubs' worth of timing is used up in U100. *Against:* every pin, polarity, strap, filter capacitor and crystal checks; reset follows the 3.3 V power-good, as Microchip asks.
   J300 (SWD) and J301 (UART) reach the controller without USB.
2. **The I2C buses held by a supply that is off** (finding 2). *For:* the rating as written, and both buses are affected. *Against:* the other row allows 6 V. *How to see it:* SCL and SDA under 3 V with nothing running.
3. **The 12 V side does not come up** (findings 1, 5, 9). *For:* everything passes Q201, which works hard at each switch-on, and the netlist has the smaller capacitor; a bench supply set too low makes it start over and over.
   *Against:* pins, dividers and body diodes are right, and with 1 uF the inrush is under 0.3 A. *How to see it:* `12V` should rise smoothly, over about a quarter of a second with 1 uF.

## Checked and found right

1. **Power pins.** ADuM3165, USB2514B, RP2354A (all 60 pins of all three against figure 2), TPS259474L, INA226, TS5USBC402, TPS55288, TPS56A37, TPS62933P, LM74800, TCA6416A, TCA9539, ADS131M08, 74HC4067, TPS2553, SN74AHCT1G125, SN74LV1T34:
   supplies, grounds, pads, straps, resets and the decoupling that the sheets ask for. LM74800's pad is open, as its sheet demands. Open hub pins PRTPWR and OCS have internal resistors. No net has only one pin. Capacitor voltage ratings suit their nets.
   The four USB-A cells, four USB-C cells, eight 12 V cells and four supplies are the same within each kind, but for addresses and the supplies' bus.
2. **USB pairs.** D+ stays D+ from J100 to every connector and to each RP2354A. No pair is exchanged on the way. The data switch exchanges only when `SWAPn` is high; the default is not exchanged, and off (`DATA_OFFn` high).
   The isolator's upstream side and its crystal are on the PC's side. It has no speed straps. The tree has four hubs of the five allowed.
3. **Power cells.** Off with every line floating (100 k down; the expanders' lines are inputs at reset). The alarm pulls the enable under its falling threshold. Limits by 3334/R: 2.22 A (1k5), 3.58 A (931R), 3.95 A (845R), 5.52 A (604R).
   ITIMER about 1.9 ms, dVdt about 0.43 V/ms. Over-voltage lock-out 5.69 V. INA226: IN+ at the source, IN- and VBUS at the load, 40 V rating.
4. **TPS55288.** Every pin against table 5-1 and figure 8-1. The buck pair is outside, the boost pair inside. Current sense the right way round. 400 kHz. MODE gives 0x74 and 0x75, one of each on a bus. Inductor peak about 7.3 A at 20 V 3 A and 6 A average at 12 V 5 A, from 10.8 V; the part saturates at 15 A.
5. **Input stage.** Q200's body diode points from input to `12V_MID`, so Q200 blocks reverse polarity; Q201 cuts off. On at 9.8 V, off at 9.0 V and over 15.4 V.
6. **Converters.** 5.21 V and 3.33 V by their dividers. Mode, soft start, enable, boot capacitor and inductor fit. For the 5 V output see findings 6 and 8.
7. **Analogue and I2C.** ADS131M08: -35 V gives -1.18 V at the pin (allowed: -1.3 V); 8 MHz clock; 100 nF at the reference; DOUT is open with CS high, so the two may share it. CC pull-ups with the 2.2 k: 36.2 k, 11.97 k, 4.72 k (Type-C at 3.3 V, from memory: 36 k +-20 %, 12 k and 4.7 k +-5 %).
   Relay LEDs get about 5.4 mA: the GAQY212GS closes at 2.0 mA at most, its maker recommends 5 mA or more. The WS2812B pins are right, and 5 V data meets their 2.9 V. No two parts share an address: bus A has 0x20, 0x21, 0x40 to 0x4a, 0x74, 0x75, 0x76; bus B 0x20, 0x21, 0x40 to 0x4a, 0x74, 0x75. All agree with `firmware/src/board_tables.c`. 3.3 V is enough for the TPS55288 (1.2 V).
8. **RP2354A blocks.** Regulator, 33 ohm and 4.7 uF at VREG_AVDD, 12 MHz crystal with 15 pF and 1 k, 27 ohm in USB, 1 k at boot select, no external pull-up there (right for the RP2354). The SWD and UART sockets follow Raspberry Pi's connector standard, as a host for the probes and as a target for the controller.
9. **States.** *PC away, 12 V on:* the isolator's bench side only. *PC on, no 12 V:* its PC side only; `HOST_PRESENT` stays low. *20 V, unit on:* VBUS, jacks, D+/D-, CC, inputs and contacts are inside their ratings; behind the data switch up to 9.6 V may pass for under 1 us (its sheet, page 6).
   A supply's jack at 20 V does not reach the 12 V bus. The Qwiic and debug sockets do not stand 20 V, and nobody claims it. *Controller restart:* the expanders keep their outputs; `ALLOFF_N` stays at 2.58 V or more against the 2.31 V needed.

## Not checked

- The sheets of the crystals, the 3.3 V inductor and the sockets are pictures; I used the sellers' listings (24 MHz crystal: 10 pF load, 50 ohm; inductor: 2.5 A saturation against a 1.9 A peak).
- J200's new footprint and its polarity, changed in the model during the review. Reversed 12 V would be blocked by Q200.
- The layout: pair impedance and length, Kelvin connections, heat, the TPS55288's switching loops. The router was still running.
- The sheets of the clamps, shunts, electrolytics and small diodes, which arrived last: only the breakdown of the SMF20A and the threshold of the 2N7002 were looked up.
- Footprints against the parts, beyond `docs/LAND_CHECKS.md`.
- The PC's side of USB timing, and whether 480 Mbit/s survives the whole chain: only a board shows that.
