# Layout review of the first revision, 2026-12-23

By a Claude agent that did not design the board. The copy reviewed is the frozen one in `build/review/`.
Coordinates are millimetres from the board's top-left corner, x right, y down.
"Measured" means read from the board file by script. Page numbers are printed ones.
What comes from a model or an estimate says so. Nothing was tested on hardware; no board exists.

**Do not order yet.** Findings 1 to 3 should be fixed first. The first is a swap of two nets in one line of the generator.
Findings 1 to 3 were still in `hardware/BenchPower.kicad_pcb` when this was written.

## Findings, worst first

| # | Severity | Refs, nets, place | In one line |
|---|---|---|---|
| 1 | function lost, possible; **I am not sure how badly** | L300 (58.5, 49.5), L350 (28.6, 73.2), L400 (28.6, 96.7) | The core regulator's inductor is the wrong way round on all three RP2354As: the dot is at LX, Raspberry Pi has it at the 1.1 V end. |
| 2 | function lost, possible; **not sure how badly** | `LX_M`, `LX_P1`, `LX_P2`; C301, C302, C351, C352, C401, C402 | The same regulators' switching copper is cut in two, because the capacitors have the wrong land. LX goes round by 0.15 mm tracks and two vias. |
| 3 | function lost, if a metal screw is used | H5 (62.0, 80.0); `HC_UP_DP`, `HC_UP_DM`, `PG_3V3` | The 480 Mbit/s pair to USB 5 to 8 runs under the centre screw's head, 0.22 mm from the hole. |
| 4 | margin | J1700 (134.25, 146.85), J1800 (152.75, 146.85); `ALLOFF_N`. Also J1500, J1600 | Signal tracks lie on the front under the USB-C sockets' grounded shells. A scratch there holds the whole unit off. |
| 5 | margin | U210 (186.0, 121.5), pad 9; C230 to C233 | The 5 V converter's ground pin has a 2.8 mm2 island and two 0.2 mm vias, at 2.0 A each against the design's limit of 1.4 A. |
| 6 | margin | U3100, U3200, U3300, U3400 (162.6, 19 + 25n), pads 24, 9, 10 | The supplies' power ground is a 1.9 mm2 island with one 0.2 mm via a pad. The data sheet draws rows of vias. |
| 7 | margin | TH501 (140.2, 60.0); `HOT` in `firmware/src/outlet.c` | The supplies' thermistor is 22 mm from the chips and trips at 95 C. By my model it cannot act before the chips' own shutdown. |
| 8 | margin (a user's board) | "SUPPLY n" at (179.7, 32.4) and every 25 mm below | Each supply's label stands beside the next supply's screw terminal. A user can wire a board to the wrong supply. |
| 9 | margin | C3115, C3107 and their copies | The supplies' VCC and second bootstrap capacitors are reached through two vias and the back. |
| 10 | note | back silkscreen at (183, 38.6) and (181.5, 40.6) | "+ is the right pin seen from the front" is wrong if you look into the plug: there + is on the left. |
| 11 | note | "QWIIC 1" (23.8, 109.3), "QWIIC 2" (23.8, 117.4) | The names stand 20 mm from their sockets, inside USB 1's circuit. |
| 12 | note | `HC_UP`, about (120-127, 90-94) and (42-44, 50) | The longest USB pair is apart for 10 to 13 mm, and only one leg changes layer. |
| 13 | note | `K1A` to `K8B` | The contacts' tracks are 0.15 mm wide for a label of 0.8 A. |
| 14 | note | Y160, Y180, Y140, Y120 | Four hub crystals have one leg of 11 to 16 mm. |
| 15 | note | SW302 (71.15, 59.65) | ALL OFF is the same small button as BOOT and RESET, among the headers. |

## The findings in full

### 1. The core regulators' inductors are the wrong way round

**What is there (measured).** L300, L350 and L400 have pad 1 on `LX_*` and pad 2 on `1V1_*`. The footprint's dot is at pad 1.
So the dot is at LX on all three.

**What it should be.** RP2350 data sheet, section 6.3.8, figure 26 (p. 411): the orientation mark is at the VOUT end.
"Hardware design with RP2350", figure 4 (p. 6): pad 1, with the dot, is `+1V1`; pad 2 is `VREG_LX`.
`gen/rpi_minimal/regulator.json` says the same: L1 pad 1 is `+1V1`. GPiBridge has it that way too.

**Why it matters.** Data sheet, p. 413: "the inductor has to be the right way around to make sure the regulator operates properly especially at
higher output currents and for higher load transients". The hardware guide, p. 6: the field of a wrong-way-round part "interferes with the
regulator output capacitor, which in turn upsets the control circuitry".

**Cause.** `gen/blocks.py`, line 298: `k.two(lib.L_RP, "LX_" + tag, v11)` puts LX on pad 1.

**Fix.** Swap the two nets in that call. The two pads are alike about the centre, so the part turns by 180 degrees and the copper stays as it is.
The correction for JLCPCB (180, by the dot) stays right. Look at the dot in their placement preview.
Add a check: pad 1 of each L_RP is on the 1.1 V net.

**Confidence.** That it is reversed: certain. What it does here: not sure. The guide says such regulators still make about the right voltage.
These chips run at a modest load, so the board may well start. A 1.1 V scope picture under load would settle it, but the fix costs nothing now.

### 2. The same regulators' switching node is cut in two

**What is there (measured).** The pour `regulator LX_*` is filled in two pieces on all three: about 0.2 mm2 at the chip's pin 48 and 1.45 mm2 at the inductor.
The router joined them another way:

| Net | Path |
|---|---|
| `LX_M` | 7.6 mm on the front at 0.15 mm, 1.0 mm on In2, vias at (63.0, 48.9) and (62.3, 48.2). It goes round C300 and R300, 0.12 mm from `AV_M`, by way of (58.95, 46.75) |
| `LX_P1` | 2.0 mm on the front, 3.7 mm on the back, vias at (27.7, 73.25) and (24.1, 73.3) |
| `LX_P2` | the same, vias at (27.7, 96.75) and (24.1, 96.8) |

**Cause.** In Raspberry Pi's layout LX passes between the pads of the two 4.7 uF capacitors. Their land is a special wide one.
C301, C302 and their copies have the ordinary 0402 land, with 0.40 mm between the pads. The pour needs 0.15 mm on each side, so 0.10 mm is left,
under the pour's least width of 0.15 mm. KiCad drops it without a word.
GPiBridge uses `C_0402_RPi_wide` here (0.57 mm between the pads), and its LX pour is in one piece of 2.2 mm2.

**Why it matters.** Data sheet, p. 409: "these guidelines must be strictly followed". Page 411: keep the loops small, "reduce parasitics on the
VREG_LX node", and avoid "anything that might couple noise into VREG_AVDD". At U300 the switching node now runs round the AVDD filter.

**Why the checks passed.** The net is connected, so DRC is content. The check for power nets in one piece does not look at LX.

**Fix.** Use GPiBridge's `C_0402_RPi_wide` for C301, C302, C351, C352, C401 and C402. Delete the routes of `LX_*` from `gen/routes.json`.
Forbid the router these nets. Add a check: each LX pour is one piece, with no track and no via.

**Also here.** The data sheet (p. 412) recommends a second 4.7 uF on the 1.1 V net at pin 23. These have 100 nF only (C303 to C305 and copies).
It also asks for the ground plane to be cut away under LX. In1 is solid under L300 and 93 % solid under the other two. GPiBridge's treatment of this was not compared.

**Confidence.** The cut: certain. The effect: as finding 1. The two faults act on the same loop.

### 3. A USB pair under the centre screw

**What is there (measured).** H5 is a 3.2 mm hole at (62.0, 80.0). On the front, from its centre to the copper's edge:

| Net | Distance | From the hole's edge |
|---|---|---|
| `HC_UP_DP` | 1.82 mm | 0.22 mm |
| `HC_UP_DM` | 2.22 mm | 0.62 mm |
| `PG_3V3` | 2.86 mm | 1.26 mm |

An M3 screw's head has a radius of 2.75 to 3 mm; a washer has 3.5 mm. The tracks are at about (60.6 to 62.8, 81.7 to 82.3).

**Why it matters.** Only solder mask is between them and the screw. A turning head can cut it. Then D+ meets D-, or the standoff.
All of USB 5 to 8 is behind this pair. `PG_3V3` held low also holds the first two hubs in reset.
Even with the mask whole, metal on the pair spoils its impedance there.

**Fix.** Keep all tracks 4 mm from the centre of every hole, on both outer layers. Move the pair and `PG_3V3`, or move H5. Add the check.
Until then: a nylon screw and washer, or no centre screw.

**Confidence.** The geometry: certain. A short on a given board: likely enough not to accept, but not certain.
H1 to H4 have only the ground pour near them.

### 4. Tracks under the USB-C sockets' shells

**What is there (measured).** These lie on the front, at y 144.9 to 146.5, under the metal bodies:

| Socket | Nets |
|---|---|
| J1500 (97.25, 146.85) | `CC5A`, `LED_17`, `CC6B_R` |
| J1600 (115.75, 146.85) | `CC6A`, `LED_16` |
| J1700 (134.25, 146.85) | `CC7A`, `LED_15`, **`ALLOFF_N`** (9 mm) |
| J1800 (152.75, 146.85) | `CC8A`, `LED_14`, `DP8_LVL`, **`ALLOFF_N`** (9 mm) |

The maker's drawing shows the shell flat on the board. It is grounded.

**Why it matters.** Only mask is between. Plugs rock these sockets for years. `ALLOFF_N` to ground turns everything off.
A shorted LED line kills the lights after it.

**Fix.** Bar the front copper under the four shells to all but ground. Move these nets to In2 or the back. `ALLOFF_N` first.

**Confidence.** The geometry: high. A failure: low on any one board. The USB-A sockets J1200 to J1400 also have tracks under them, but stand about 0.7 mm up on plastic.

### 5. The 5 V converter's ground

**What is there (measured).** U210's power ground, pad 9 at (186.21, 122.15), is on a front island of 2.79 mm2 with four vias:

| Via | Drill | Current at 10 A out (my DC solution of the ground) |
|---|---|---|
| (186.21, 121.725), in the pad | 0.2 mm | 2.00 A |
| (186.21, 122.575), in the pad | 0.2 mm | 1.90 A |
| (187.4, 121.25), in AGND, pin 3 | 0.2 mm | 0.82 A |
| (185.68, 124.0), at C233 | 0.25 mm | not noted |

`sim/pi/dc.py` allows 1.4 A in a 0.2 mm via, but it does not look at ground. The RMS current is about 1.3 times the DC (*est.*).
So power current also flows through the analog ground's via.

The 22 uF input capacitors C230, C231 and C232 do not join pad 9 on the front. Each has one via.
Only the 100 nF C233 closes the loop there, by a neck of 0.25 to 0.35 mm.
`tools/check_board.py` checks this converter's 12 V side only, not its ground side.

**The data sheet** (TPS56A37, section 7.4, p. 20-21): wide PGND on the top, joined to the input capacitors' ground, with vias enough at each; AGND joined at one point.

**Fix.** Pour ground on the front from pad 9 past C233 to C231. The `5V_L` sense track at about (187, 124.6 to 126.7) cuts the way; move it.
Put four or more 0.25 mm vias beside pad 9, and two at each of C230 to C232. Keep AGND's via for AGND.
Add the ground side to `LOOPS`, and ground vias to `dc.py`.

**Confidence.** The geometry: high. The harm: moderate. In1 is 0.21 mm below, so the loop stays small and the vias are well cooled. I expect it to work, with more noise and less room at 10 A.

### 6. The four supplies' ground

**What is there (measured).** At U3100 (162.6, 19.0), pads 24, 9 and AGND pin 10 share a front island of 1.9 mm2, with one 0.2 mm via each:
(162.6, 19.625), (164.238, 19.625), (164.238, 19.125). The other three supplies are the same, 25 mm apart in y.
At 20 V and 3 A the via of pad 24 carries 1.37 A average, about 2.1 A RMS (*est.*). The design's own limit is 1.4 A.
The output capacitors' grounds meet it only through In1.

**The data sheet** (TPS55288, section 10, p. 44-45, figure 10-1): rows of vias under the chip on PGND and VOUT; output capacitors close to VOUT and PGND.

**Fix.** Three or four vias along pad 24, more beside pad 9, and AGND's via for itself.

**Confidence.** The geometry: high. The loop is acceptable: C3114 is 1.5 mm away and In1 is near. This is about heat and margin.

### 7. The supplies' thermistor is too far away

**What is there.** TH501 is at (140.2, 60.0). The chips are at x = 162. My thermal model of the board gives, above the room:

| Load | Hottest chip | TH501 |
|---|---|---|
| Supply 2 alone, 4.5 W lost | +76 K | +17 K |
| Three supplies, 4.5 W each | +113 K | +46 K |
| Three supplies, 2.3 W each | +58 K | +24 K |

The firmware trips all sensors at 95 C. In a 25 C room the chip would be far over its 150 C rating before TH501 reads 95.

**Fix.** Give this sensor its own limit, about 55 to 60 C, now, in the firmware. In the layout, move it between supply 2's inductor and supply 3.
Measure chip and sensor on the first board, then set the limit. Several supplies at 60 W want a fan.

**Confidence.** The distance: certain. The temperatures: a model with 10 W/m2K on each side; take them as good to a third. The conclusion survives that.
The higher loss is pessimistic; the data sheet's efficiency suggests about half.

### 8. The supplies' labels are beside the wrong terminal

**What is there (measured).** "SUPPLY 1 / 0.8-20V 5A 60W" is at y 31.1 to 34.9. Supply 1's barrel jack is at y 23.1 to 32.1, and its screw terminal is above that.
Supply 2's screw terminal starts at y 33.7. So "SUPPLY 1" is level with the start of supply 2's terminal. It repeats every 25 mm. The top terminal, J3101, has no name near it.

**Why it matters.** These outputs go to 20 V. A user who takes the nearest name wires a 3.3 V board to the next supply.

**Fix.** Put "S1" to "S4" beside each terminal and each jack, or a line between the supplies with the name in the middle of its own part.

**Confidence.** High on the places; the misreading is my judgement.

### 9. Two capacitors of each supply reached through the board

**What is there (measured).** C3115, 4.7 uF on VCC at (159.75, 14.65): 2.3 mm of 0.15 mm track, a via, 0.8 mm on the back, a via.
C3107, the second bootstrap: two vias and 1.3 mm on the back. The same on all four supplies.
That adds 2 to 3 nH (*est.*). The data sheet wants both close to the pins.

**Fix.** Join C3115 on the front; the gap is 0.6 mm. Bring C3107's track to the front if there is room.
**Confidence.** High on the geometry, low on any visible effect.

### 10. The words about the XT60

The back says: "into the yellow XT60: + is the right pin seen from the front."
Measured: + is pad 2 at (132.1, 8.5), ground is pad 1 at (124.9, 8.5). From above, + is on the right. Looking into the plug, it is on the left.
"Seen from the front" can mean either. Q200 blocks a reversed supply, so nothing burns.
**Fix.** "+ is marked beside it on the front", or "+ is at the flat side". The marks on the front are right. **Confidence.** High.

### 11. Names away from their sockets

"QWIIC 1" and "QWIIC 2" are at x = 23.8. Their sockets J720 (3.1, 111.3) and J721 (3.1, 119.4) are at the edge.
"CONTROLLER" stands only under the lower of its two sockets, at (10.1, 137.7).
**Fix.** Put the names beside the pin labels, x about 9 to 12. **Confidence.** High.

### 12. The pair to hub C

`HC_UP` is about 126 mm long, the longest on the board. Its legs are apart for 10 to 13 mm, by up to 4 mm, about (120 to 127, 90 to 94).
`HC_UP_DP` alone goes to the back for 2.5 mm, from (42.0, 50.6) to (44.2, 49.8). Its nearest ground vias are 1.1 and 2.2 mm away.
The pair stays over solid ground elsewhere. I expect it to work. It is the first pair to look at if USB 5 to 8 drop to 12 Mbit/s.
`FABRICATION_NOTES.txt` says the longest pair is 60 mm; this one is twice that, so correct the note.
**Fix.** Route it again with finding 3, legs together. **Confidence.** Medium.

### 13. The contacts' tracks

`K1A` to `K8B` are 0.15 mm wide and 3 to 7 mm long. GAQY212GS is rated 0.8 A, and so is the label.
By the IPC-2221 formula 0.8 A warms such a track by about 20 C. That is allowed, but the track is the weakest part, and nothing limits a user's current.
**Fix.** 0.4 mm wide. There is room. **Confidence.** High.

### 14. The hub crystals

The long leg: `HA_XO` 15.9 mm, `HC_XO` 16.3 mm with 3 mm on In2, `HS_XO` 11.6 mm, `H0_XO` 10.6 mm. The short legs are 5.4 to 6.7 mm.
Each long leg adds about 1 to 2 pF to one side (*est.*). `HC_XO` runs within 0.6 mm of `UNLOCK8` for 5 mm; that line is quiet.
They should start. **Fix.** Shorten them if the hubs are routed again. **Confidence.** Medium.

### 15. The ALL OFF button

SW302 at (71.15, 59.65) is the part a person reaches for in trouble. It looks like RESET at (73.35, 46.3) and BOOT at (60.2, 59.5), and stands among headers with wires in them.
**Fix.** A larger or coloured cap, or a place at an edge. **Confidence.** A judgement.

**Smaller still.** `LED_9` passes on the front under the 25 A fuse F200 (132.5, 15.4). `EN_SUP1` runs 8 mm between the pads of supply 2's inductor L3200 (153.6, 44.6). Move both if convenient.

## Checked and found right

| What | How | Result |
|---|---|---|
| Ground return of 20 A | A finite-difference solution of the ground copper on five layers, at 70 C | 9.4 mV at the most over the board. The holes in In1 and In4 under the input's via fields do no harm. The measuring headers' ground pins agree within 1.2 mV |
| Supplies' input loops | Islands and vias by script | Closed on the front. Compensation, limit and mode parts within 2.5 mm of the pins, away from SW2 |
| 3.3 V converter U220 | The same, and its data sheet | Loop on the front, feedback 2.1 mm, bootstrap 0.8 mm. Two ground vias are enough for 1.4 A |
| 12 V input | Pours, pads | Q200 and Q201 on wide pours with many vias, TH502 between them. U200's pad has no net, as its sheet demands |
| Fuses' timing parts | Track lengths at all 20 | ILIM 0.7 to 0.9 mm, dV/dt 0.8 to 1.2 mm, timer 1.2 to 1.3 mm |
| Port USB pairs | Lengths, coupling, plane below | 30 to 56 mm, over 97 % together, In1 whole below |
| Hub bias resistors | Lengths, neighbours | 2.0 to 3.3 mm, beside quiet nets only |
| Isolation | Every layer in the gap | No bench copper on any layer in x < 24, y 37.45 to 58.55. No screw near |
| Connectors | Against the makers' drawings | Pin order, overhang and spacing right. Ordinary plugs fit side by side |
| Header and terminal labels | Each label against its pad's net | All right: volts in, contacts, SWD, UART, Qwiic, terminals, J200 |
| Two-pin diodes, BAT54C, electrolytic capacitors | Each pad against its net | All right. The protection arrays (SRV05-4, USBLC6, PESD24VF1BL) were not checked this way |
| Analog inputs | Tracks and neighbours | 3 to 12 mm, solid ground below. AIN16 runs 2.1 mm beside a chip select |
| Assembly | Overlaps, edges, paste areas | No courtyards overlap. Nothing but connectors within 2.5 mm of the edge. Paste on the large ground pads is reduced to between a half and three quarters. Rails and fiducials are JLCPCB's to add, with a remark on the overhangs |
| Ground islands | A via in each | None without |

The converters' heat, by my model: the 5 V converter about 35 K/W, +62 K at 8 A and +86 K at 10 A. One supply at 4.25 W: +81 K. All four: up to +134 K. The last is pessimistic, but it is why finding 7 matters.

## Not checked

- The checks you said not to repeat: DRC, parity, the isolation gap's size, USB skew, bypass distances, DC drop of the power nets.
- The chips' pin-1 marks and the 21 LEDs' turn, except by JLCPCB's placement check in the release.
- Heat in the twenty fuses and eight contacts, by the thermal model.
- The capacitance of the crystals' tracks, by a field solver.
- Screwdriver and finger room beside the tall capacitors, except by plan view.
- Tombstoning, part by part.
- USB signal quality by simulation; radiated noise.
- The changes made to `hardware/` after the frozen copy, except findings 1 to 3.
