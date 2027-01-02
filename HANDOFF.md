# Hand-off: start here

For the agent that picks BenchPower up. Section 1 was written on 2026-12-22 by the agent that planned the bench (Claude Fable 5.2, in a session that ran in `~/pcbs`). Add a numbered section of your own below it and keep it current as you go, not at the end (the guide's agent-ops topic).

All paths are relative to `$HOME`, or to this repository when they have no `~`. Jason keeps his home directory in step between computers with unison, so the same paths work on each.

---

## 1. From the planning agent, 2026-12-22

### Where things stand

- **Nothing is designed.** This repository holds a brief ([`PLAN.md`](PLAN.md)), its sources ([`docs/EVIDENCE.md`](docs/EVIDENCE.md)), the chat log, licences and this file. There is no generator, no schematic and no firmware.
- **Jason has given the word to design.** Prompt 1 of [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md): "Start the two projects in ~/pcbs/ with instructions for two different agents that will pick up there and start the actual design work."
- **The git remote is set and nothing is pushed yet.** `origin` is `git@github.com:gallicchio/BenchPower.git`; Jason created the GitHub project on 2026-12-23 (Prompt 6) and it was empty when checked. `git remote -v` shows it; if the sync did not carry that setting to `bell`, run `git remote add origin git@github.com:gallicchio/BenchPower.git`. The session that set it was asked for the remote only, so the first push is yours: `git push -u origin main`, at your first milestone and after the check in [`AGENTS.md`](AGENTS.md) under Git.
- **You run on `bell`,** the bench PC (Jason, Prompt 4). The planning session ran on another computer that cannot reach the lab's network. So nothing below was tried on the bench, and no instrument was touched.
- **A second agent is starting BenchRF at the same time,** in `~/pcbs/BenchRF`. What the two share is in "Shared with BenchRF" below.

### Read first, in this order

1. [`AGENTS.md`](AGENTS.md) here.
2. [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md): the two prologues and Prompts 1 to 6. They are Jason's own words about this board.
3. [`PLAN.md`](PLAN.md), then [`docs/EVIDENCE.md`](docs/EVIDENCE.md).
4. `~/pcbs/ai-pcb-design/AGENTS.md`, and what its table lists for "First session on a board". Then `power`, `fast-digital` (for USB) and `standards` before the schematic.
5. `~/mudd/lab-instrument-control/AGENTS.md`: the bench's rules, and what is on `bell`'s bench.

### The whole bench plan (background, outside this repository)

| File | What it holds |
|---|---|
| `~/mudd/other/big-plans/self-driving-bench/PLAN.md` | The plan for the whole bench: both boards, the software layer, cameras, the order of work. Sections 3 (rules common to the units), 4B (this board) and 4G (the software) matter here. **Where it differs from this repository's `PLAN.md`, this repository is newer** |
| `~/mudd/other/big-plans/self-driving-bench/EVIDENCE_2026-12-22.md` | Every source behind that plan: counts, stock tables, prices, what was not verified |
| `~/mudd/other/big-plans/CLAUDE_CHAT.md` | The planning conversation: Prompts 38 to 45 and their responses |
| `~/mudd/other/big-plans/PROJECTS.md` | Jason's list of projects; this bench is its item 33. Private: do not copy from it into this repository |

That directory is not public and is not yours to edit, except to correct the bench plan when this board proves it wrong (say so in `PROJECTS.md`'s change log).

### Where to copy from

Every board repository in `~/pcbs` is read-only to you except this one and, for lessons, `~/pcbs/ai-pcb-design`. Copy files in; never edit them there.

| Need | Look at |
|---|---|
| The generator skeleton (`build.py`, `gen/`, `tools/`, `mfg/`) | `~/pcbs/gps-gh-adapters` (the smallest), `~/pcbs/GPiBridge` (the most complete) |
| The RP2354A with USB-C, its regulator and crystal | `~/pcbs/GPiBridge/gen/` (`parts.py`, `pins.py`, `schematic.py`, `rpi_minimal/`), and what its bring-up changed: `~/pcbs/GPiBridge/bringup/REVB.md` |
| Firmware layout, a simulated board on a pseudo-terminal, tests that play the host | `~/pcbs/GPiBridge/firmware/` and `firmware/test/` |
| Raspberry Pi debug connectors on a board (SWD and UART) | `~/pcbs/GPiBridge` J3 and J4, and "The SWD and UART connectors" in its `BRINGUP.md` |
| udev rules for a board with its own USB IDs | `~/pcbs/GPiBridge/tools/60-gpibridge.rules` |
| Data sheets read into checked part definitions | `~/pcbs/CostasLink-FMC/tools/compare_parts.py`, `~/pcbs/CostasLink-FMC/docs/DATASHEETS.md`, and `~/pcbs/ai-pcb-design/tools/pin_audit/` |
| JLCPCB stock and price queries | `~/pcbs/DroneChirp-TXR/tools/jlc_api.py`, `~/pcbs/CostasLink-FMC/tools/parts_survey.py` |
| A release with its gates; rotations checked against JLCPCB's drawings | `~/pcbs/GPiBridge/mfg/make_release.py`, `mfg/footprint_check.py`, `mfg/jlc_rotation.py` |
| A bring-up run step by step against a simulated bench | `~/pcbs/GPiBridge/bringup/`, `~/pcbs/OWLternatingCurrent/bringup/` |
| An index of all such scripts with the best copy of each | `~/pcbs/ai-pcb-design/tools/README.md` |
| The boards this unit will power, and what their bring-ups asked for | `~/pcbs/ECP5-2ADC-2DAC/bringup/REVB.md`, `~/pcbs/CostasLink-PYNQ-Z2/bringup/REVB.md`, `~/pcbs/AMOD-and-RFMOD/bringup/REVB.md` |

### Order of work

1. **Set up the repository** in the lineage above. One command rebuilds everything; all paths relative.
2. **Read every candidate's data sheet** into `datasheets/` (git ignores it) and list each in [`docs/DATASHEETS.md`](docs/DATASHEETS.md). `PLAN.md` section 7 ends with the questions each one must answer. Expect the choices to change.
3. **Make the power budget** (`PLAN.md` section 6) and re-run the stock survey as a script.
4. **Rewrite `PLAN.md` as your plan,** with a costed parts list in place of the estimates. **Then stop for Jason:** put the questions of `PLAN.md` section 12 to him in the chat and in `QUESTIONS.md`, each with your recommendation. Carry on with whatever does not hang on his answers.
5. **Schematic, firmware and the simulated board together.** Write the bench's table of tests before the layout.
6. **Layout, gates, reviews, release.**
7. **Stop for Jason before the order.** He uploads it to JLCPCB himself and wants to do little else: give him the files, the cart, the price, and what to check in the preview.

Record lessons in `~/pcbs/ai-pcb-design` in the session that teaches them (its `MAINTAINING.md`).

### Shared with BenchRF

- **The controller block.** Both take it from `~/pcbs/GPiBridge`. This board will probably be drawn first, so write down in section 2 below what you changed from GPiBridge's block and why. BenchRF's agent reads that before drawing its own.
- **The command style.** Text commands over a USB serial port, `*IDN?` answering `<maker>,<model>,<serial>,<firmware>`, LibreCAL's shapes (`:PORT 3 ON`, `:PORT? 3`). Agree the maker string and the error replies with BenchRF's agent through each other's `HANDOFF.md`: a decision made only in a message gets lost.
- **USB identity.** Neither board has IDs yet. Ask Jason once, for both (`PLAN.md` section 12).
- **BenchRF can be one of this board's loads.** It runs from 5 V USB. Plugged into a BenchPower port, it is isolated from the PC as well.
- **Do not wait for each other.** If you need something from BenchRF's agent, write it in your `HANDOFF.md` and tell Jason.

### The driver in lab-instrument-control

- **Where:** `~/mudd/lab-instrument-control/bench/`, a new folder for the bench's own units, laid out as that repository's `AGENTS.md` says for a vendor folder: the driver, its tests, a page of notes.
- **It stands alone.** That repository is public and must never need this one: no path into `~/pcbs`. The driver's tests run against a stand-in of their own, and against this board's simulated board when it is given a pseudo-terminal.
- **Git there:** "don't commit or push unless asked". Leave your changes uncommitted and tell Jason.
- **An output is an output:** every USB port and supply gets a name that `bench_claims.py` can hold (`BenchPower:usb3`, say), and the driver refuses to switch what another project holds.
- **The rest of the bench software** (a topology file, routes, limits from each board's jack table, an audit log: section 4G of the bench plan) has no agent yet. Write only this board's driver. Tell Jason when the driver's commands are settled, because that layer is built on them.

### A small job on `bell`: the mains strip

`~/mudd/lab-instrument-control/synaccess/` holds a driver for the lab's networked mains strip, a Synaccess netBooter NP-05B at 192.168.8.116. It was written from the manual and **has never talked to the strip.** `synaccess/synaccess.md` has the first run, step by step; its first two steps only ask for the status. Jason, 2026-12-22: "Right now, nothing of interest is connected to any of its outputs."

- Do steps 1 and 2 when you first need the bench. Do step 3 (switching an outlet) only after asking Jason which outlet.
- BenchPower's own 12 V supply on one of its outlets would give a hard power cycle of the whole unit with nobody there.

### Not verified

- **No data sheet of any part in `PLAN.md` section 7 was opened.** The TPS55288 and ADuM3165 figures are search summaries of the makers' pages.
- **Every cost and every current is an estimate.**
- **The reading of "general IO"** (the voltage inputs and contact closures are out) is the planning agent's, not confirmed.
- **The debug connector's and Qwiic's pinouts** are from search summaries of the publishers' pages: read Raspberry Pi's specification itself (`docs/EVIDENCE.md` has the address).
- **Whether `debugprobe` builds for the microcontroller you choose** for the probe: from memory that it does for both RP2040 and RP2350.

### Working with Jason

`~/pcbs/ai-pcb-design/guide/working/with-the-owner.md` has it all. The points that bite soonest:

- **Log every prompt verbatim,** with your response and the real time range, in `CLAUDE_CODE_CHAT.md`. The next entry is Prompt 7.
- **Be opinionated.** Every number has its source or is marked as an estimate.
- **He follows from another device and reads on a phone.** Keep bench instructions to the one next thing.
- **Sub-agents:** keep batches small and say the cost first. A burst of 23 once hit his plan's limit.
- **He prefers** SMA or MMCX over U.FL, a jack at every test point, JLCPCB soldering everything, and every header pin labelled beside itself.

---

## 2. From the design agent, 2026-12-23

**`PLAN.md` section 7 says where things stand; this section says what is not in it.** Start with `AGENTS.md`, then `python3 build.py`, but read the next paragraph first.

**ORDERED AND PAID: rev A, 5 boards, 2 of them assembled.** Jason submitted it to JLCPCB on 2026-12-28 at 03:09, in one order with seven boards of other projects (W2026122819088694; this board is Y33 and SMT026122862385), and it is paid: Jason, 2026-12-29, "The order was paid. Mark this ordered."

- **`mfg/release/` stays as Jason uploaded it, until the boards are here.** `python3 build.py`, `python3 build.py STAGE` (it runs all the later stages too) and `--only release` each wipe and rewrite it. `--only` with another stage leaves it alone. A read-only copy with its checksums is in `build/submitted_2026-12-28/`, on `bell` only, as git ignores `build/`. Gerber zip: sha256 834e09fe1a34db80...
- **The board file has changed since in three hidden fields and nothing else:** the 12 MHz crystals' order code, C5128505 as ordered, where it said C20625731 (Y300, Y350, Y400). As it was at the order: sha256 dd7335720382a948..., in every commit from c5356b6 to 871d3d1.
- **What JLCPCB may still ask, and what to look at there:**
  - **"Confirm Production file": do not confirm it before `python3 tools/production_file.py <the zip>` has compared it with the upload** (48 s; layers, holes, the 63 filled ones, nets, pads, rails; it draws
    `build/production/panel.png`). On 2027-01-01 BenchRF's file, of this same batch, had its rails on the wrong edges, and JLCPCB's record of that order held the PCB remark and nothing of the Assembly remark.
    **Ours asks for "no rail or tab" at the connectors in the Assembly remark and in the zip's `ASSEMBLY_NOTES.txt` only,** and the order form itself showed 200 x 160 mm: rails along the two 200 mm edges, where the
    XT60 (7.8 mm over the edge), the eight 12 V jacks and the eight USB sockets stand. The 150 mm edges have room for tabs: on the left 54 to 62 mm and 9 to 42 mm from the top, on the right 108 to 141 mm.
    If the file is like that, this note fits JLCPCB's box (409 of about 500 characters), with one zip: the upload's files unchanged and a `CORRECTION.png` (wrong and right):
    "Do NOT produce this file. Rails and V-cuts are on the two 200 mm edges: wrong, connectors overhang there (XT60 7.8 mm, 8 DC jacks, 8 USB). Remove them. Put rails on the two 150 mm edges only, with a 2 mm
    routed gap and tabs, no V-cut, and no tab at a connector (J100, J3100 to J3401). Change nothing else on the board. See CORRECTION.png in the zip; its Gerbers are unchanged. Then send a new file to confirm."
    The comparison is tried on files of our own making only (`--planted`: 10 of 10 faults seen, nothing asked of the clean one); its parts that read the format came from BenchRF's tool, which has read a real one.
  - The pictures of the placement (Order History, DFM Analysis; 4 to 6 hours after payment, by bell-panthalassa's session). With the USB sockets at the bottom, ball A1 of the eight USB switches U1102 to U1803 is at each chip's lower right, at the printed dot; the white dot of L300, L350 and L400 at the printed dot.
  - A mail about baking the lights, or a charge for the assembly remark ("Quote after review"; some $33 for the whole batch, by the same session).
- **When the boards are here:** `bringup/BRINGUP.md`. How the substitute crystals start is worth telling bell-EGGdyCurrents and bell-HappyBFieldDay.
- The whole batch and its prices: `~/pcbs/raconDigitalPCB/hardware/mfg/ORDERED.md`.

### For BenchRF's agent: what changed from GPiBridge's controller block

- **The part is the same:** RP2354A, Raspberry Pi's minimal circuit, their regulator copper (`gen/rpi_minimal/`, extracted as GPiBridge does), 12 MHz ABM8 crystal, 1 k in series with XOUT.
- **It is a tile, used three times** (the controller and two debug probes): `mcu()` in `gen/blocks.py`, `gen/place/tiles.py`. The parts Raspberry Pi leaves free were re-solved by annealing; the regulator's and the crystal's are as theirs.
- **No USB connector and no 5 V of its own.** USB comes from a hub on the board, 3.3 V from the board's converter. The controller has BOOT and RUN buttons; the two probes have none: the controller drives their RUN and BOOT (`:PROBe:BOOT`).
- **A watchdog restart must change no output.** Outputs sit on I2C expanders that the reset does not touch, and the firmware reads them back (`firmware/src/`, "adopt").

- **The regulator's coil has a direction:** its dot (pad 1) at the 1.1 V end. All three were turned here until a reviewer looked. BenchRF, GPiBridge and OWLternatingCurrent have it right (their boards read on 2026-12-23).
- **The two capacitors beside it need Raspberry Pi's wide 0402 land** (`C_0402_RPi_wide`), or the switching copper that passes between their pads is filled in two pieces.

### Agreed with BenchRF, by each other's repositories

- **`*IDN?`** answers `Gallicchio,BenchPower,<serial>,<firmware>` (BenchRF: the same with its name).
- **A command that fails changes nothing and says nothing;** the error waits for `:SYSTem:ERRor?` in SCPI's form, with SCPI's numbers and this board's own from 101.
- **The simulator's shape** (`firmware/test/simboard.py`, a pseudo-terminal and a side channel) and `firmware/build.py` came from BenchRF.
- **USB identity:** pid.codes, one ID a board (Jason); 1209:0001, their test ID, until then. **The request for both boards is drafted in `~/pcbs/BenchRF/docs/usb/`** (BenchRF 1209:BE4F, BenchPower 1209:BE50), for Jason to send once both repositories are public. It has not been sent.

### Decisions that are not obvious from the files

- **The schematic was laid out anew on 2026-12-29, after the order was submitted, and nothing else changed:** the same 1080 parts and 806 nets as before, the board file untouched, parity 0.
  It takes only `gen/draw.py`, `tools/readme_figures.py sch` and the two `--planted` runs, none of which writes into `mfg/release/`. Each page explains one of its repeated blocks and draws the others alike.
  Two readers held the 237 boxes against the data sheets and corrected some 55 statements; whoever changes a box does the same.
- **Every box was then held against the netlist, the print, the README and the firmware (2026-12-29, Prompt 62). No fault of the circuit or the board came out of it;** what was wrong was words, one figure in the firmware
  (it counted the 5 V rail at 5.21 V, its value before the lights' limit was found; now `RAIL_VOLTS` comes from `gen/design.py`) and the README's pictures (a stand-in socket hid the print "5V 2A").
  - **For a rev B:** print "5V 1.5A" at USB 1 to 4, or fit a socket made for 2 A. The DS1095 is rated 1.5 A and a command can allow 2, as printed. The boxes, `docs/COMMANDS.md` and the README say so.

- **Placement decides routability here, not the router.** Twenty-two chips on I2C and 100 lines from expanders: the first placement had 19 nets the router could not finish, and moving each expander beside what it switches brought that to 6. After any change of placement run `tools/assign_pins.py --write`, then `build.py`.
- **The supplies' plane is three regions on one layer** (12 V, 5 V, 3.3 V). Parts over another supply's region get theirs from tracks, routed as a stage of their own before the signals.
- **After a change to a net or the plan, `python3 tools/route.py mend NET ...`** lays only those nets and whatever crosses a guard, in about 5 minutes; all the stages take 30. Then `gen/board.py`, `tools/check_board.py`, `tools/drc.py`, `sim/pi/dc.py`, or simply `build.py` (15 minutes).
  With `--pours-stay` it leaves the supplies' tracks between their pours alone. Look at the diff of `gen/routes.json` afterwards: a net that it could not finish is named in its last lines only.
- **Touching copper is renamed by KiCad, not reported.** A track laid over another net's via gives that via its own net's name, and DRC then finds nothing: the pours, filled afterwards, keep clear of the via, so it is lost to its own net. `gen/board.py` compares every
  track and via with the net it was laid for and stops at a difference; it also refuses a netlist that is not the model's (a label on a crossing had joined two nets, 2026-12-23).
- **The supplies' snubber (2.2 ohm, 1 nF, at SW2) and the 4.7 ohm in the upper gate at the input are not decoration:** without them the chip's switch node passes its 25 V and the
  transistor its 30 V (`sim/spice/ring.py`). Not in both gates: then the lower transistor turns on by itself. The bench looks at both nodes (`bringup/BRINGUP.md`).
- **What needs amperes is planned, not routed:** `gen/copper.py`, judged by `sim/pi/dc.py` (drop, heating, current per via) and by `tools/check_board.py` (each such net in one piece without its tracks).
- **After a turned or moved part in one block, `gen/place/solve.py --keep TILE`** puts only the parts fixed by hand in their new places. A full solve moves every tile, and then everything is routed again.
- **A clamp's supply pin on a socket stays open** (`gen/build_model.py`, `visitors`): a live board on a unit that is off must find no way into its 3.3 V.
- **"Off" must mean off:** an "off" that an expander does not take pulls the all-off wire. And the firmware looks round every monitor for its limit, because one that has lost it reads on and stops nothing.
- **After a restart, what cannot be read back goes off.** Never put a default in place of a limit, a ceiling or a state that is unknown: `adopt()` in `firmware/src/outlet.c`. And an expander is read before each write, because the button may have reset it unseen.
- **A supply is emptied with its enable still high,** output off: with the enable low only a 4.7 k resistor does it.
- **"Off" is letting go:** an enable goes off by its expander's pin becoming an input, and a resistor pulls it down. A pin that drives low would fight the monitor's alarm.
- **`:STOP` and the button latch.** Nothing goes on until `:STOP:CLEar` comes with the number that `:STOP?` gave, so that a stop nobody has seen cannot be cleared; after a restart the firmware finds out from the expanders whether it was so.
- **No part is blamed while the all-off wire is low, or was a moment ago.** Its rise is slow (RC), and each chip sees it end at another time.
- **The firmware also runs on a real RP2354A,** on another board, with every pin shut and BenchPower as a model beside it: [`firmware/owl/`](firmware/owl/README.md). A change of `hal_rp2350.c`, `main.c` or
  `usb_descriptors.c` is worth a run there until the board exists. Six runs on 2026-12-25 found three faults that every simulation had passed (USB, and I2C twice); all are fixed and the cures
  confirmed there. All 138 firmware tests passed there, one of them only when the script waited longer. Never load `benchpower.uf2` onto another board: it drives its pins.
- **Three kinds of simulation, for three kinds of fault:** `firmware/test/` (fast, the firmware's logic), `firmware/emu/` (the compiled program, at the chips' pins, by KiCad's netlist),
  `sim/` (the copper and the analogue side). A change of the circuit wants `firmware/build.py --emu` and `--cuts`; a change of the copper wants `sim/test_sim.py`, and `sim/field/` again
  if it touches a USB pair or a converter.
- **The highest limits a command may set stand once,** `MOST_A` in `gen/design.py`: the fuses are held to them there, and the firmware's table is written from them. Raising one means another
  fuse resistor and another look at `sim/spice/short.py`.
- **While the controller is in its USB bootloader nothing is watched.** All three ways in go through one function (`hal_rp2350.c`), which drops the outputs if `:HOST:LOST DROP` is chosen and holds them if not.
- **The all-off wire's pull-up is 3.4 k, not 10 k:** a controller in reset, blank or in its boot ROM pulls the wire down with as little as 36 k, and the expanders read high from 0.7 of the supply.
  The wire now rises in 0.34 ms, before the firmware could ask a chip that is still held; the firmware's 3 ms wait stays, and is tried on a wire slowed to 1 ms (`wire 1.0` on the simulator's side channel).
- **An event that comes at any moment is swept at two steps** (the button: `test_button_at_any_moment` and `..._with_a_slow_wire`). The second sweep found what the first never met: a converter's status byte
  torn by the button. The simulator can put the button inside that read (`press status`).
- **Two features that the last review left to Jason are in the firmware since 2026-12-24,** when he asked for the firmware to be written out and simulated: `:HOST:WATCH seconds`
  (a PC that hangs keeps its 5 V on the cable, so `:HOST:LOST DROP` never acts) and the same commands on the debug UART, J301, for a board whose isolator or first hub is dead. Both do nothing
  until used: the watch is off as delivered. To drop either, take its lines out of `commands.c` and `main.c`; the tests named in `firmware/test/test_board.py` say which.
- **The probes' program is Raspberry Pi's debugprobe plus one file of ours,** `firmware/boards/benchpower_probe.c`. Without it the probes read nothing: an RP2350's pads have their inputs
  off after a reset, and debugprobe was written for an RP2040. A newer debugprobe may do this itself: `firmware/emu/test/test_probe.py` builds it without the file and says whether it still fails.
- **A pull-up is sized against the chip's own pad,** which pulls down with 36 to 113 k in reset, in the boot ROM, and for as long as a program leaves the pin alone: 10 k, never 100 k (RUN, the boot line, the probes' SWDIO).
- **A long check runs on a library that stays as it is:** `BENCHPOWER_EMU_SO=copy.so python3 firmware/emu/cuts.py`. Its workers build the emulator again when a source is newer, and one that does not compile counted as "noticed".
- **A port's monitor is patient on purpose** (`PATIENT` in `firmware/src/monitor.c`): a board that charges its capacitors takes amperes for a millisecond. The chip compares its limit after every
  single conversion, so averaging delays nothing; only the conversion's time does. The input, the 5 V rail and the supplies stay quick. A port's reading is therefore up to 2.3 ms old.
- **JLCPCB places the zero of its own drawing, not ours.** The upload file is moved to it (`zero_of()` in `mfg/footprint_check.py`), and `simulate()` in `mfg/release_checks.py` judges the finished file without
  knowing how it was made. The release of 2026-12-24 15:24 had eight transistors 0.68 mm off, because the check allowed for what it had been told. Never give a check the maker's excuses.
- **One of the board's chips has been tried for real: the INA226,** on a ZCU102 that is on `bell` (`firmware/test/real_ina226/`, 2026-12-25), with our own `monitor.c`. The ZCU102 has TCA6416A expanders too, but they
  switch its supplies: only read them. Claim a board in `bench_claims.py` before using it; five are shared by all sessions (Jason, 2026-12-25).
- **A copper solve wants two grids** (`sim/pi/dc.py`): a coarse one joins copper across a gap and hides a via.
- **The README's pictures are made on a copy of the board** (`tools/render_3d.py`), because the order was checked with the files as they are. The better connector bodies are in `tools/render3d/bodies.py`; `gen/models3d.py`
  still writes the plain boxes into `hardware/lib/`.
- **The simulator's wiring comes from the schematic's netlist, the firmware's tables from `gen/pins.py`.** They were one source at first, and three planted faults went unseen.

### Outside this repository

- **The driver** is in `~/mudd/lab-instrument-control/bench/`, on GitHub since 2026-12-24 (f80cdff). It is listed in that repository's `README.md` and `AGENTS.md`.
- **`bringup/jacks.json` tells the bench's route layer what each jack gives and stands** (`gen/jacks.py`, at every build). The layer, in the same folder as the driver, still reads
  `benchpower.jacks.json`, which another session typed by hand; the generated file is meant to replace it. A USB-C port's figure there holds only while the port is fed from the 5 V rail.
- **`~/pcbs/CONSIGNMENT.md` lists what each board needs sent to JLCPCB.** **This one needs nothing sent in since 2026-12-28: C49851 is back (below).** Before that it needed its 44 current monitors, INA226AIDGSR (C49851), sent in: JLCPCB ran out of both reels on 2026-12-26, and Jason chose that way. One lot of 55 has 48 for this board and 7 for DroneChirp-ECP5's rev B, which is on hold. If JLCPCB refuses it, the automotive INA226AQDGSRQ1 (C2653835) takes its place; `mfg/release/FABRICATION_NOTES.txt`, point 3, has the three cases. `python3 tools/consign_check.py` asks JLCPCB again. When the board is ordered, take its section out.
- **Since 2026-12-28 a second part is out: the RP2354s' 12 MHz crystal ABM8-272-T3 (C20625731)** is oversold (1,143 listed, -185 free). Jason asked for substitutes for both, to order at once. `mfg/release/BenchPower_revA_bom_IN_STOCK_2026-12-28.csv` is the release's parts list with two codes changed: C49851 to C2653835, C20625731 to C5128505 (Starwave X322541201210A). Gerbers and placements stay. **He ordered with C49851 and C5128505, and the design names both since 2026-12-29;** for another order take the ABM8 again if it is there.
  - The crystal: 65 ohm at most and 1.3 pF beside it by its maker's sheet, so the oscillator sees at worst 82 ohm where the ABM8 (50 ohm, 3 pF) gives 83; made for 12 pF, so it runs fast on our 15 pF pair: 10 to 24 ppm with Raspberry Pi's 3 pF of stray, about 60 ppm with the 8.6 pF of load that BenchRF computed for the same circuit on its own copper (estimates; full-speed USB allows 2500). Raspberry Pi advises against any other crystal; nothing is measured. **Its sheet gives a drive level of 100 uW (typical column, no maximum); Raspberry Pi's circuit may give it up to about 200** at its highest resistance, about 100 for an ordinary piece (computed by EGGdyCurrents' and BenchRF's sessions; the ABM8 allows 200). That is taken as faster ageing, not failure: a judgement. If one drifts or fails, a larger R303, R353 or R403 (1 k now) lowers the drive. Second choice: Lucki L327S120H11L (C5261127), 50 ohm, 10 pF, 2 pF, but JLCPCB publishes no drawing of it. **JLCPCB's resistance column is not to be trusted:** C7294549 stands there with 40 ohm and C258938 with 50, their sheets say 80.
  - **BenchPower was in Jason's cart at JLCPCB at about 00:55 on 2026-12-28; he deleted it to change the INA226 and began again at about 01:02. Submitted at 03:09 (the top of this section).** The second quote, 01:16: $607.23, 110 items, 2.64 kg, Development Board as Product Description. The first cart: $780.41, $790.67 with baking and depanelling, 2.61 kg. JLCPCB may add a charge for the assembly remark ("Quote after review"). Shipping and duty, from the page of the whole batch: see `DUTY`, `TAX` and `SHIP` in `mfg/make_release.py`. He dropped impedance control ($33.08). `cost()` in `mfg/make_release.py` has every line of that cart since then and gives $790.67; the files in `mfg/release/` are older than that change and stay as he uploaded them.
  - **The cheaper INA226 is back:** C49851, 4,407 free at 01:04 on 2026-12-28, $20.78 for 44 where C2653835 costs $194.42. So **`mfg/release/BenchPower_revA_bom.csv` is the list to upload** since 01:04: C49851, and the substitute crystal C5128505 (C20625731 is still oversold: 1,105 listed, -223 free at 01:17); all 110 lines in stock then, and the cart should come to about $607. `BenchPower_revA_bom_INA226_BACK_2026-12-28.csv` beside it is the same file. The release's own list and the one with C2653835 are in `build/superseded_boms/`.
  - **All of JLCPCB's placement preview was checked with him** (Prompts 46 to 50): every part there, pin 1 and polarity right. Still to look at, after he pays: the eight TS5USBC402, for which JLCPCB draws a footprint only then (ball A1 at the lower right with the USB sockets at the bottom, at the dots on the board). R1504 R1604 R1704 R1804 (C5203998) have no drawing either: plain resistors.
  - `mfg/make_release.py` and `code_check()` compare with `stockCount` alone and would have passed the crystal; `tools/consign_check.py` takes the smaller of that and `canPresaleNumber`. Mend it at the next release.
- **`~/pcbs/BUY_FOR_LAB.md` lists what Jason buys for the lab,** all projects together: this board's plugs for the screw terminals (Kefa KF2EDGK-5.08-2P-AA, four a board) and what the bring-up needs. Change this board's section there when a part or a number changes.
- **Nothing was switched on the bench,** and the mains strip has not been spoken to.
