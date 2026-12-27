# BenchPower rev A: a review from the concept to the pads, before the order

Claude Opus 5.6, 2026-12-26, commit `bccf7f8` with the order files of 16:08. It designed the board, so this is no independent look ([`RUN.md`](RUN.md)). What was new
this time: the 26 files of the shared guide that apply, read whole and asked of this board; what five other boards' reviews found the same day; and the mechanical side.

## 1. Verdict

**Order it. No fault was found that stops the order,** and none that would keep a board from working.

- **One line of the order form was wrong: "Bake Components" must be Yes (F1).** Whoever orders with the files of 16:08 sets it by hand.
- **Six small improvements of the board are drawn, built and checked in a copy** (F2, F3, F4, F7, F9, F12), and wait for Jason's yes. They need new order files. *(In the board since that evening, with order files of 22:03: section 7.)*
- The current monitors (INA226) are still missing at JLCPCB, so there is time for them.

## 2. Findings

| # | Severity | Where | Finding | Evidence | Fix |
|---|---|---|---|---|---|
| F1 | major for the order, none for the design | order notes | **"Bake Components: No", though the 21 status lights of each board are moisture level 5a:** 24 hours out of their bag. The maker asks for a day at 70 to 75 C before soldering. Damp parts crack inside in the oven, and a dead light darkens all after it in the chain | WS2812B-2020-V6 data sheet, 2.2 and 2.3. All other levels looked up are 1 or 2 | Yes, about $8. `mfg/order_form.py` holds the row to the parts now, with a planted fault |
| F2 | minor | board | **No fiducial marks,** and the board has eight ball grids of 0.4 mm. The table of gates had a row "Fiducials, paste", answered for the paste only. JLCPCB sets marks on its rails, and GPiBridge (0.4 mm QFN) was assembled so | `docs/GATES.md`; JLCPCB's page on fiducials | In the copy: three in an L, four beside the ball grids, 1 mm in 2 mm openings; `check_board.py dots`, with a planted fault |
| F3 | minor | FB100, C100 | **A PC's cable pushed in live rings the PC side's 5 V to between 5.3 and 6.9 V;** the isolator bears 6.5. The bead does not damp it, it saturates. An estimate over four cables and the parts' corners. ST's clamp at the socket is left out of it, which makes it worse than the truth | `work/pcplug.py`, `work/pcplug.txt`; ADuM3165's table of limits | In the copy: 0.47 ohm (C326953) in the bead's place, 5.2 to 5.7 V. The bead has up to 0.45 ohm as well, so nothing is lost at a low supply. My first cure, 10 uF for C100, gives 6.2 V and makes 10.1 uF on the PC's 5 V, over the 10 that USB allows: `firmware/emu/rules.py` refused it |
| F4 | minor | inner layer 3 | **The 12 V plane (20 A) comes within 0.2 mm of the wall of three screw holes,** the 3.3 V plane of the other two. It is JLCPCB's least, and a steel screw goes in | `work/holes.py` | In the copy: 0.5 mm on every layer |
| F5 | minor | mechanics | **The edge with the USB sockets is 191 mm long between its screws.** 10 N on a plug bend it 2.7 to 4.3 mm, 680 to 1080 microstrain; ceramics are at risk from about 1000. The right edge: 1.1 to 1.7 mm, up to 800 | `work/bend.py`, an estimate (simple beam) | Rubber feet under both edges, 10 mm like the columns: in `bringup/BRINGUP.md` and the shopping list. With three feet: 270 |
| F6 | minor | USB 5 to 8 | **A port's lock may stay open after its supply stood high while the port was off:** the comparator lets go only under 5.02 to 5.37 V, the supply may stand at 5.25. The data sheet does not say whether it remembers while the fuse is disabled. Nothing breaks: the port trips (`FUSE`) until the supply has been under 5.0 V | TPS25947 data sheet, thresholds 1.20 and 1.09 V; DroneSAR met the same chip's property | `docs/COMMANDS.md` says what to do. The bring-up writes down which it is and proves the cure. Both answers are simulated: the simulated board forgets, the emulated one remembers. That difference showed that my first bench step would have stopped the bring-up of a good board |
| F7 | note | print | "3A or SUP1" beside USB 5 to 8 says neither 5 V nor that it can be 20 V (known since 2026-12-24) | the front, looked at | In the copy: "5V 3A / SUP1 20V" |
| F8 | minor | order notes | The USB-C sockets' shell legs stand in plated slots without paste. No note asked for soldering them, and they are what holds the socket | the paste layer; `USB_C_Receptacle_HRO_TYPE-C-31-M-12` | Asked for in the remark and in `ASSEMBLY_NOTES.txt` |
| F9 | note | ground | The ground pours reach up to 23 mm from the nearest ground via (lower right corner); 40 % of them are more than 4 mm away. Nothing here is radio, but receivers stand on the same bench | `work/gndfar.py` | In the copy: 137 vias, wherever both outsides are ground and none was within 6 mm. The farthest point is 13.8 mm away then (beside the middle screw), 13 to 19 % are over 4 mm |
| F10 | note | checks | `tools/plotted.py` judged several lands with one number together: a covered leg of two passed (BenchRF found it). No land was covered | its new planted fault | Each land by itself |
| F11 | note | print | The front does not say that the barrel jacks are centre positive; the back does | the front, looked at | Rev B |
| F12 | minor | USB-C sockets | **Under the front edge of each socket's grounded steel shell runs the socket's own copper, with only solder mask between:** 2.1 mm2 of the port's power at USB 5 to 8 (up to 20 V), where its two pairs of pins are joined, and D-; at the PC's socket D+ and D-. `check_board.py shells` leaves out the socket's own nets, so it said "ok". BenchRF found it on its board that afternoon; GPiBridge, built, has D- there and works | `work/under_shell.py` | In the copy: silkscreen ink over it, a second layer; `tools/plotted.py shell`, with a planted fault |

## 3. What the copy changes

The patch is [`patches/board.patch`](patches/board.patch). Compared with the board of the order files (`work/same.py`):

- all 9225 tracks and all 3753 vias are where they were; 137 ground vias are new (F9);
- one part of 1080 is another one: R102, 0.47 ohm, on FB100's pads;
- seven fiducials, ink under the five USB-C sockets, four labels, about 20 small reference texts moved or gone;
- the pours are smaller by up to 67 mm2 of 27,000 a layer, round the dots, the screws and the new vias;
- 136,933 holes a square metre, still under 150,000.

Every stage of `build.py` ran on the copy and passed: 46 design checks, the circuit model, the drawing against it, 272 tests on the simulated board, 280 on the emulated chip wired by the copy's own netlist, KiCad's rules with nothing left,
`check_board.py` with the new question about the dots, current and drop in the copper, and the order files with the new question about the shells; each with its planted faults found. The last check needed two corrections of its own after the files were made
(slivers of 0.03 mm2 between two pads, and a planted fault put in upside down) and was run again on those files. The printed date is still 2026-12-23; it changes when the copy goes into the board, and the whole build runs again then.

## 4. Checked and found right

- **The concept** against what the unit is for: one cable to the PC, everything behind the isolator, every output off without firmware, outputs that hold when the PC goes. Nothing to change.
- **Pins:** LM74800, TPS55288, TPS56A37, TPS259474L, TS5USBC402 and ten kinds of connector, from the figures in their data sheets to the placed pads.
- **Supply pins:** every chip's capacitor within 0.3 to 1.6 mm, but the TPS55288's 22 uF at 4.6 mm (its 100 nF is at the pin) and the expanders' at 1.1 to 5.3 mm (`work/decouple.py`). Ratings against the nets: right.
- **Pads and holes:** solder mask 0.14 mm between two nets' openings and 0.093 mm to other copper, by two programs; via rings 0.075 mm, pins' rings 0.15 mm or more; unplated holes 0.20 mm from copper at the least; copper 0.325 mm from the edge outside and 0.5 inside; 132,367 holes a square metre, under JLCPCB's 150,000 (`work/near.py`).
- **Mechanics:** nothing of another net within 4.16 mm of a screw hole's middle on the outsides; no part but connectors within 3 mm of the edge; connectors stand out 0.44 to 1.35 mm, the XT60 7.9 (`work/mech.py`). Under the USB-A shells run tracks, and the shell stands 1.28 mm above them (`work/shells.py`).
- **Stock,** asked at 16:54: enough of everything but the INA226AIDGSR (C49851), which is being sent in.
- **The guide's other rules:** [`work/rules.md`](work/rules.md).

## 5. Remarks of earlier reviewers that nobody had acted on

RabbitEars' session suggested reading the tables of old reports again, not only their numbered findings. Two of Astra's side remarks of 2026-12-23 were right and had been passed over: "not a [...] local fiducial plan" (its E2;
here F2) and the narrowest web of mask, 0.09 mm (its D6), which was found again and mended only on 2026-12-26. The rest of its tables, read again, holds nothing open that `../README.md` does not answer.

## 6. Not checked

- Nothing is measured: no board exists. Loop stability, temperatures, the eye of the USB pairs and F3, F5 and F6 are the bench's.
- How JLCPCB's machine turns the eight data switches and the three small coils: only their placement preview shows it.
- The bending is a beam's arithmetic, not a model of the board with its parts.
- The guide's files on routing programs, simulation, firmware and the bench were not read again. *(Read that evening, section 7.)*

## 7. Afterwards: the six improvements in the board, and how it was shown that they break nothing

Jason, 21:51: "Yes, put the improvements in, but be sure they don't break anything". The patch of section 3 went into the board, with three changes:

- **The four small marks stand elsewhere,** by 1 to 3 mm: at their first places they had pushed eleven parts' names off the print, U1803's among them, which the assembly remark names. Eight resistors and capacitors have lost their printed name now, two others have gained one; the assembly drawing has all of them.
- **Tracks and vias are forbidden round each mark,** and `tools/plotted.py marks` asks the Gerbers for whole discs without a net's name (two boards had been bitten that day). Two planted faults more: 22.
- **The printed date** is 2026-12-26.

**What came and went,** from the plotted files alone, the order files of 16:08 against those of 22:03 ([`work/before_after.py`](work/before_after.py)):

| | |
|---|---|
| Tracks, vias, pads, holes | none gone, on any layer; new: 137 ground vias, seven marks. The pads of FB100 are R102's |
| Pours | none in more pieces than before; the greatest loss 67 mm2 of 11,954 (12 V) |
| The new vias | 0.33 mm or more from every other net, 1.4 mm from the nearest track of a USB pair |
| Parts list, placement | one line: R102, 0.47 ohm, C326953, 85,030 in stock, in FB100's place |
| Outline, unplated holes, mask and paste of every other part | the same |

- **Every stage of the build ran again and passed:** 272 tests on the simulated board, 280 on the emulated chip, KiCad's rules with nothing left, 22 planted faults of 22 in the plotted files. A second program (ECP5-white-rabbit's `mask_dams.py`) finds no fault in the mask.
- **Drop and heating of every power path are the same to the digit** (`docs/COPPER.md`), and so are the hottest chip, 110 C, and the eight USB eyes.
- **The resistor bears its pulse:** 4 to 7 A for a few microseconds, 35 to 55 uJ, 3 K in its film (estimate, [`work/pulse.py`](work/pulse.py)). In use 28 mV and 2 mW of 100.
- **The rest of the shared guide was read:** kicad, firmware-and-gateware, at-the-bench, router-and-closure whole or nearly, most of generators-and-build and circuit-and-system; of field solves, analog, RF, FPGA tools, agent-ops and working only the rules' titles. Nothing in them asks for a change of this board.

`patches/board.patch` is the patch as the review left it, with the marks at their first places; the board's own files are the truth.
