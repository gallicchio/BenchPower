# AGENTS.md: notes for coding agents working on BenchPower

BenchPower is an isolated USB hub and power unit for bringing up boards with nobody in the
room: eight switched, measured USB ports, four programmable supplies, eight switched 12 V
outputs, and debug sockets, all behind one USB cable to the bench PC.

**Rev A, designed from 2026-12-23, is ordered and paid (submitted 2026-12-28); no board exists
yet and nothing is measured.** Section 2 of
[`HANDOFF.md`](HANDOFF.md) says where things stand; [`PLAN.md`](PLAN.md) says what was
decided and why. `python3 build.py` makes and checks everything; run it before a commit
that touches the design, and read `git diff` afterwards.

## Ground rules

- **The lessons shared by Jason's boards** are in
  [ai-pcb-design](https://github.com/gallicchio/ai-pcb-design) (`../ai-pcb-design` when it
  is cloned beside this repository, as it is at `~/pcbs/ai-pcb-design`). Start at its
  `AGENTS.md`, read what its table lists for the stage you are at, and add new lessons
  there as its `MAINTAINING.md` says, in the session that teaches them.
- **Log every prompt** verbatim in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md), followed by
  your response with the real time range of the work.
- **Generated, not drawn.** `hardware/` is written by `gen/`: change the generator and
  rebuild. Where each thing is decided:
  - `gen/design.py`: every value, from the data sheet's equation, with checks on the spread
    (`docs/DESIGN_NUMBERS.md`).
  - `gen/blocks.py`: the circuit, block by block, as parts and nets. `gen/lib.py`: the parts'
    pins, footprints and order codes; `gen/passives.json`: the resistors' and capacitors'.
  - `gen/pins.py`: which controller pin and which expander line does what. The firmware's
    tables and the simulator's wiring come from it (`gen/firmware_tables.py`).
  - `gen/sheets.py`: the drawing of the schematic, `gen/sch_root.py` its first page. KiCad's netlist of it must equal the model. `gen/draw.py --only power` shows one page in seconds.
    What a box says is a claim: compute its numbers, and hold it against the data sheet. `gen/symbol_ids.json` keeps the symbols' IDs, by which the board's parts name them: do not delete it.
  - `gen/floorplan.py`: where the blocks go. `gen/place/tiles.py`: the rules of a repeated
    block; `gen/place/solve.py` solves them into `tiles.json`.
  - `gen/copper.py`: planes, pours, current paths, USB pairs' starts. `gen/silk.py`: text.
  - `tools/readme_figures.py`: every figure of `README.md`; `tools/render_3d.py` its 3D pictures (Blender and FreeCAD, on a copy of the board). No step of `build.py`:
    run it when the board has changed, and look at each picture. `README.md`'s numbers come from the files it names: change them there too; `tools/readme_check.py` holds them against each other.
  - `gen/jacks.py`: `bringup/jacks.json`, what each jack gives and stands, for the bench's route layer (`bench/bench_jacks.py` in lab-instrument-control).
  - `mfg/order_form.py`: what to select at JLCPCB, in the form's order, and the two remarks. The release stops unless `tools/check_order_notes.py` passes it. That file is a copy of
    ai-pcb-design's `tools/order_form/`: when JLCPCB changes the form, change it there first.
  - `gen/routes.json`: what the router laid (`tools/route.py`; [`tools/ROUTER.md`](tools/ROUTER.md)).
    **After moving a part or changing a net, route again** (`tools/route.py mend NET ...` for a few nets): old routes are kept as they are.
- **Every check has a planted fault** that shows it can fail: `tools/check_board.py --planted`,
  `firmware/test/test_mutants.py`, `bringup/test_bringup.py`, `mfg/jlc_rotation.py`. A new
  check gets one too.
- **Design reviews are in [`design_reviews/`](design_reviews/README.md)** and nowhere else: the brief for a reviewer, each reviewer's directory, and what was
  done about each finding. Change no board or circuit file while a reviewer works.
- **Three tables say how the board behaves,** and must agree: `docs/COMMANDS.md` (its
  examples are run as tests), the firmware, and `bringup/steps.py` (the bench's tests, run on
  the simulated board at every build).
- **Coordinates** are millimetres from the board's top-left corner, x right, y down. KiCad's
  page has that corner at (50, 30).
- **Read the data sheet of every part before designing its block.** `PLAN.md` names
  candidates from sellers' listings only. Data sheets go in `datasheets/`, which git
  ignores; [`docs/DATASHEETS.md`](docs/DATASHEETS.md) lists each one and where it came from.
- **Every number has its source** or is marked as an estimate.
- **Nothing crosses the isolation barrier but the isolator.** Make that a check that fails
  the build (`PLAN.md` section 4).
- **Every output is off with no firmware,** by resistors (`PLAN.md` section 5).

## Other repositories

- **Every other board in `~/pcbs` is read-only.** Copy from them; never edit them.
- **`~/mudd/lab-instrument-control`** drives the bench's instruments, and will hold this
  board's driver in `bench/`. It is public and stands alone: nothing there may need this
  repository. Do not commit or push there unless Jason asks.
- **The bench is shared.** Before switching any instrument output on `bell`: Jason has said,
  in this session, that it is cabled to this board; then claim it with
  `~/mudd/lab-instrument-control/bench_claims.py`. Read that repository's `AGENTS.md` first.

## Git

- This is its own repository and will be public. Commit often. The remote is `origin`,
  `git@github.com:gallicchio/BenchPower.git`. Push at milestones.
- **A push publishes.** Before each one check for vendors' files, and for anything that
  names a place on one machine: `git grep -I -n -E '/home/|/Users/|/tmp/|/mnt/'`. Paths
  outside this repository are written from the home directory (`~/pcbs/GPiBridge/...`) and
  only in the hand-off, the plan and the chat log.
- Licences: CERN-OHL-P-2.0 for the hardware, MIT for the software (`LICENSE`).
