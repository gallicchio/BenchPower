# BenchPower against the shared guide's gates

[ai-pcb-design](https://github.com/gallicchio/ai-pcb-design) keeps a list of what every board is held against (`guide/verification/gates.md`), gathered from the faults of the boards before
this one. This page goes through it one by one, as that list now asks: which script asks it here, or why it does not apply. First walked on 2026-12-26, three days after the board was routed.
**Four gates had never been asked here (16, 20, 34, 35). `tools/plotted.py` now asks them, and on its first run it found the one fault below.**

## Found by the walk

**The solder mask between the balls of the eight TS5USBC402 (U1102 to U1803) was too narrow for JLCPCB.** Their openings stood 0.04 mm outside each land, which leaves a web of 0.090 mm
between two balls. JLCPCB's least is 0.10 mm (its capabilities page), and of a narrower one it makes a single opening (its page on solder mask; both read 2026-12-26). All 12 balls would have stood in
one opening, D+ beside D-, with nothing but 0.17 mm of bare glass to hold the solder apart. The same openings came within 0.068 mm of tracks between the balls; the capabilities page asks 0.09.

- **The cure:** 0.015 mm in place of 0.04 (`BALL_MASK` in `gen/library.py`): a web of 0.140 mm, and 0.093 mm to the tracks. In the order's files one aperture changes, on the top solder mask
  (the silkscreen's cut-out uses it too). Copper, holes, parts and places are the same, byte for byte but for the dates.
- **A second tool agrees** (2026-12-26): ECP5-white-rabbit's `tools/mask_dams.py`, whose rules were written apart from `tools/plotted.py` but which reads the Gerbers with the same reader,
  finds 0.090 and 0.068 mm in the old files, and 0.140 and 0.093 mm with no fault in the new ones.
- **It had been seen once.** The review of 2026-12-24 named the 0.09 mm in the last line of its finding F1. That finding was about the chips' rotation, the answer dealt with the rotation, and the last line was
  passed over.

## The checks no board ships without

| Asks | Here |
|---|---|
| Every power pin by voltage | `gen/model.py`, with the ranges of `gen/lib.py` from the data sheets, in five states of supply ([MODEL_CHECKS.md](MODEL_CHECKS.md)); wrong rails planted in `firmware/emu/test/test_rules.py` |
| Each pair's polarity, connector to chip | `gen/model.py`, by the pins' names through switch and protector; the switch's second way is crossed on purpose, and declared so in `gen/blocks.py` |
| Standard connectors against the standard | The pads by JLCPCB's drawing of the ordered part (`mfg/footprint_check.py`). The pin orders of USB-A, USB-C, Raspberry Pi's debug plug and Qwiic read once more from the circuit on 2026-12-26: right |
| Every footprint against its part | `mfg/check_lands.py`: 1072 by JLCPCB's drawing, 8 by TI's outline drawing (`mfg/lands.json`), 5 have no pads |
| Parts not fitted, both ways | None: all 1080 parts are placed |

## The numbered gates

| Gate | Asks | Here |
|---|---|---|
| 1, 4 | ERC; no overlaps on the sheets | `gen/draw.py`: 0 ([SCHEMATIC_CHECKS.md](SCHEMATIC_CHECKS.md)); `tools/sch_text_check.py` reads the words of the PDF: 0 on another, 0 on a box that is not theirs |
| 2, 2c, 3 | Pins against the data sheet; every path walked | `tools/check_pins.py` (KiCad's own symbols as the second witness); six reviews (`design_reviews/`) |
| 5 | DRC as strict as the house, with parity | `tools/drc.py --parity --strict`: 0 of any kind |
| 6 | Pads where KiCad puts them, 3D models | `gen/models3d.py`; the pictures looked at |
| 7, 10, 18 | Silkscreen; revision and date | `gen/silk.py`, `tools/silk_marks.py`. On 2026-12-29 each of the 149 printed words was held against the net of the nearest connector's pin: all right |
| - | The README against the files | `tools/readme_check.py`: its counts, simulated results and limits, and a planted error in each |
| 8, 9, 12, 17 | Codes, stock, land patterns, placements, the release read | `mfg/make_release.py`, `mfg/release_checks.py`; `tools/plotted.py` holds the placement list against the plotted pads: the same 1080 parts |
| 11 | Each rail's width against its current | `sim/pi/dc.py` ([COPPER.md](COPPER.md)); `power` in `tools/check_board.py` |
| 13, 14 | No one-pin nets; the sums against the netlist | `gen/model.py`, `gen/design.py` |
| 15 | Paste | `tools/plotted.py`: 3809 paste openings, all on their pads, and none missing |
| **15** | Fiducials | **Seven, since 2026-12-26:** three in an L for the board, four at the ends of the two rows of 0.4 mm ball grids, 1 mm of copper in a 2 mm opening. `dots` in `tools/check_board.py` asks the board file, `marks` in `tools/plotted.py` the Gerbers: whole discs, no net's name, nothing else in the opening. Until that day there were none, and this table did not say so |
| **16** | Copper balance | **New: `tools/plotted.py`.** Layer against partner: 73 and 90 %, 94 and 95, 90 and 91. No layer's quarters differ by more than 20 points |
| 19 | Clock lengths against the last revision | The first revision |
| **20** | Every class binds its nets | **New: `tools/plotted.py`:** 12 patterns, all bind |
| 21 | Vias in every exposed pad | `heat` in `tools/check_board.py` |
| 22, 24 to 32 | RF lines | None here. The fastest are the USB pairs, 480 Mbit/s: `sim/field/` |
| 23 | Every page filled | The one PDF is looked at |
| 33 | Ground under accurate analog lines | `sense` in `tools/check_board.py` holds the monitors' lines to their shunts; In1 is ground, whole, under the top |
| **34** | The plotted copper against the copper that was checked | **New: `tools/plotted.py`** reads the zip that is uploaded, without KiCad, and tests it as the fab's needles do: 3579 pads, 633 nets, 4093 plated holes; every net whole, no two joined |
| **35** | Necks opened, the nets joined again | **New: `tools/plotted.py`,** with every layer 0.05 mm smaller all round: no net falls apart. (`necks` in `tools/check_board.py` asked it of tracks only) |

## The gates without numbers

| Asks | Here |
|---|---|
| A ground via within 1.0 mm of every fast via | **Not met, and left:** the USB pairs' 26 holes have theirs at 0.7 to 2.4 mm. That rule is for RF. A detour of 2.4 mm is some 15 ps; the edges of 480 Mbit/s take 500 ps, and the two legs' currents cancel. An estimate: the field solves behind `sim/field/eyes.py` took the holes as they are |
| Drop on the extracted copper; the fullest via | `sim/pi/dc.py`: 1.05 A in one, 1.8 allowed |
| Pair skew | `pairs` in `tools/check_board.py`: 2.5 mm |
| Hole to other copper inside the board | `tools/plotted.py`: 0.205 mm at the least; JLCPCB asks 0.20 |
| Gates that had never run | Each script runs in `build.py` and has planted faults; `tools/plotted.py --planted` plants 22 |
