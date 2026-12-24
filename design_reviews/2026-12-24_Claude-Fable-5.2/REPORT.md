# BenchPower rev A: second review, of the concept and from top to bottom

Claude Fable 5.2, 2026-12-24, commit `c70f50c`. How this run was made, and how independent it is and is not, is in [`RUN.md`](RUN.md).
Eight helpers each took one part of the board; their reports, with every pin table, are in `work/<name>/REPORT.md`, and I checked each
finding below against its source before writing it down.

## 1. Verdict

**Order it.** The gerbers and the placement file of 03:35 stand as they are. Before the upload: one resistor's value in the BOM (F6, a part
already on the board), and three lines more in the remark to the assembler (F1). Everything else found is firmware, a sentence in the manual
or a measurement on the first board, and none of it waits for the order.

**No blocker and no major finding,** by me or by any of the eight helpers: every pin of every chip is on the net its data sheet asks for, every
connector and polarised part is the right way round on the placed board, D+ reaches D+ on all 31 links of the USB tree, and all 80 enable lines
are held off by resistors with no firmware.

**The three findings that matter most:**
1. **F1.** JLCPCB has no drawing for the eight data switches (0.4 mm, 12 balls), so their rotation cannot be checked before their preview. Turned, every port's data is dead and its power still works.
2. **F2.** A fuse switched straight onto a heavy load overheats while it ramps and latches off: certain by TI's own method at 20 V and 3 A, at the edge at 12 V and 3 A of plain resistance. The intended use (port on, then raise the supply) avoids it; the manual does not say so.
3. **F3.** Below about 0.6 A, and below 2 V, a supply's own current limit is good to about +-0.2 A, not to the 0.05 A the manual promises. The monitor's trip beside it is exact.

**The likeliest causes of a dead board, and what catches each:** (a) a solder fault on the shared trunk (3.3 V converter, isolator, hub 0, controller: 160 of the 1080 parts): bring-up steps 1 to 3 with a meter and a supply limited to 1.5 A, and the SWD socket J300 loads the controller without USB; (b) a short on the 12 V bus, which nothing limits: the same ohmmeter and the same 1.5 A; (c) the isolator's crystal or its power-good not coming up, so that no hub appears: HOST_PRESENT with a meter (section 7); (d) F1.

## 2. Findings

| Id | Severity | Confidence | Question | Title | Fix |
|---|---|---|---|---|---|
| F1 | minor | verified | E1, E2 | The eight TS5USBC402 cannot be checked before the order; the coils' dots rest on one reading | Three lines in the order's remark; look at them first in JLCPCB's preview |
| F2 | minor | likely (20 V), suspected (12 V) | B1 | A fuse overheats and latches when switched straight onto a heavy load | Manual; two bring-up steps; firmware may refuse or ramp |
| F3 | minor | likely | B2 | A supply's own current limit is coarse at low settings and unspecified under 2 V | Measure on the first board; manual; firmware may trim by the monitor |
| F4 | minor | verified | A6 | A locked port may be given 5.4 V, inside the lock's hysteresis and 10 mV under its lowest trip | Firmware: 5.25 V |
| F5 | minor | verified | A2 | The 5 V converter may limit at 10.9 A, before its monitor's 11 A trip switches everything off | Firmware: trip at 10 A |
| F6 | minor | verified | A5 | With the controller in reset the all-off wire stands at 0.78 of the supply; the expanders ask 0.7 | R313 10 k becomes 3.4 k (value only) |
| F7 | minor | verified | C2 | The controller's low level on I2C is not guaranteed under the TPS55288's 0.4 V | Firmware: 12 mA pads on four pins |
| F8 | minor | verified | F1 | `:HUB:RESet` can switch off a port for good if a board holds D+ and D- high | Firmware: open the data switches round the reset |
| F9 | minor | verified | G1, F2 | Nothing watches a PC that hangs or sleeps with its 5 V still on the cable | Firmware: a timer the PC must feed |
| F10 | minor | verified | F1 | `*TST?` may fail the 5 V rail of a board that is within tolerance | Firmware: 4.7 V, or the rail's real value as reference |
| F11 | minor | verified | B6 | A probe's pins stay at 3.3 V on a board that the unit has switched off | Driver: hold the probe in reset meanwhile; manual |
| F12 | minor | verified | B1 | Every monitor reads its own bleeder: 1 to 5 mA with nothing connected | Firmware subtracts V / 4.7 k, or the manual says so |
| F13 | minor | verified | G3 | A wrong capacitor on the isolator's regulator pin is noticed by no check | A rule in `firmware/emu/rules.py`, with its planted fault |
| F14 | note | verified | A1 | The input fuse carries 80 % of its rating at the full 20 A | None now; the 30 A part of the series if it runs hot in the hour's test |
| F15 | note | verified | C3 | Two of `gen/design.py`'s checks understate: inrush with the ceramics at half value, the supplies' crossover from the buck's figure | Correct the two lines |
| F16 | note | likely | A4 | The isolator's crystal runs about 25 to 150 ppm fast: its sheet's own recipe | Measure 24 MHz on the first board |
| F17 | note | verified | D2 | 12 V for outputs 1 to 8 passes one 9.5 mm corridor of the thin plane | None: 0.15 W there at 20 A; add the case to `docs/COPPER.md` |
| F18 | note | verified | G1 | One way in: with the isolator or hub 0 dead, no command reaches a good board | Firmware: the same commands on the debug UART (J301) |

Further notes of the helpers, one line each, are at the end of section 3.

## 3. Each finding in full

### F1. minor, verified: the eight TS5USBC402 cannot be checked before the order

- **Place:** U1102, U1202, U1302, U1402, U1503, U1603, U1703, U1803 (C2872261); `mfg/release/FOOTPRINT_CHECK.txt` line 146, `PLACEMENT_CHECKS.txt` line 78. Also L300, L350, L400 (C42411119), `mfg/jlc_rotation.py` line 172.
- **Evidence:** JLCPCB has no land drawing for C2872261, so the placement file's rotation is KiCad's own and nothing compares it. The footprint itself equals TI's drawing (SCDS375A pages 3 and 23: "top view", A1 top left), and the routed pads carry the right nets (`work/usb/REPORT.md` table 2.4, `work/placed/REPORT.md` F1). The three regulator coils have a polarity dot; the placement file turns them 180 degrees because JLCPCB draws the dot at their pad 2. One helper worked L300 through and it lands on the silkscreen dot (`work/controller/REPORT.md`); another, reading pad numbers only, took the same 180 degrees for a harmless oddity. Both rest on JLCPCB's drawing being how their reel lies.
- **What it costs if wrong:** switches turned: no data on any port, power unharmed; a rework of eight 12-ball parts on each board. Coils turned: more ripple on a core supply, not a dead chip.
- **Smallest fix:** add to the assembly remark in `mfg/make_release.py` (`FABRICATION_NOTES.txt`): "U1102 U1202 U1302 U1402 U1503 U1603 U1703 U1803 (TS5USBC402YFPR): ball A1 at the silkscreen dot. L300 L350 L400 (AOTA-B201610S3R3): the part's white dot at the silkscreen dot. Please X-ray the eight DSBGA." And in the preview look at these eleven first.
- **Also:** the solder-mask web between the balls is 0.09 mm (pad 0.23, margin 0.04, as TI draws it). If JLCPCB opens it, D+ and D- (A2, A3) share one opening. Their production file shows it.

### F2. minor, likely at 20 V and suspected at 12 V: a fuse overheats when switched straight onto a heavy load

- **Place:** all twenty TPS259474L; C(dVdt) 4.7 nF. Worst at U1501, U1601, U1701, U1801 (a supply onto a USB-C port).
- **Evidence:** the output ramps at 0.43 V/ms (SLVSFC9C equation 4; 0.16 to 0.74 with the pin's current), so 12 V takes 28 ms and 20 V 47 ms, and the fuse is a linear regulator meanwhile. TI's method (section 8.2.2.3, figure 8-3): the time to thermal shutdown at the average power must exceed the ramp. I read the figure myself: 6 W about 400 ms, 8 W about 30 ms, 10 W 6.5 ms, 20 W 1 ms. A resistance R gives V squared / 6R on average: **20 V onto 6.7 ohm is 10 W for 47 ms against 6.5 ms allowed.** 12 V onto 4 ohm is 6 W for 28 to 77 ms against 400: it passes on average, and with the 9 W in the middle of the ramp a helper's estimate puts the junction at the edge (`work/power-cell/inrush_heat.py`). An electronic load set to 3 A before switch-on is worse: 20 W.
- **Why it is minor:** the variant latches off and nothing is harmed; boards with converters draw little until their voltage is there; 1000 uF alone is fine at 12 V. And 4.7 nF is the right middle: a faster ramp would trip on the capacitors every board has.
- **Smallest fix:** `docs/COMMANDS.md`: a port that is to carry more than about 9 V is switched on with its supply low and the supply is raised afterwards; an output is not switched onto amperes of plain resistance. Two steps in `bringup/steps.py`: OUT1 on into 4 ohm, and USB5 from SUP1 at 20 V into 6.8 ohm, to know where the edge is. The firmware could do the first by itself.

### F3. minor, likely: a supply's own current limit is coarse at low settings

- **Place:** U3100 to U3400, R3106 (10 mohm); `docs/COMMANDS.md` line 93 ("0.05 to 5, in steps of 0.05 ... it holds the current there"); `README.md` ("0.8 to 20 V, 5 A from 1.1 V up").
- **Evidence:** SLVSF01B section 6.5, read by me: the limit's voltage is 50 mV +-2 and 30 mV +-2, given only for 2 to 21 V at the output and for nothing under 30 mV. Two millivolts across 10 mohm are 0.2 A. At the default of 0.5 A the converter may hold anywhere from about 0.3 to 0.7 A (an estimate: the table stops at 3 A), and at 0.05 A a part with its offset the wrong way may not let the output rise at all.
- **What still holds:** the INA226 on the same output measures to 0.25 mA a step and trips the converter's enable at the limit that was set.
- **Smallest fix:** measure on the first board (each supply at 0.1, 0.25, 0.5 and 1 A into a short, at 1.5 V and at 5 V). Then either the manual says what was found, or the firmware trims each converter's limit against its monitor.

### F4. minor, verified: a locked port may sit inside the lock's hysteresis

- **Place:** `firmware/src/outlet.c` line 32 (`LOCKED_VOLTS` 5.4); R1505/R1506 and their like (37.4 k over 10 k).
- **Evidence:** OVLO rises at 1.183 / 1.20 / 1.223 V and falls at 1.076 / 1.09 / 1.116 V (SLVSFC9C 6.5): off above 5.52 to 5.89 V, on again only below 5.02 to 5.37 V. A locked port on a supply at 5.4 V that once overshoots stays off until the supply is taken down; and 5.4 V plus the converter's 2 % is 5.51 V, 10 mV under the lowest trip. Found by two helpers independently.
- **Smallest fix:** `LOCKED_VOLTS` 5.25 V; and "enable high, input there, output at 0 V, no alarm" reported as the lock, which off and on clears.

### F5. minor, verified: the 5 V converter may limit before its monitor trips

- **Place:** `firmware/src/outlet.c` line 29 (`RAIL_TRIP` 11.0), `gen/design.py` line 55.
- **Evidence:** TPS56A37's valley limit is 10 / 12 / 13.8 A (SLVSHC9 page 5, read by me); with 1.78 A of ripple it limits at 10.9 A of output at the least. Then the rail hiccups, 49 ms off at a time, where the design means "everything off, latched". At the other end a part at 13.8 A puts 14 to 15 A into a coil that every piece holds to 12.8 A (16 typical): `design.py` compares the coil with the trip only.
- **Smallest fix:** 10 A in both places. The budget shares out 8 A, so nothing is lost.

### F6. minor, verified: the all-off wire's level while the controller is in reset

- **Place:** R313 (10 k, 3V3 to ALLOFF_N), U300 pin 31 (GPIO 19), RESET of U500 to U504.
- **Evidence:** in reset, in the boot ROM and blank, an RP2350 pad has its pull-down on: 36 to 113 k at 3.3 V (data sheet, pad table on printed page 1336, read by me). Against 10 k that is 0.78 of the supply at the worst, 2.58 V; the expanders read high above 0.7 of it, 2.31 V. In specification by 0.27 V, on a wire that crosses the board; a typical pad gives 0.87. When the program runs it takes the pull-down off.
- **It errs to "off":** a reset of the expanders drops the outputs, which in this state (a firmware update with the outputs held) is the nuisance, not a danger.
- **Smallest fix:** R313 = 3.4 k, a value the board already has: 0.91 of the supply at the worst. The INA226's alert and the pad sink 1 mA, of 3 and 4 allowed. No routing changes.

### F7. minor, verified: the low level on the I2C buses

- **Place:** `firmware/src/hal_rp2350.c`, `hal_init`; GPIO 0 to 3; U3100 to U3400 behind their pass transistors.
- **Evidence:** TPS55288 reads a low only under 0.4 V (SLVSF01B 6.5, "I2C input low threshold", 0.4 V minimum). The controller's pads are guaranteed to 0.5 V at their set strength, 4 mA by default, and sink 3.0 to 3.3 mA through the 1 k pull-ups: 0.41 V by proportion. Real pads are far better; the table does not say so.
- **Smallest fix:** `gpio_set_drive_strength(pin, GPIO_DRIVE_STRENGTH_12MA)` on the four pins.

### F8. minor, verified: a hub's reset with a board plugged in

- **Place:** `firmware/src/board.c` lines 107 to 114 (`hub_restart`); U160, U180.
- **Evidence:** USB2514B, strap options (table 3-2): with CFG_SEL = 00 a port whose D+ and D- are both high when RESET_N rises is disabled until the next reset. At power-up the data switches are open, so no board can do it then. `:HUB:RESet` lets the reset go with the switches as they are.
- **Smallest fix:** open that hub's four switches, release the reset, close them 1 ms later.

### F9. minor, verified: nobody watches the PC

- **Place:** `docs/COMMANDS.md` line 202; `firmware/src/outlet.c`.
- **Evidence:** `:HOST:LOST DROP` acts when the PC's 5 V has been gone for 5 s (the isolator's power-good). A PC that hangs, or an agent whose session ends, leaves 5 V on the cable and the outputs on for ever, with the fuses, the limits and the thermistors as the only watch.
- **Smallest fix:** `:HOST:WATCH seconds`: no command in that time, everything off, said as `HOST`. For a bench that runs with nobody in the room this is the one feature I would add before using it so.

### F10. minor, verified: the self-test's window for the 5 V rail

- **Place:** `firmware/src/analog.c` line 10, `firmware/src/board.c` line 149.
- **Evidence:** the controller's converter measures against the 3.3 V rail, which is 3.328 V nominal and up to 3.43 V, and the code takes it as 3.300. A rail of 5.03 V with the reference at its top reads 4.84 V, and with the divider's 1 % 4.79 V, under the 4.9 V that `*TST?` accepts.
- **Smallest fix:** accept 4.7 to 5.5 V, or scale by 3.328.

### F11. minor, verified: a probe on a board that is off

- **Place:** J350, J351, J400, J401; R35x/R40x (100 ohm).
- **Evidence:** the probe's SWCLK, SWDIO and TX are at 3.3 V behind 100 ohm whatever the target's outlet does: 13 to 27 mA a pin into the protection diodes of a target without fail-safe pins. Raspberry Pi's own probe does the same.
- **Smallest fix:** in the driver, hold `PRBn_RUN` low while the target's outlet is off; a sentence in the manual.

### F12. minor, verified: the bleeders are measured

- **Place:** R1106, R1512, R2104, R3107 and their like (4.7 k), behind each shunt.
- **Evidence:** 1.1 mA at 5 V, 2.6 mA at 12 V, 4.3 mA at 20 V flow through the shunt into the bleeder. A reader of a board's sleep current sees them.
- **Smallest fix:** subtract V / 4700 in `monitor.c`, or say it.

### F13. minor, verified: a planted fault that nothing notices

- **Evidence:** six faults of my own, each planted in a copy of the model (section 4, G3). Five stop the build at the schematic stage, because the drawing is written apart from the model and KiCad's netlist of it must equal the model. The sixth, 1 uF where the ADuM3165 requires 0.1 uF on VDD1 ("more than 0.1 uF can disrupt" the regulator, its data sheet says), passes every stage and `firmware/emu/rules.py`.
- **Smallest fix:** a rule: the isolator's VDD pin that is not tied to a rail carries 100 nF and nothing else; with its planted fault.

### F14 to F18, notes

- **F14. The input fuse.** F200, 25 A slow, at 20 A full load and 21 A trip: 80 to 84 %. Its table holds 100 % for four hours at 25 C. Left as it is; if the hour of everything in the bring-up finds it hot, the 30 A part of the series fits the pads.
- **F15. Two checks in `gen/design.py`.** Lines 199 to 205 take the ceramics at half value, but at the start of the ramp, where the MOSFET is stressed, they are whole: 0.224 A, 53 % of the 0.42 A the MOSFET bears for ever at 13.2 V, against the script's own limit of 50 %. I add that C203 (1 uF, 50 V, 0603) loses value as the gate rises, which makes the current larger late in the ramp, where the voltage across the MOSFET is small. The real margin is about 2. Line 170's "crosses at 264 Hz" is the buck's figure; in boost at 20 V it is about 150 Hz, under the 169 Hz zero.
- **F16. The isolator's crystal.** Y100 is cut for 10 pF and sees 6 to 8 pF (8.2 pF a side and the pins). By a helper's estimate, and mine (motional 4 fF, 1.2 pF shunt: +80 ppm), it runs 25 to 150 ppm fast. The ADuM3165's sheet asks for exactly this, a 10 pF crystal with loads under 10 pF, so that the oscillator starts in 0.3 ms; USB allows 500 ppm. One measurement on the first board; 10 pF capacitors on the same pads if it is over 150.
- **F17. The 12 V corridor.** Between the 3.3 V region's corner at (119.2, 37.2) and the input's via field at x = 128.8 the inner 12 V plane is 9.5 mm wide. A helper's solution of the sheet: at 20 A (the input's trip; the budget allows 8 A) 3.2 to 4.2 A/mm at the corner, 0.15 W in the corridor, 80 mV to OUT1. Harmless.
- **F18. One way in.** See section 4, G1.

**The helpers' other notes,** none of which changes anything: BSC014N04LS's source lead is one fused strip on three small pads, 1.3 mm2 of joint at 20 A (`placed` N1); the USB-C shell's front slots are KiCad's 1.2 mm where the maker draws 1.4 for a 1.1 mm leg, the stock pattern that JLCPCB assembles daily (`placed` N2); 12 mm barrel plugs leave 1.5 mm between neighbours (N3); the polarity of the jacks is said on the back only (N5); the BOM's footprint column says the plain 0402 for six wide ones (N7); the TPS55288's ISN is tapped at a via that also carries a port's current, 0.7 % early (`layout` L2); C205 stands 0.8 mm from Q201 (`layout` N8); 20 V from outside on a USB-C port of a unit that is off is 1 V under the fuse's absolute limit (`power-cell` F4); the supplies' coil sees 11.7 to 13.6 A in an overload against 10.4 A that every piece holds (`supply` F4); RESET_N of hubs A and C is low at power-up through 47 k only, in specification by 0.1 V at the worst (`usb` F6); the LEDs' bit is exactly the 1.25 us of their sheet (`io` N9); `gen/lib.py` lists 3.0 V where the RP2350 asks 3.135 V, and the rail's least is 3.21 V (`controller` 8).

## 4. Section 7 answered by number

**A1. The 12 V input.** Right. LM74800 against its figure 10-1: both MOSFETs' drains joined, sources outwards, pad 13 open as the sheet demands, thresholds 9.82 V on, 9.03 V off, cut-off 15.39 V (14.67 to 16.13). Reversed: blocked, and the enable pin may follow the input below ground (absolute maximum table, "V(A) at or below 0"). Live plug-in, 15 V, 24 V: `work/input-rails/REPORT.md` 2.7. Inrush: 0.14 A typical, 0.22 A at most into 2.7 mF (F15). **A case nobody had written down, which holds:** when the input dips or its cut-off releases, the MOSFET ramps the bus again at 55 V/s; could it ramp into outputs that are on? No: its gate starts from the bus's own voltage and needs 20 to 50 ms to rise by its threshold, and in that time any load over about 0.7 A has emptied the bus, the 3.3 V converter has stopped at 7.7 V (7.2 at the least) and the expanders have reset. What it can ramp into is 0.9 A with at most 8 V across it, where its sheet allows 1.07 A for ever (`work/states.md`). A short of the bus itself is limited by nothing but the fuse: the bring-up's ohmmeter and 1.5 A are the protection, for every new board.

**A2. The rails.** Right, with F5. Both converters' pins and straps against their tables (`work/input-rails/REPORT.md` 2.3, 2.4; I read the TPS62933P's pin table and enable thresholds myself). Either may start first (7.64 and 7.86 V). 3.3 V is 3.21 to 3.45 V over temperature, under the isolator's 3.5 V. Load 1.39 A of 3 A. Not checked: loop stability with the real capacitors (two step tests are in the bring-up).

**A3. The controller.** Right. All 60 pins and the pad of all three against the data sheet's figure: 0 of 183 differ; the regulator is Raspberry Pi's circuit and layout, coil dot at 1V1; crystal with 15 pF and 1 k; a blank chip enters the ROM's boot loader by itself, through isolator and hub. The probes have no button: the controller puts them in the boot loader (`:PROBe:BOOT`), so the controller is loaded first.

**A4. The hubs and the isolator.** Right, with F8 and F16. ADuM3165: 20 pins, 0.1 uF alone on VDD1, VBUS2 = VDD2 = 3.3 V, crystal on the PC's side, PGOOD to hub 0's VBUS_DET. USB2514B: 36 pins on four hubs, CFG_SEL = 00 (self-powered, straps on: I read table 5-1), the over-current pins have their own pull-ups, the filter pins 0.1 uF, RBIAS 12 k. Reset: the 3.3 V converter's power-good, low until 90 %.

**A5. "Off" with no firmware.** Right, with F6. `work/enables.py` walks all 80 expander lines: every enable has 10 k in series and 100 k to ground at the part; the eight data switches are off by 100 k to 3.3 V; the unlock transistors' gates have 100 k to ground. In reset an enable node is at most 0.11 V against the fuse's 1.076 V. 3.3 V up and 5 V down: the fuses have no input; the LED buffer's input floats, cosmetic.

**A6. The interlock.** Right, with F4. Trip 5.52 to 5.89 V; 20.3 V puts 4.28 V on the pin (6.5 V absolute; above the 1.5 V "recommended", which is the range for setting a threshold); one missing resistor (R1505 open) would unlock a port for good, and `:PORT:LOCK:TEST?` in the bring-up tests each port of each board.

**B1. A power cell.** Right, with F2 and F12. The fuse is the adjustable, circuit-breaker, latching variant (device table); IN+ on the fuse's side at all 22 monitors; the alarm into the enable gives at most 0.36 V; re-arming needs the enable under 0.45 V, which the firmware gives.

**B2. A programmable supply.** Right, with F3. 26 pins against the sheet; 398 kHz, 10.4 A average limit; output off at power-up twice over (enable low, and OE = 0 after enable); the two addresses by the MODE resistors (I read table 7-2); each converter is taken off the bus by two transistors when it has no supply. A battery on the output: not checked beyond the sheet.

**B3. USB data.** Not simulated again. Lengths and skew from the board: worst mismatch 2.5 mm; no pair crosses a plane gap; 90 to 98 ohm by formula, one 13 mm piece at about 105.

**B4. What a USB-C board sees.** 0.38 / 0.95 / 1.68 V on CC into 5.1 k, inside the windows at the corners (`work/usb/cc.py`).

**B5. Inputs and contacts.** Pins, order and tables right (`work/io/REPORT.md`). The inputs' gain rests on the converter's own 330 k, typical only: each input is calibrated, as the manual says.

**B6. Probes and Qwiic.** Right, with F11. A 1.8 V target reads high (1.39 V needed).

**C1.** Every IC against its sheet: in the helpers' pin tables, 0 pins wrong. **C2.** Addresses from the straps equal the firmware's tables, none twice (`work/i2c_map.py`, and two helpers' own scripts); F7. **C3.** Recomputed by the helpers block by block; F15. **C4.** `work/cap_ratings.py`: every capacitor's rating covers its net (22 uF 25 V on 20.3 V at the most).

**D1 to D6.** `work/layout/REPORT.md`: loops, Kelvin taps at six shunts, ground in one piece, 5.04 mm across the barrier on every layer, F17. DRC was not run again (it ran clean on this commit before the review).

**E1.** `work/placed/REPORT.md`: 1080 references, each once; 109 codes, each the right part, package and suffix; rotations derived again for 47 of 49 kinds, the other two are F1. **E2, E3.** No finding. **E4.** The back says "centre positive"; the top does not.

**F1.** I read `hal_rp2350.c` whole: pin functions asserted at compile time, the LED program's timing, flash size 2 MB, the watchdog at 2 s against a sector erase of 0.4 s at most. F7, F10. **F2.** `adopt()` takes back after a restart only what it can read whole. F9. **F3.** F2, F3 and F12 are what the manual should say. **F4.** The order is right: meter, limited supply, rails, then USB. Add the two steps of F2 and the measurement of F3, F16.

**G1. Is it the right board?** Yes: `work/concept.md`. What I would have done differently, none of it a reason to wait: one way in (F18: with the isolator, its crystal or hub 0 dead, a good board cannot be talked to; the firmware could take the same commands on J301's UART); no small-current range (0.125 mA a step, about 0.5 mA of offset); no case round 20 A and 20 V. What the owner will wish for after a week: F9, and a range for sleep currents.

**G2. The documents.** `README.md` says "not ordered (2026-12-23)": true until the order. Its "5 A from 1.1 V up" and the manual's "0.05 A" are F3.

**G3. Blind checks.** Six faults, each in a copy of the model: a protection diode turned, a shunt halved, a monitor's inputs exchanged, two enables exchanged, the alarm diode's pins exchanged, a wrong capacitor at the isolator. The first five stop the build at the schematic stage; the sixth is F13. I planted nothing in the copper.

## 5. Section 4's four tables

**Table 1, power pins by voltage** (`work/power_pins.py` from the netlist; limits from the sheets, in the helpers' reports):

| Part, pin | Net, and the most it carries | Limit | |
|---|---|---|---|
| LM74800 A, VSNS | 12 V before the switch: 24 V (the TVS's stand-off) | -65 to 70 V | ok |
| LM74800 VS, C, OUT; TPS56A37, TPS62933P, TPS55288 VIN | 12 V bus: 16.2 V at the cut-off | 70; 28; 30; 36 V | ok |
| TPS259474L IN, OUT | 12 V bus 16.2 V; 5 V rail; a supply 20.3 V | 23 V in use, 28 V | ok |
| TPS55288 VOUT, ISP, ISN | 20.3 V | 22 V in use, 25 V | ok |
| INA226 IN+, IN-, VBUS | up to 20.3 V | 36 V | ok |
| INA226 VS, expanders, hubs, ADCs, multiplexers, data switches, RP2354A (IOVDD, USB, ADC, regulator input) | 3.3 V: 3.21 to 3.45 V | 3.135 V least (RP2350), 3.6 V | ok |
| ADuM3165 VBUS1 | the PC's 5 V | 4.5 to 5.5 V | ok |
| ADuM3165 VBUS2 = VDD2 | 3.3 V, under 3.5 V before side 1 is up | 3.0 to 3.6 V | ok |
| WS2812B, SN74AHCT1G125 | 5 V rail: 5.23 V at most | 5.3 V; 5.5 V | ok |
| TPS55288 VCC | its own 5.2 V | | ok |

**Table 2, pairs and ordered sets end to end:** `work/usb/REPORT.md` table 2.3, 31 links from J100 to every plug, 0 wrong; the routed board's 976 USB pads equal the netlist. Ordered sets (LED chain, 30 multiplexer channels, 16 inputs, 8 contacts, 80 expander lines, 22 monitors) equal the firmware's tables: `work/io/chains.py`, `work/power-cell/lines.py`.

**Table 3, connectors and pad 1 from the placed pads:** `work/placed/REPORT.md` table 2.1. I read the XT60's drawing myself: looking into the mouth with the board down, the square end (+) is at the left; on the board that is pad 2 at x = 132.1, on 12V_XT. All twelve jacks centre positive; USB-A pad 1 is VBUS at the left looking in; the USB-C pads are in the maker's order; the JST's circuit 1 is at the left looking in.

**Table 4, every state the board can enter by itself:** [`work/states.md`](work/states.md), eleven states with their evidence.

## 6. What was checked and found right

Beyond the answers above: the fuse's variant from its device table; the hub's default configuration (self-powered, so a board may draw its 500 mA); the isolator's supply, clock and sequencing rules, and that its power-good is a driven output (table 18 lists high, low and high-Z apart, and figure 18 wires it to a controller with no resistor); the isolator counted as two hubs, which `PLAN.md` says; the LM74800's pad and enable pin under a reversed input; the 3.3 V converter's pins and thresholds; all I2C addresses; all 80 expander lines; the firmware's hardware layer; the bring-up's order; JLCPCB's stock on 2026-12-24 (thinnest: the data switch, 117 for 16, and the INA226, 349 for 44).

## 7. What could not be checked, and how it could be

- **The isolator's power-good on the first board:** HOST_PRESENT (U100 pin 14) with the PC's cable in and 12 V on: 3.3 V. If it floats, 10 k from pin 14 to pin 18.
- **The crystal's frequency** (F16): a counter on U100 pin 6 through a 10x probe, or the hubs' enumeration at high speed.
- **How JLCPCB's reel lies** for the data switch and the coils (F1): their preview and their X-ray.
- **F2's and F3's numbers:** the bench.
- **Loop stability, signal quality at 480 Mbit/s, temperatures:** the bring-up's steps; nothing new was simulated in this review.
- **Analog Devices' own evaluation board's crystal capacitors:** their site did not answer.

## 8. Publishing concerns

None found: no path of one machine, no data sheet text or page image in this directory (the pictures are in `work/big/`, which git ignores). `README.md`'s claims are marked as computed; F3 touches two of them.

## 9. Commands, scripts and patches

Run from the repository's root with `python3 -B`:

- `design_reviews/2026-12-24_Claude-Fable-5.2/work/netdump.py part U100` (or `net NAME`, `parts`): the netlist with no project code.
- `work/enables.py`: every expander line and what holds it. `work/i2c_map.py`: every address from its straps. `work/power_pins.py`: table 1. `work/cap_ratings.py`: capacitors against their nets.
- Each helper's scripts beside its report; those that read the board run under KiCad's Python.
- The planted faults: a clone outside the repository, one line of `gen/blocks.py` changed, `python3 build.py --only model`, then `--only schematic`, then `firmware/emu/rules.py`.

No patch is given: the fixes are one value (F6), three lines of a remark (F1) and firmware.
