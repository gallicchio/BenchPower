# BenchPower: plan

**Rev A, being designed (since 2026-12-23).** This replaces the brief of 2026-12-22, which is in git (`git show 6be1ffb:PLAN.md`). Numbers with a source in a data sheet are computed in [`gen/design.py`](gen/design.py) and listed in [`docs/DESIGN_NUMBERS.md`](docs/DESIGN_NUMBERS.md); what each data sheet settled is in [`docs/DATASHEETS.md`](docs/DATASHEETS.md). *est.* marks an estimate.

---

## 1. What it is

**An isolated USB hub and power unit for bringing up boards with nobody in the room.** One USB cable goes to the bench PC and one 12 V supply feeds everything else. Software then does what a hand does today: it plugs and unplugs each board's USB, switches and limits its power, ramps a supply gently, and reads voltage, current and power on every output.

## 2. What Jason decided

| | Decision | When |
|---|---|---|
| USB | 4 USB-A and 4 USB-C, each switched, limited and measured by itself | Prompts 1 to 5 |
| Eight 12 V outputs | **3 A each, 8 A in all** | Prompt 7's questions |
| Four programmable supplies | **up to 5 A and 60 W each** | same |
| Connectors | **5.5 x 2.1 mm barrel jacks, centre positive, on all twelve; a pluggable screw terminal beside each programmable supply** | same |
| 16 voltage inputs and 8 contact closures | **In** (the brief had them out) | same |
| Input | **12 V, 20 A**, shared by everything; the firmware refuses to promise more | same |
| The PC goes away | **Outputs hold.** A command selects "drop" | same |
| Debug probes | **Two**, each with an SWD and a UART socket | same |
| USB identity | **One pid.codes ID for each board.** 1209:0001, their test ID, until then | same |

Not in rev A: USB 3, USB Power Delivery, flipping a USB-C plug, quiet analog rails, negative rails.

## 3. How it is built

```
 PC ─ USB-C ─ ESD ─ ADuM3165 ══ barrier ══ hub 0 ─┬─ controller (RP2354A)
                                                  ├─ hub S ─┬─ probe 1 (RP2354A): SWD, UART
                                                  │         └─ probe 2 (RP2354A): SWD, UART
                                                  ├─ hub A ─ 4 data switches ─ USB-A 1..4
                                                  └─ hub C ─ 4 data switches ─ USB-C 5..8

 12 V, 20 A ─ XT60 ─ fuse ─ ideal diode + cut-off ─ 1 mohm ─ 12V bus ─┬─ 8 x [cell] ─ 12 V barrel jacks 1..8
                                                                      ├─ 5.1 V,  8 A ─ 8 x [cell] ─ USB VBUS 1..8
                                                                      ├─ 3.3 V, 3 A ─ logic
                                                                      └─ 4 x TPS55288 ─ monitor ─ barrel jack + terminal
                                                                                      └─ [locked cell] ─ USB-C VBUS 5..8
```

1. **The power cell, twenty times.** A TPS259474L electronic fuse, a shunt, an INA226 monitor. The monitor's alarm pulls the fuse's own enable low, so a limit set by command trips in hardware, within 5 ms (so long because a board that charges its capacitors at its start must not trip it; the input's and the 5 V rail's own monitors act within 1 ms). The fuse's fixed limit stands behind it. Both latch.
2. **Everything is off without firmware.** Every enable has a pull-down. The enables come from I2C expanders whose lines are inputs after power-up and after RESET. **The "all off" button is that RESET line.** (The 3.3 V converter's power-good holds the first two hubs in reset until 3.3 V is up.) The expanders keep their outputs while the controller restarts, so a firmware update does not power-cycle a board.
3. **USB-C VBUS has two sources:** the 5 V rail, and one programmable supply through a second fuse whose over-voltage lock-out opens at 5.7 V. **That lock-out is the interlock.** One line per port, off by default, disables it. Both fuses block reverse current.
4. **A programmable supply goes straight to its jack,** not through a fuse, because the fuse cannot pass less than 2.7 V. The TPS55288 has its own limit (50 mA steps), its own discharge, and an output-enable bit that is 0 at power-up.
5. **USB data: one chip a port,** the TS5USBC402. It disconnects D+ and D-, exchanges them, and shuts by itself when a board drives them above 4.8 V. It is made for a VBUS of 5 V, or up to 18 V, that touches D+; 20 V is where it may die.
6. **Levels:** D+ and D- of all eight ports and both CC wires of the four USB-C ports go through 100 k to two multiplexers and the controller's ADC. Each CC wire has its own three pull-up lines (0.5, 1.5, 3 A): shared lines would couple one wire to the other and make 0.5 A read as 1.5 A.
7. **Three RP2354A blocks,** the same tile, copied from GPiBridge.
8. **Four USB2514B hubs,** the same tile, configured by straps, so a blank controller can be programmed over the one cable.
9. **16 voltage inputs,** two ADS131M08, +-35 V, 1 M; **8 contact closures,** photo-relays of 60 V, floating.
10. **Two Qwiic sockets,** each on its own bus; the 3.3 V pin is open until commanded and limited.
11. **An RGB LED beside each of the 20 outlets,** and one for the unit. Green: told to be on. Yellow: told to be off, but a voltage still stands there. Red: it went off by itself. White, blinking, answers "which one is port 6?".

**Depth of the USB tree:** the isolator counts as two hubs, hub 0 is the third and hub A, C or S the fourth. USB allows five. So BenchPower plugs into the PC, not into another hub, and a board with a hub of its own still fits.

### Lines from the expanders

Each chip stands beside what it switches ([`gen/pins.py`](gen/pins.py) is the source; `tools/assign_pins.py` chooses which line goes where, so that no two wires cross).

| | Bus | Address | Switches |
|---|---|---|---|
| X1 | A | 0x20 | USB1 to USB4: 5 V, data, D+/D- exchange; both Qwiic supplies; the resets of hubs A and C |
| X2 | A | 0x21 | USB5 and USB6: CC pull-ups, data, exchange |
| X5 | A | 0x76 | USB7 and USB8: the same |
| X3 | B | 0x20 | the eight 12 V outputs, the eight contacts |
| X4 | B | 0x21 | USB5 to USB8: 5 V, supply-to-VBUS, over-voltage unlock; the four supplies |

Bus A also has the USB ports' monitors, the 5 V rail's, and supplies 3 and 4; bus B the 12 V outputs' monitors, the input's, and supplies 1 and 2. Each TPS55288 takes 0x74 or 0x75, so two fit on a bus.

## 4. What a board can do to a port, and what takes it

Ratings from the data sheets; nothing is measured. The first column is the last step of the bench's tests ([`bringup/BRINGUP.md`](bringup/BRINGUP.md)).

| The board does | What takes it | Its rating |
|---|---|---|
| Shorts VBUS | the cell's fuse: fast trip at twice the limit in 0.5 us, then held at its own limit until the monitor latches it off | 23 V, 5.5 A |
| Puts 20 V on VBUS | both fuses block (output to 28 V, 21 V above the input at most); the monitor stands 40 V | OUT - IN is 15 V on the 5 V path. With the unit off 21 V is the fuse's limit: 20 V, not more |
| Puts more than 20 V on VBUS or a supply | a TVS diode, but only from 22 V, and at its rated surge it lets 32 V through | **more than the fuse's 28 V and the converter's 25 V stand:** it takes sparks of a plug, not a supply of 24 V |
| Shorts its 5 V to D+ or D- | the data switch opens at 4.8 V | 18 V recommended |
| Puts 20 V on D+ or D- | the same, **at its absolute maximum:** the switch may die, and until it has opened the hub sees up to 9.6 V where 5.5 is its limit | 20 V absolute (402), 18 V (400): not promised, and not tried on the bench |
| Puts 20 V on CC | 2.2 k, then a clamp to 3.3 V: 7.3 mA, 116 mW | 0805, a 250 mW part. With the unit off: 169 mW |
| Feeds current back | the fuse blocks it | true reverse blocking |
| Anything worse | parts on this unit die; **the PC's side shares no copper with them** | 3.75 kV rms isolator, 5.05 mm of gap; we claim 60 V until tested |

## 5. The power budget

**The 5 V rail's two 220 uF cans are not to be replaced by polymers, nor its 150 pF left out:** the converter's loop needs their resistance and that lead (68 degrees with both, 20 without the 150 pF; `sim/spice/loops.py`).

Everything at once would ask 406 W of a 240 W input ([`docs/DESIGN_NUMBERS.md`](docs/DESIGN_NUMBERS.md)). With the 5 V rail and the 12 V outputs at their totals, 92 W is left for the four supplies. The firmware keeps the sum of the promises inside the input's 20 A and refuses a command that would pass it. The 5 V rail gives 8 A, watched by a thermistor. **Three supplies at 60 W, 5 V at 8 A and 20 A at the input together,** 248 W by the firmware's sum and so more than it allows, put the hottest chip at 110 C in a room of 25 C (`sim/thermal.py`, not measured): no fan.

## 6. The board

**200 x 150 mm, six layers (JLCPCB's JLC06161H-7628), 1080 parts, all on the top.** The USB ports are on the front edge, the 12 V outputs and the input on the back, the supplies at the right end; the voltage inputs, contacts, debug sockets and the PC's USB-C are at the left end and in the middle. Six layers because the chips' ground pads and many small pads need filled vias, which JLCPCB includes at six layers, and because 20 A and eight 480 Mbit/s pairs both want planes.

**The barrier:** 5.05 mm between the PC's copper and the bench's, seen from above through all layers (`tools/check_board.py`, which fails the build under 5 mm), with nothing across it but the ADuM3165 and no mounting hole on the PC's side.

**How it is laid.** Each block is a tile, solved once by annealing (`gen/place/`) and copied; the planes, the currents' pours and the USB pairs are planned by `gen/copper.py`; a router does the rest (`tools/route.py`), and its result is kept in `gen/routes.json`.

### What the parts cost

<!-- parts -->
| Block | Parts | USD a board | The dearest in it |
|---|---:|---:|---|
| Four programmable supplies | 180 | 17.95 | 4 TPS55288 $8.62, 44 22u $2.76, 4 INA226 $1.89, 4 4u7 $1.11 |
| Eight 12 V outputs | 136 | 16.70 | 8 TPS259474L $8.86, 8 INA226 $3.78, 8 5.5x2.1 $1.81, 8 WS2812B-2020 $0.73 |
| Eight USB ports | 340 | 27.48 | 12 TPS259474L $13.30, 8 TS5USBC402 $5.27, 8 INA226 $3.78, 4 USB-A $0.83 |
| Input, 5 V and 3.3 V | 66 | 9.93 | 1 LM74800 $2.57, 1 TPS56A37 $2.19, 16 22u $1.00, 2 INA226 $0.94 |
| PC's side, isolator and hubs | 92 | 25.35 | 1 ADuM3165 $16.83, 4 USB2514B $7.22, 5 24MHz $0.48, 36 100n $0.31 |
| Controller and two debug probes | 126 | 8.44 | 3 RP2354A $3.74, 6 SH 1x3 $1.12, 3 3u3 $1.07, 3 12MHz $0.95 |
| Voltage inputs, contacts, sensors, lights, expanders | 140 | 21.01 | 2 ADS131M08 $8.73, 8 GAQY212GS $4.14, 4 TCA6416A $3.37, 1 TCA9539 $1.31 |
| **All** | **1080** | **126.86** | |
<!-- /parts -->

JLCPCB's prices of 2026-12-28, for two boards' worth. The rest of an order (boards, stencil, feeders for 75 codes that are not Basic, minimum quantities, duty, shipping) is in JLCPCB's cart of 2026-12-28: $790.67 of goods for 5 boards with 2 assembled, before what the assembly remark may add, duty, sales tax and shipping. That cart had the INA226's dearer grade, C2653835; the order as submitted has C49851, back in stock that night: $617.49 of goods, about $980 delivered (duty and tax as JLCPCB charged them on the whole batch, shipping an estimate). $318 of the goods (boards, setup, stencil, feeders) is the same however many are assembled. `mfg/release/COST.md`, made two days earlier, says $693: it had the cheaper INA226, and an older reading of the fees.

## 7. Order of work, and where it stands

| | State |
|---|---|
| Data sheets of the main parts | read ([`docs/DATASHEETS.md`](docs/DATASHEETS.md) says what was read in each) |
| Design arithmetic (`gen/design.py`) | 46 checks pass |
| Circuit model and its checks (`gen/build_model.py`) | 0 errors in five power states |
| Schematic drawn from the model and read back (`gen/draw.py`) | 9 sheets; KiCad's netlist equals the model's; ERC clean |
| Firmware and simulated board | 0.1.0; 147 tests, and 125 planted faults that must be found. Since 2026-12-24 with a timer that the PC must feed (`:HOST:WATCH`, off as delivered) and the same commands on the debug UART |
| The compiled firmware on an emulated RP2354A, wired by KiCad's netlist ([`firmware/emu/`](firmware/emu/README.md)) | 280 tests; each of 1576 wires cut or parts left out is noticed, or listed with the reason why it does no harm. **The probes' program too** (Raspberry Pi's debugprobe, at U350's and U400's pins, with one processor of its two): it could not read SWD on this chip, and has a file of ours now that mends it |
| Simulations of the laid board ([`sim/`](sim/README.md)): USB and switching loops in three dimensions, heat, and SPICE of buses, loops, shorts and the input | 24 tests, with planted faults among them. They changed the supplies' compensation, eight pull-downs, four capacitors and the firmware's heat limits, and gave each supply a snubber, a gate resistor and more ground at its gate drivers |
| Driver for the bench PC | written, in `lab-instrument-control/bench/`; tested on the simulator. The layer above it reads each jack's limits from `bringup/jacks.json` (`gen/jacks.py`) |
| Placement, planned copper, silkscreen | done; drop and heating checked (`sim/pi/dc.py`) |
| Routing | done, 2026-12-23: 633 nets, none open; KiCad's DRC clean and the board equal to the schematic; barrier, pairs, bypass capacitors, power nets, input loops, sense lines, edge, every pad's net and every joint between tracks pass (`tools/check_board.py`), each with a planted fault that it finds |
| Release files (`mfg/make_release.py`) | made by `build.py`: gerbers, parts list, placement, notes for the form, cost, what to look at in the preview |
| Bench tests ([`bringup/`](bringup/BRINGUP.md)) | 15 steps with a runner, 20 for a person; rehearsed on the simulated board, planted faults found |
| Reviews ([`design_reviews/`](design_reviews/README.md)) | the circuit: 13 findings; the layout: 15; the whole board by the author: 17. By two other models: GPT-6.3 Astra, in two sittings, 61 findings, 12 of them called blockers; Kimi K3.1 Pro, stopped at its cost limit, 42, none a blocker. All fixed or answered. Jason did not want to wait for Grok (2026-12-24), and asked for one more, of the concept and the whole board, by Claude Fable 5.2: order it; no blocker, no major finding; 13 minor ones, fixed or said, two left to him (a timer that the PC must feed, and commands on the debug UART). On 2026-12-26 once more from the concept to the pads by the author: 12 findings, none that would keep a board from working; six small improvements of the board, put in at Jason's word. No person yet |
| **The order** | **Ordered from JLCPCB: submitted on 2026-12-28 at 03:09, and gone through by Jason's word of 2026-12-29.** What must stay as it is until the boards come, and what JLCPCB may still ask: `HANDOFF.md`, top of section 2. Jason, 2026-12-24: 5 boards, 2 of them assembled; has 12 V supplies with XT60 plugs. Jason uploaded `mfg/release/`, by `FABRICATION_NOTES.txt`: JLCPCB's form row by row, and the two remarks to paste, each within the 200 characters that the form takes. **The files are those made on 2026-12-26 at 22:03, with 2026-12-26 printed on the board; use no older ones.** Those of 16:08 lack the six improvements of that evening and say "Bake Components: No"; those of 2026-12-26 00:33 and before have too little solder mask between the balls of the eight TS5USBC402 (`docs/GATES.md`); those before 2026-12-26 also name the current monitor that JLCPCB no longer has; those of 2026-12-24 15:24 and before put the eight MOSFETs of the supplies 0.68 mm off their pads (`design_reviews/README.md`), and before that noon R359 and R409 were 100 k |

## 8. Risks, largest first

1. **480 Mbit/s through an isolator, two hubs and a data switch on a first board.** The controller hangs on hub 0 and the probes behind one hub more, neither through a data switch: if they work and a port does not, the fault is in that port's switch or hub.
2. **Size.** 1080 parts, of 110 order codes. Repeated tiles, laid once, keep it possible.
3. **Four switching supplies beside USB.** Opposite ends of the board.
4. **Stock.** The INA226 went from 1,363 to oversold in a day, and from 210 on 2026-12-24 to 3 on 2026-12-26: 44 are needed. It was back on 2026-12-28 and rev A is ordered with it (INA226AIDGSR, C49851); the 12 MHz crystal was not, and a substitute is ordered. For another order, the automotive INA226AQDGSRQ1 (C2653835) is the same chip; it had 2,375. The INA237 has the same pins but other registers; the firmware takes only the INA226 so far.
5. **Cost.** About $690 of goods and $990 delivered for 5 boards with 2 assembled (*est.*, `mfg/make_release.py`; $242 of it is duty). The brief guessed $700.
6. **The USB-A sockets are rated 1.5 A** and the ports go to 2 A when asked (0.5 A after a reset).
7. **Heat:** 4.5 W a supply at 60 W (*est.*), 1.8 W in the 5 V converter at 8 A.

## 9. Questions

None that stops the work. For the morning, in `QUESTIONS.md`.
