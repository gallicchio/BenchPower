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
                                                                      ├─ 5.2 V, 10 A ─ 8 x [cell] ─ USB VBUS 1..8
                                                                      ├─ 3.3 V, 3 A ─ logic
                                                                      └─ 4 x TPS55288 ─ monitor ─ barrel jack + terminal
                                                                                      └─ [locked cell] ─ USB-C VBUS 5..8
```

1. **The power cell, twenty times.** A TPS259474L electronic fuse, a shunt, an INA226 monitor. The monitor's alarm pulls the fuse's own enable low, so a limit set by command trips in hardware, in a few hundred microseconds. The fuse's fixed limit stands behind it. Both latch.
2. **Everything is off without firmware.** Every enable has a pull-down. The enables come from I2C expanders whose lines are inputs after power-up and after RESET. **The "all off" button is that RESET line,** and the 3.3 V converter's power-good holds it at power-up. The expanders keep their outputs while the controller restarts, so a firmware update does not power-cycle a board.
3. **USB-C VBUS has two sources:** the 5 V rail, and one programmable supply through a second fuse whose over-voltage lock-out opens at 5.7 V. **That lock-out is the interlock.** One line per port, off by default, disables it. Both fuses block reverse current.
4. **A programmable supply goes straight to its jack,** not through a fuse, because the fuse cannot pass less than 2.7 V. The TPS55288 has its own limit (50 mA steps), its own discharge, and an output-enable bit that is 0 at power-up.
5. **USB data: one chip a port,** the TS5USBC402 (20 V) or 400 (18 V). It disconnects D+ and D-, exchanges them, and shuts by itself when a board drives them above 4.8 V.
6. **Levels:** D+ and D- of all eight ports and both CC wires of the four USB-C ports go through 100 k to two multiplexers and the controller's ADC. Each CC wire has its own three pull-up lines (0.5, 1.5, 3 A): shared lines would couple one wire to the other and make 0.5 A read as 1.5 A.
7. **Three RP2354A blocks,** the same tile, copied from GPiBridge.
8. **Four USB2514B hubs,** the same tile, configured by straps, so a blank controller can be programmed over the one cable.
9. **16 voltage inputs,** two ADS131M08, +-30 V, 1 M; **8 contact closures,** photo-relays of 60 V, floating.
10. **Two Qwiic sockets,** each on its own bus; the 3.3 V pin is open until commanded and limited.
11. **An RGB LED beside every connector.** It shows what is measured there, and blinks to answer "which one is port 6?".

**Depth of the USB tree:** the isolator counts as two hubs, hub 0 is the third and hub A, C or S the fourth. USB allows five. So BenchPower plugs into the PC, not into another hub, and a board with a hub of its own still fits.

### Lines from the expanders

| | Bus | Address | Lines |
|---|---|---|---|
| X1 | A | 0x20 | 5 V enables 1..8, supply-to-VBUS enables 5..8, over-voltage unlocks 5..8 |
| X2 | A | 0x21 | data off 1..8, D+/D- exchange 1..8 |
| X3 | B | 0x20 | 12 V enables 1..8, supply enables 1..4, Qwiic power 1..2, hub A and C resets |
| X4 | B | 0x21 | CC pull-ups, ports 5 and 6 (12); contacts 1..4 |
| X5 | A | 0x76 | CC pull-ups, ports 7 and 8 (12); contacts 5..8 |

Bus A also has the USB monitors, the 5 V rail's, and supplies 1 and 2; bus B the 12 V outputs' monitors, the input's, and supplies 3 and 4. Each TPS55288 takes 0x74 or 0x75, so two fit on a bus.

## 4. What a board can do to a port, and what takes it

To be completed with measured ratings before the order; the first column is the test list for the bench.

| The board does | What takes it | Its rating |
|---|---|---|
| Shorts VBUS | the cell's fuse: fast trip at twice the limit in 0.5 us, then latched | 23 V, 5.5 A |
| Puts 20 V on VBUS | both fuses block (output to 28 V, 21 V above the input at most); the monitor stands 40 V | OUT - IN is 15 V on the 5 V path |
| Puts 20 V on D+ or D- | the data switch opens at 4.8 V and stands it | 20 V (402), 18 V (400) |
| Puts 20 V on CC | 2.2 k, then a clamp to 3.3 V: 7.3 mA, 116 mW | 0805, 125 mW |
| Feeds current back | the fuse blocks it | true reverse blocking |
| Anything worse | parts on this unit die; **the PC's side shares no copper with them** | 3.75 kV rms isolator, 5.3 mm; we claim 60 V until tested |

## 5. The power budget

Everything at once would ask 418 W of a 240 W input ([`docs/DESIGN_NUMBERS.md`](docs/DESIGN_NUMBERS.md)). With the 5 V rail and the 12 V outputs at their totals, 81 W is left for the four supplies. The firmware keeps the sum of the promises inside the input's 20 A and refuses a command that would pass it. The 5 V rail gives 10 A for minutes and 8 A continuously (*est.* 53 C rise in the converter), watched by a thermistor.

## 6. The board

About 200 x 150 mm, six layers, parts on one side (*est.*). USB on the front edge, the 12 V outputs and the input on the back, the supplies on one end, the headers, debug sockets and the PC's USB-C on the other. Six layers because the data switch's inner balls need filled vias in their pads, which JLCPCB includes at six layers, and because 20 A and eight 480 Mbit/s pairs both want planes.

**The barrier:** 5.3 mm or more, on every layer, with nothing across it but the ADuM3165, no mounting hole on the PC's side, and a check that fails the build.

## 7. Order of work, and where it stands

| | State |
|---|---|
| Data sheets of the main parts | read |
| Design arithmetic (`gen/design.py`) | 27 checks pass |
| Circuit model and its checks (`gen/build_model.py`) | next |
| Schematic drawn from the model and read back | |
| Firmware, simulated board, bench test table | |
| Placement, routing, gates, reviews, release | |
| **Stop for Jason before the order** | |

## 8. Risks, largest first

1. **480 Mbit/s through an isolator, two hubs and a data switch on a first board.** One USB-A port gets a bypass footprint round its data switch, for comparison.
2. **Size.** About 900 parts (*est.*). Repeated tiles, laid once, keep it possible.
3. **Four switching supplies beside USB.** Opposite ends of the board.
4. **Stock.** The INA226 went from 1,363 to oversold in a day. The INA237 has the same pins but other registers; the firmware takes only the INA226 so far.
5. **Heat:** 4.5 W a supply at 60 W (*est.*), 2.6 W in the 5 V converter at 10 A.

## 9. Questions

None that stops the work. For the morning, in `QUESTIONS.md`.
