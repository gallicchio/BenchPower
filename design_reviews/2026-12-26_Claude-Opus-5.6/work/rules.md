# The shared guide against this board: the questions, and their answers

Read whole on 2026-12-26: reviews/design-reviews, verification/{gates, writing-checks}, power/{power, converters, fuses-and-limits}, mechanical, bringup/design-for-bringup, schematic/drawing-and-netlist, placement,
manufacturing/{fab-package-and-order, cpl-rotations-and-preview}, parts/sourcing-and-choosing, routing/{planned-copper, stackup-pours-and-fanout, cleanup-and-checks}, fast-digital, silkscreen, standards/interface-standards,
firmware/{rp2350, latched-parts}, planning/before-the-schematic. Not read this time: routing/router-and-closure, kicad, firmware-and-gateware, simulation, at-the-bench, analog, coils, rf, build-system, working, agent-ops.
Only what needed a new look is listed. "F n" is a finding of `../REPORT.md`.

## From other sessions (2026-12-26)

| Asked by | Question | Answer |
|---|---|---|
| BenchRF | A plug pushed in rings ceramics on the PC's 5 V | **F3** |
| BenchRF | Holes of centre pads named in the fill remark, every size | Yes: 63, by size, in the remark and the notes |
| BenchRF | 1.1 V capacitors at the RP2354A | 100 nF at pins 6 and 39, 4.7 uF at 23, 1.1 to 1.6 mm from pad to pad |
| BenchRF | A mask check that judges a pad number with several lands as one | Our `tools/plotted.py` had it: mended, with a planted fault (one leg of two covered). All lands were open |
| BenchRF | USB-C shell legs without paste | **F8** |
| BenchRF | Pours far from any via | **F9** |
| BenchRF | A socket's own nets under its steel shell | **F12** (`work/under_shell.py`) |
| BenchRF | A nut on an edge jack bends the board | No threaded jack here |
| panthalassa | Paste on places that are left empty | None are: every pad with paste gets a part |
| ECP5-white-rabbit | A jack's own line under its metal | Barrel jacks: a plastic body, three terminals that go straight down; over the output's copper stands only the output's own terminal. XT60, screw terminals: plastic. USB-A: the shell is raised |
| ECP5-white-rabbit | Over-voltage limits, coils and clamps of TPS61022, LM61460, TPS2121 | None of these chips here |
| panthalassa | Output raised by the ripple at a feedback pin; LP5907 with over 10 uF | The 5 V converter makes its ripple inside (D-CAP3); no LP5907 here |
| DroneSAR | A supply pushed on to the plug fills the bus through the reverse-polarity transistor's body diode, 70 to 145 A there | Not here: 0.2 uF stand before Q201, whose body diode points the other way and whose gate rises slowly; all the cans are behind it |
| DroneSAR | A comparator that does not let go at the normal voltage | **F6** |
| CostasLink-FMC | Silkscreen past the outline | No text. Outlines of the connectors that overhang, as they should |
| CostasLink-FMC | The mating plugs side by side, not only the bodies | Barrel to barrel 13.5 mm, barrel to screw plug 12.26 mm: known since the reviews of 2026-12-23; Jason has thinner plugs (2026-12-26) |
| RabbitEars | A reviewer's side remarks | Read again: Astra named the missing local fiducials (its E2) and the 0.09 mm mask web (its D6) on 2026-12-23. Neither was a numbered finding, neither was acted on; the web was found again and mended on 2026-12-26, the dots are **F2** |

## Mechanical

| Question | Answer |
|---|---|
| Other nets under metal shells, all kinds of socket | USB-A: tracks pass under the shell, which stands 1.28 mm above the board (its front lip 0.58 mm). Barrel jacks, XT60, SH: plastic. USB-C: no other net's (`work/shells.py`), but its own: **F12** |
| Screws, washers, columns | Nothing of another net within 4.16 mm of a hole's middle on the outsides; a body 4.2 mm at the nearest. Inner planes: **F4** (`work/holes.py`) |
| Leads below against the columns | 10 mm columns are in the bring-up's list now; the sheets' leads stand out 2 to 3 mm at the most (estimate from their lengths) |
| Square pins in round holes | Screw terminal 1.0 mm square, 1.41 across, hole 1.6; headers 0.64, 0.91, hole 1.0 |
| Bending between the screws | **F5** (`work/bend.py`) |
| A barrel plug that joins tip and sleeve on its way in | The sleeve's spring touches the barrel's outside only; a short is anyway what the fuse is tested on |

## Power

| Question | Answer |
|---|---|
| Capacitors against the worst voltage | 50 V on small ones, 25 V for the 22 uF on 20 V nets, 35 V cans, 10 V on 5.25 V: right |
| Hot plug of 12 V | The TVS and the slow MOSFET: simulated on 2026-12-23, and Astra's A1 |
| An inductive load on a 12 V output | SS34 to ground at each of the eight outputs and four supplies, behind the fuse |
| Start at the lowest input | 7.64 and 7.86 V for the two converters, 10.29 at most for the input switch, against 11.4 |
| Overshoot when a fuse opens on a short | Eight cans of 220 uF on the 12 V rail, SMBJ15A across it |

## Order

| Question | Answer |
|---|---|
| Holes a square metre | 132,367, under JLCPCB's 150,000. With F9's vias still under it |
| Moisture levels | **F1** |
| Fiducials | **F2** |
| Copper to the edge | 0.325 mm outside, 0.5 mm inside; routed outline, no V-cut |
| Parts near the edge | None but connectors within 3 mm |

## Schematic and firmware

| Question | Answer |
|---|---|
| Every resting level with a blank controller | As checked on 2026-12-24 (`firmware/emu/rules.py`): nothing new |
| Settings and calibration share one page of flash, so a reset in the middle of a save loses both (Astra's F1, a side remark) | True and harmless: a record that fails its checksum is not used, the unit then measures uncalibrated and holds its outputs, and the bring-up's calibration is repeated. A save happens only on command |
