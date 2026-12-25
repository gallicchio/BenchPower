# Design review of BenchPower rev A: the brief for a reviewing model

**Only files count. Nothing you say in the chat will be read or kept: your review exists only if it is a file in your own directory.
Making that directory and writing into it is required. It is not a change to the project.**

Your report is `design_reviews/<your directory>/REPORT.md` (section 1 says how to name the directory).

- **Write the report's skeleton first:** the headings of section 9, a provisional verdict and an empty findings table.
- **Write each finding into it the moment it is verified,** before the next check. A run can end at any moment, and only what is in the file counts.

You review the whole board, top to bottom: the idea, the circuit, the layout, the firmware, the bench tests and the order. The board has **not been
ordered**, so anything can still change. Written 2026-12-23 for one model working as an agent with a shell and file access, on the machine **bell**, in
`~/pcbs/BenchPower`. Elsewhere, clone <https://github.com/gallicchio/BenchPower>, read section 2 as a list of what is needed, and get the data sheets by
`docs/DATASHEETS.md`.

---

## 1. Your directory, and the only place you write

1. **Name it** `design_reviews/<YYYY-MM-DD>_<Model-Version>/`, e.g. `2026-12-24_GPT-6.3-Astra`: today's date, then your model's name and version in
   letters, digits, dots, hyphens and underscores.
   - Use the name that the person who started you gave you. If nobody told you, write what you believe you are, and say in `RUN.md` that it is not
     confirmed: models have signed with another model's name before.
   - If it exists already, add `_r2`. Never write into a directory you did not make, unless it was made for you and named to you.
2. **Write `RUN.md` first:** your model and version and how you know them; the program that runs you and its settings; the start time; the commit you
   review (`git -C <your clone> log -1 --format='%h %ci %s'`).
3. **Every file you create or change is inside your directory.** Everything else is read-only: this project, the other boards in `~/pcbs`, the other
   reviewers' directories, your home directory's settings. In the main project run no `git` command that writes, and no script (even reading it with
   Python leaves `__pycache__`). Your scratch space is in your directory too, not `/tmp`.
4. **Run the project's scripts only in your own clone.** They write into the tree they run in. Set up once:

   ```
   M=~/pcbs/BenchPower; D=$M/design_reviews/<your directory>
   git clone -q --no-hardlinks $M $D/project && cd $D/project
   mkdir -p build firmware/.deps $D/work/big/tmp $D/patches
   ln -s $M/datasheets datasheets                                    # read only: never write through a link
   for x in pico-sdk pico-sdk-2.3.0 debugprobe bootrom.bin; do ln -s $M/firmware/.deps/$x firmware/.deps/$x; done      # else the builds fetch them from GitHub
   cp $M/tools/jlc_cache.json tools/; cp $M/mfg/jlc_footprint_cache.json mfg/          # JLCPCB's answers, for work without a network
   export TMPDIR=$D/work/big/tmp OMP_NUM_THREADS=6                   # in every shell
   ```

   The clone is yours to change: try a value, move a part, break something to see whether a check notices. Say so in the report.
5. **The layout of your directory:**

   | Path | What goes there |
   |---|---|
   | `RUN.md`, `REPORT.md` | who, what and when; the review |
   | `work/` | your scripts, logs and small results, so that a reader can run them again |
   | `patches/` | each fix you propose, as a `git diff` made in your clone; never applied to the main tree |
   | `project/`, `work/big/` | your clone; anything over 300 kB. Git ignores both |

6. **Your directory will be published.** No data sheet text, page images or crops: cite the page and the table. Paths as `~/...`. Nobody's personal details.
7. **Stay independent.** Read nothing else in `design_reviews/` until your report is written: not the other reviews, and not its `README.md`, which
   says what they found. The same goes for what others have made of them: in `CLAUDE_CODE_CHAT.md` stop at "Prompt 9" (after it, read only the owner's own
   words, in the lines that begin with ">"), pass over the row "Reviews" in `PLAN.md` section 7, and in `~/pcbs/ai-pcb-design` any lesson that names BenchPower.
   Comments in the code say why a thing is as it is now; if one names a fault that was found, judge the present state afresh. Say in `RUN.md` what you saw.
8. **The author changes no board or circuit file while a round runs.** Review your clone's commit.
9. **Switch nothing on.** `bell` is the lab's shared bench PC: do not open its serial ports, instruments or mains switch.

## 2. The machine and its tools

bell has 32 cores and 122 GB, shared with other people's long jobs. Its disk is nearly full: keep your directory under 3 GB.

| Tool | How to run it |
|---|---|
| KiCad 10.0.7, no window | `~/.local/kicad10/AppDir/AppRun kicad-cli ...`; its Python with `pcbnew`: `~/.local/kicad10/AppDir/AppRun python3.11 script.py`. `tools/kienv.py` finds both |
| A Python with NumPy, SciPy, shapely, matplotlib, Pillow | `~/.local/micromamba/envs/em/bin/python` |
| System Python 3.14 with NumPy and SciPy | `python3`: the generator and the checks |
| `arm-none-eabi-gcc`, `cmake`, `gcc`, `pytest` | the firmware, for the board and as a simulated board |
| `pdftotext`, `pdftoppm`, ImageMagick | reading data sheets and the schematic's PDF. **Look at a drawing as a picture:** pin tables and land patterns come out of `pdftotext` scrambled |

**SPICE** is the libngspice that comes with KiCad (`sim/spice/deck.py` calls it); **openEMS** is in the scientific Python (`sim/field/`; a solve takes minutes to an hour). Commercial
solvers are not there. **Install nothing.** Say what you could not check and with what tool you would.

| Command, in your clone | It writes | Time |
|---|---|---|
| `python3 build.py` | everything below, steps that do not need each other side by side | 15 min |
| `python3 build.py --only model` (after `values` and `library`) | `build/model.json`, `docs/MODEL_CHECKS.md`, `docs/LAND_CHECKS.md` | 10 s |
| `python3 build.py --only schematic` | `hardware/*.kicad_sch`, `hardware/checks/{erc.json,netlist.net}`, the firmware's tables | 20 s |
| `python3 build.py --only board` | `hardware/BenchPower.kicad_pcb` from `gen/routes.json`; every check of the board, and each check's planted fault; `docs/COPPER.md` | 7 min |
| `python3 build.py --only firmware` | `firmware/build*/`, 214 tests; the bench's tests on the simulated board | 1 min |
| `python3 firmware/build.py --emu` | the compiled firmware on an emulated chip and board (`firmware/emu/`) | 5 min |
| `python3 -m pytest -q sim/test_sim.py` | SPICE and heat, each with a fault planted | 2 min |
| `python3 build.py --only release` | `mfg/release/`: gerbers, parts list, placements, the checks, the cost. Not in git: make it to review it | 5 min |
| `python3 tools/readme_figures.py` | `docs/images/`, the schematic's PDF; needs Blender and FreeCAD | 8 min |
| `python3 tools/plot_board.py ...`, `python3 tools/silk_marks.py` | pictures of the copper by layer; which parts have no mark for pin 1 | 1 min |
| `python3 tools/route.py` | `gen/routes.json`, from nothing. Needs the router (`tools/ROUTER.md`) | 30 min |

- Run long jobs as `nice -n 19 ionice -c 3 ...` on 6 cores at most. Keep their PIDs in `work/pids.txt` and stop only your own, by PID.
- **The network:** when `start_reviewer.sh` started you there is none, neither for the shell nor for a web tool. Work from `datasheets/`
  ([`docs/DATASHEETS.md`](../docs/DATASHEETS.md) lists it) and say in section 7 of the report what you would have looked up. With any other agent you may read
  public pages. Without a network two lines of `docs/LAND_CHECKS.md` change in your clone (parts of which EasyEDA has no pattern). **Send nothing of this project anywhere:** no uploads, no design pasted into a form.
- `datasheets/` (not in git) has the makers' PDFs; `docs/DATASHEETS.md` says what was read in each.

## 3. The board, and the claim to break

**BenchPower does with software what a hand does at a lab bench:** plug and unplug a board's USB, switch and limit its power, ramp a supply gently, press its
buttons, and read voltage, current and power everywhere. It exists to let an AI agent bring up boards with nobody in the room, so **what it does when a
board, a program or a person does something wrong matters more than what it does when all is well.**

- **200 x 150 mm, six layers** (JLC06161H-7628), 1080 parts, all on the top, assembled by JLCPCB.
- **One USB cable to the PC,** through an ADuM3165 isolator, then four USB2514B hubs in a tree.
- **Twenty power cells:** a TPS259474L electronic fuse, a shunt, an INA226 whose alarm pulls the fuse's enable low. Eight on 12 V, eight on the USB ports, and
  four more that put a programmable supply on a USB-C port's VBUS.
- **Four programmable supplies,** TPS55288 buck-boost, 0.8 to 20 V, 5 A, 60 W. **A 12 V, 20 A input** (XT60, fuse, LM74800 with back-to-back MOSFETs), 5.1 V at 8 A
  (TPS56A37), 3.3 V at 3 A.
- **Data switches** (TS5USBC402) that cut or exchange D+ and D-; CC pull-ups by command; 16 voltage inputs (two ADS131M08); 8 photo-relay contacts; 2 Qwiic
  buses; an RGB LED at every outlet.
- **An RP2354A drives it** through five I2C expanders. Two more RP2354A are debug probes.
- **All of it is made by scripts** in `gen/`: read them as well as what they make. `AGENTS.md` says where each thing is decided.

Read in this order: `README.md`, `docs/BenchPower_schematic.pdf` (page 1 is the block diagram), `PLAN.md`, `docs/DESIGN_NUMBERS.md`, `docs/COMMANDS.md`,
`docs/DATASHEETS.md`, `bringup/BRINGUP.md`, `sim/README.md`, `firmware/emu/README.md`. `CLAUDE_CODE_CHAT.md` has every request of the owner, Jason (section 1, rule 7, says how
far to read in it).

**The claim to break.** Order 5 boards, 2 assembled, from `mfg/release/`. Then:

1. They power up from a 12 V, 20 A supply, enumerate through the isolator, take their first program over the one cable, and harm nothing connected to them.
2. Every supply pin is inside its data sheet's range in every state, and every pair arrives the right way round.
3. **Every output is off** with a blank controller, in reset, in its boot loader and with a hung program (then: as it was), and the "all off" button works in each.
4. Every USB port runs at 480 Mbit/s through its data switch, both ways round, at 2 A (USB-A) or 3 A (USB-C).
5. Each limit trips as set, in hardware, in a few hundred microseconds. A board that shorts an output, puts 20 V on VBUS or CC, or shorts its 5 V to D+ or D-, loses nothing here (what more it can do: `PLAN.md` section 4).
6. No programmable supply above 5.9 V reaches a USB-C port that was not unlocked by a command that names it.
7. The four supplies give 1.1 to 20 V at up to 5 A and 60 W, and down to 0.8 V with a little less. All that the input's 20 A allow at once stays inside its temperature in a 25 C room without a fan.
8. Nothing on the bench's side comes within 5 mm of the PC's copper.
9. JLCPCB can build and assemble it from the files as they are, for about $1,035.
10. Nothing blocks the order.

## 4. What every reviewer must do

LLM reviews have missed these before, on boards that were then dead, though each was plain in the netlist and the data sheets. Do them **from the data
sheets themselves** and put the tables in the report. "The model's check passes" is not an answer: `gen/lib.py`'s tables were typed by a model too.

1. **Every power pin of every IC, by voltage:** pin number, the data sheet's name for it, the range it needs with page and table, the rail on it
   (`hardware/checks/netlist.net`), the rail's own range, the verdict. Every VDD, VCC, reference, regulator input and output, and pin fed by an internal regulator.
2. **Every pair and every ordered set, end to end:** D+ and D- from the PC's jack through the ESD array, the isolator, each hub (its downstream ports can be exchanged by
   straps) and each data switch to each jack, both ways round; SWD and UART to the debug sockets; SDA and SCL of both buses at every chip; the ADCs' SPI; the LEDs' chain; the
   multiplexers' channel numbers against the firmware's tables.
3. **Every connector and every IC's pad 1, from the placed pads,** against the maker's drawing with its viewpoint stated: XT60 (which pin is +), barrel jack, screw terminal,
   USB-A, USB-C, the 3-pin and 4-pin JST-SH sockets, the photo-relays, the MOSFETs, every electrolytic, diode and LED.
4. **Every state the board can enter by itself:** 12 V without USB; USB without 12 V; a blank controller; reset; its boot loader; a hung program; the PC asleep or
   gone; a brown-out of the input; the over-voltage cut-off. For each: what every output, every enable and both I2C buses do.

## 5. What has been checked, by which script, and what each one skips

| What | Script | It cannot see |
|---|---|---|
| values against the data sheets' equations, with their spread | `gen/design.py` | an equation or a table row read wrongly |
| levels, supplies and loads in five power states; shared I2C addresses; nothing but the isolator across the barrier; every enable rests low; the core regulators' coils the right way round; no way from a live board's signal pins into the rails of a unit that is off | `gen/model.py`, `gen/build_model.py` | limits typed wrongly in `gen/lib.py` |
| the pin tables against KiCad's symbols | `tools/check_pins.py` | parts that KiCad does not have: it names them |
| footprints against JLCPCB's own land pattern of the ordered part | `tools/check_lands.py`, `mfg/footprint_check.py` | a pattern that both have wrong; the body's outline (the barrel jack's was 2.35 mm off until 2026-12-23) |
| the schematic against the model, pin by pin; ERC | `gen/draw.py` | a fault in the model itself |
| design rules, unconnected items, parity with the schematic | `tools/drc.py --parity --strict` | a rule that is too weak: read `hardware/BenchPower.kicad_dru` and the `.kicad_pro` |
| barrier, pairs' lengths, bypass capacitors, power nets in one piece, converters' loops, sense lines, the board's edge, the core regulators' switching copper, every pad's net against the model, joints between tracks, tracks under screw heads and under the USB-C shells; the pours in the file are what KiCad fills under the project's rules | `tools/check_board.py`, `gen/board.py` | a capacitor's path to ground |
| voltage drop and heating of the copper that carries amperes, every outlet and supply (68 rows) | `sim/pi/dc.py`, `docs/COPPER.md` | the parts' own heat, and copper heated by them |
| the 21 USB links from chip to plug, in three dimensions (15 solves; repeated copper once), with an eye | `sim/field/` | the jitter that the isolator and the hubs add; a hub's own capacitance (its sheet gives none: 5 pF, and 10 at the most); any cable |
| switching loops and overshoot, control loops, shorts, the 12 V input, both I2C buses, SPI, crosstalk, heat | `sim/spice/`, `sim/thermal.py` | whether the models are right: `sim/README.md` says what each rests on. Nothing is measured |
| the firmware on a simulated board, 214 tests, 104 of them planted faults | `firmware/build.py --test` | the RP2350's own hardware layer, and all timing |
| the compiled firmware on an emulated RP2354A, wired from the netlist, with each wire cut in turn | `firmware/build.py --emu`, `--cuts` | what the emulator's models of the chips have wrong; the analog side |
| the bench's own tests, rehearsed on the simulated board | `bringup/run.py --sim` | what the simulated board does not model |
| codes, stock, values, packages, rotations | `mfg/make_release.py` | a rotation that JLCPCB's drawing itself has wrong |

**Only computed, never measured:** all of it. **Only read, estimated or not checked at all:** EMI; ESD beyond the parts' ratings; jitter added up over an isolator, two hubs and a switch; how the
firmware behaves on real silicon. **A model can be wrong in the same way as the design it checks:** the simulations were written by the board's author. Recompute what matters with your own.

## 6. Known or decided: do not spend time finding these again

- **Jason chose:** eight 12 V outputs of 3 A, 8 A in all; four supplies of 60 W; barrel jacks centre positive on all twelve and a screw terminal beside each supply; 16 inputs
  and 8 contacts; 12 V, 20 A in; outputs hold when the PC goes away; two probes.
- **Everything at once asks 406 W of a 240 W input.** The firmware keeps the sum of its promises inside 20 A and refuses the rest.
- **The USB-A sockets are rated 1.5 A** and the ports go to 2 A when asked.
- **The PC, the isolator and hubs use four of USB's five levels:** BenchPower plugs into the PC, not into a hub.
- **550 uF stand on the 5 V converter,** more than its table; the bench looks at the load step.
- **The programmable supplies are switchers,** with their ripple; a quiet analog rail is not this board's job.
- **The isolation is rated 3.75 kV as a part;** the board claims 60 V until it is tested.
- **The USB ID is pid.codes' test ID** until they answer.
- **No fan:** `sim/thermal.py` says that all the budget allows keeps every chip under 115 C in a room of 25 C; the firmware trips on three thermistors, the bench measures it.
- **The pairs to hub A and hub C run side by side for 21 mm:** 1.5 % of the signal by a field solve.
- **A fat barrel plug and the screw terminal's plug of the same supply touch** by 0.4 mm: they are two ways to one output.
- **20 V on D+ or D- may cost the data switch,** and more than 22 V on an output is not survived: `PLAN.md` section 4.
- **A USB-C port gives 5 V with nothing attached:** it is a bench. What it offers on CC and its limit are two settings.
- **5 A only from 1.1 V up,** and the jack is 50 mV under the set voltage at 5 A.
- **`*TST?` cannot measure the 3.3 V rail,** which is the ADC's own reference.

You may still challenge any of these, with a number that shows that its cost is higher than the project thinks, or with a cheap fix.

## 7. What to attack: answer each by its number

In the order of what a mistake would cost. The most valuable finding is one that would leave the boards dead, damage a board under test or the PC, or make a
reading or a limit wrong without anyone noticing. If you can run sub-agents, the groups split cleanly.

**A. Would it be dead, or do harm?**
- **A1. The 12 V input.** Plug in live, reversed, at 15 V and at 24 V; a supply that folds back; inrush into 2.4 mF; the MOSFETs' operating area; the fuse against the MOSFETs and the
  copper; what a short on the 12 V bus does. (`gen/blocks.py`, the power sheet)
- **A2. The rails.** 5.1 V and 3.3 V: start order, load, compensation, ripple, heat; what is powered through what while a rail is missing.
- **A3. The controller.** The RP2354A's minimal circuit three times against Raspberry Pi's hardware guide: core regulator, coil and its direction, crystal, BOOT, RUN, USB, the flash inside.
  Can the first program be loaded into a blank chip over the one cable, through isolator and hub? Into the probes?
- **A4. The hubs and the isolator.** Straps, reset timing, crystals, RBIAS, over-current inputs, VBUS detect, suspend; the isolator's speed strapping, its supplies and its clock.
- **A5. "Off" with no firmware.** Walk every enable from the expander's pin through its pull-down to the fuse or converter in every state of section 4.4. What if 3.3 V is up and 5 V is not?
- **A6. The interlock.** Every way a supply above 5.9 V could reach a USB-C port: the OVLO divider's spread, its MOSFET, a stuck expander, a wrong port number in the firmware, both
  fuses closed at once.

**B. Does it do what it is for?**
- **B1. A power cell,** from command to trip: shunt, INA226 range and alarm, the diode into the enable, the fuse's own limit, latch and re-arm. How fast, how accurate, what does it do
  on a board's inrush? Does each of the twenty have the right shunt, address and limit?
- **B2. A programmable supply** at 0.8 V and 5 A, 20 V and 3 A, 12 V in and out: inductor current, limits, compensation, discharge, the step when the PC sets a new voltage, two
  supplies in parallel or in series by mistake, a battery on the output.
- **B3. USB data.** The pair's impedance; the switch's bandwidth, its on-resistance and the ESD parts' capacitance; stubs at 100 k taps; the longest pair. How much of the eye is left?
- **B4. What a USB-C board sees:** CC pull-ups, VBUS present before CC, a board that is a host or a source, a cable with an e-marker, VBUS discharge between unplug and plug.
- **B5. Voltage inputs and contacts:** range, error, a common mode, an open input, 60 V, the relays' current and leakage.
- **B6. Probes and Qwiic:** levels, back-powering a board that is off, pull-ups of 3.3 V into a 1.8 V board.

**C. The circuit against the data sheets,** beyond section 4
- **C1.** Every IC against its own typical circuit, its pin-strap table and its "do not" list.
- **C2.** I2C: addresses (straps read from the netlist), pull-ups and capacitance, a chip that holds the bus, level at every chip in every power state.
- **C3.** Every equation's inputs in `gen/design.py`. Assert them against the netlist.
- **C4.** Ratings of what is ordered: capacitors' voltage and what is left of their value under bias; resistors' power; diodes' and TVS clamping against what they protect.

**D. The layout** (`hardware/BenchPower.kicad_pcb`, `gen/copper.py`, `gen/place/`)
- **D1. The converters:** switching loops, ground, feedback and sense lines beside the switching copper, vias under the paddles.
- **D2. The current paths:** plugs to parts to plugs and **back through ground**. Do sense lines meet the shunts as they should?
- **D3. USB:** ground under every pair, layer changes and their return, gaps in the plane, neighbours.
- **D4. Ground:** islands, slots cut by rows of vias, the paddles' vias, what the PC's side has.
- **D5. Heat:** each part's loss against its copper. Which part is hottest, and at what load?
- **D6. DRC rules** against JLCPCB's six-layer limits: the smallest via, ring, gap, mask dam; filled vias in pads.

**E. Building and using it**
- **E1. The order package,** made in your clone: gerbers against the board, drill files, BOM codes against value, package, rating, placements and rotations, the notes.
- **E2. Assembly:** through-hole parts on a board with all parts on top, fiducials, tooling, parts near the edge, a heavy board in a panel or without.
- **E3. The connectors with their plugs in:** can every plug go in beside its neighbours? Fingers, screwdriver, cable weight.
- **E4. The silkscreen:** can a person use this board without the manual? Is anything on it wrong?

**F. The firmware and the bench tests**
- **F1. The hardware layer** (`firmware/src/hal_rp2350.c`), which no test reaches: pins, I2C recovery, PIO, clocks, USB, the watchdog, flash writes while running.
- **F2. Safety:** can any sequence of commands, a lost bus or a restart leave an output on that should be off, or a limit looser than asked? What happens on a fault half-way?
- **F3. The commands** as a user meets them: `docs/COMMANDS.md`. What would trip up a student, or an agent that reads only that page?
- **F4. The bring-up order** (`bringup/BRINGUP.md`): is anything switched on before what it needs is proved? Which fault would it miss?

**G. The whole**
- **G1. Is it the right board?** What would you leave out, or add, before spending $1,035? What will the owner wish for after a week?
- **G2. The documents:** does any number in `README.md`, `PLAN.md`, `docs/` or on the board disagree with another, or with its source?
- **G3. Blind checks:** plant a fault of each kind in your clone (exchange two enables, turn a diode, change a shunt, move a capacitor, cut a ground via) and see which check notices.

## 8. Rules of the group, as checks

From <https://github.com/gallicchio/ai-pcb-design>, the lessons of earlier boards. Say where this board breaks one.

1. Every equation's inputs come from the data sheet's row at the working point, guaranteed limits rather than typical ones.
2. Rate the part that JLCPCB stocks, from its own data sheet.
3. No input floats: logic, ADC channels, spare amplifiers, enables.
4. A printed limit holds in every state the board can enter by itself.
5. At every jack: a shorted cable, a cable charged to some volts, a plug in the wrong place, a supply on the other end.
6. Back-powering: no pin is driven above a supply that is off.
7. A ceramic capacitor is counted at its value under bias; an electrolytic at its ripple current.
8. A figure in a document or a review comes from a script or a page, never from memory.
9. A claim of "checked" names the script and its output.

## 9. The report, in this order

1. **The verdict, in at most ten lines:** order as it is, order after the listed fixes, or do not order. The three findings that matter most. The likeliest causes
   of a dead board, and what would catch each.
2. **The findings table,** worst first: id, severity, confidence, question number, title, fix.
3. **Each finding in full:**
   - severity: **blocker** (does not work, cannot be built, damages something), **major** (misses a claim of section 3 or stresses a part), **minor** (margin, quality), **note**;
   - the place: file and line, reference and pin, coordinates (millimetres from the board's top left corner; KiCad's page has it at (50, 30));
   - the evidence: the data sheet's page and table, or your number and how you got it;
   - the smallest fix, in the generator, a value or the order;
   - confidence: verified (you reproduced it), likely, suspected. **Do not raise a severity to be heard:** a false blocker costs more than a missed note.
4. **Section 7 answered by number,** A1 to G3. "Not checked", with the reason, is an answer.
5. **Section 4's four tables.**
6. **What you checked and found right.**
7. **What you could not check,** and with what tool or measurement it could be.
8. **Publishing concerns,** and claims in the README that their evidence does not carry.
9. **Commands, scripts and patches,** in order, so that a reader can repeat the review.

When it is complete, add the time you finished to `RUN.md`, and stop. Do not tidy up anything outside your directory.
