# Design reviews of BenchPower

Everything about reviews is in this directory. **To review the board, start with [`DESIGN_REVIEW_PROMPT.md`](DESIGN_REVIEW_PROMPT.md) and read nothing else
here until your report is written.**

| Path | What |
|---|---|
| [`DESIGN_REVIEW_PROMPT.md`](DESIGN_REVIEW_PROMPT.md) | the brief: give it whole to each reviewer |
| `<YYYY-MM-DD>_<Model-Version>/` | one reviewer's directory: `RUN.md`, `REPORT.md`, `work/`, `patches/`. Its `project/` (a clone) and `work/big/` stay out of git |
| [`start_reviewer.sh`](start_reviewer.sh) | starts one reviewer with GitHub's Copilot CLI, held to its own directory |

A second round is a later date and a second brief beside the first.

## Starting a reviewer

    design_reviews/start_reviewer.sh gpt-6.3-astra GPT-6.3-Astra max 6000        # Copilot's model id, the name, effort, most AI credits

- **It costs money:** on CostasLink-FMC one Astra run took 4,554 credits (about $46), Kimi 8,544, Grok 2,275. Run two at a time at most, and count
  other boards' runs on the same account. `/usage` in an interactive `copilot` shows the plan's credits only; what is left of the additional budget is on
  GitHub's billing page.
- **Before the first one, test the sandbox** with a cheap model: every write outside the reviewer's directory must be refused, `.git` included, and the brief's
  recipe must run inside. The starter's head says what Copilot's settings need.
- **Afterwards compare every repository** with its state before the run: HEAD, refs and `git status`.
- **With any other agent:** start it in `~/pcbs/BenchPower` with a shell, tell it its model's name and version, and give it the brief.
- **When it stops:** does `REPORT.md` exist, with a verdict? Before committing its directory take out data sheet text and page images, files over 300 kB, and
  full paths.

## Afterwards

Weigh each finding by its evidence, not by how many reviewers raised it. Fix it in `gen/` and build again, or answer it with a reason, in the tables below.
**No board or circuit file changes while a round runs.**

## Rounds

| Date | Reviewer | What was reviewed | Verdict |
|---|---|---|---|
| 2026-12-23 | an agent of the author's model, given the netlist and the data sheets and not the author's conclusions: [report](2026-12-23_Claude-Opus-5.6_electrical/REPORT.md) | the circuit, before routing | 13 findings, one that could damage the board; answered below |
| 2026-12-23 | an agent of the author's model, given the routed board: [report](2026-12-23_Claude-Opus-5.6_layout/REPORT.md) | the layout | 15 findings, two that could keep the controller from starting; answered below |
| 2026-12-23 | the author itself, by the brief that other models get: [report](2026-12-23_Claude-Opus-5.6/REPORT.md) | the whole board | ready to order; 17 findings fixed on the way, six of them major; two minor ones left for the bench |

No person and no other model has reviewed it yet.

## What was found, and what was done

### The whole board (2026-12-23)

The [report](2026-12-23_Claude-Opus-5.6/REPORT.md) has the 17 findings that were fixed before the reviewed commit, each with what was done. Of those on the commit:

| # | Finding | Done |
|---|---|---|
| N1 | The pairs to hub A and hub C run side by side for 21 mm | Left: 1.5 % of the signal at most, by a field solve. The bench now reads two drives at once, one behind each hub |
| N2 | More than one supply at 60 W for long wants a fan | Said in the README and in `docs/COMMANDS.md`; the bench step "The supplies' heat" measures it |
| N3 | USB at 480 Mbit/s through the whole chain is computed only | The first board |

### The circuit (2026-12-23)

| # | Finding | Done |
|---|---|---|
| 1 | The cut-off MOSFET at switch-on is outside its operating area | Fixed: C203 is 1 uF, 0.13 A typical and 0.20 A at the most, against 0.42 A allowed for ever at 13.2 V (`gen/design.py`, checked at every build). As first drawn, with 22 nF, it was 5.9 A |
| 2 | A supply that is off may hold its I2C bus down | Fixed: a 2N7002 in SCL and SDA of each supply, its gate on that converter's own VCC. `gen/build_model.py` fails if a TPS55288 meets a bus any other way |
| 3 | The probes' boot pins pull each other | Fixed: a BAT54C in each, and a pull-up |
| 4 | The probes' RUN lines float at half level under a blank controller | Fixed: 10 k to 3.3 V on each |
| 5 | The gate capacitor lifts HGATE over OUT at power-off | Fixed: a 12 V Zener diode from HGATE to 12V_SW |
| 6 | 5.21 V is close to the LEDs' 5.3 V | Fixed: 5.10 V; with the resistors' 1 % counted (second look, 2026-12-23) 5.27 V at the most |
| 7 | 20 V on a CC wire with the unit off: 155 mW in a 125 mW resistor. 20 V is also the most a fuse's output takes then (21 V) | Fixed later the same day: a 250 mW part in the same land (169 mW). The 21 V are in `PLAN.md` section 4 |
| 8 | 550 uF on the 5 V converter; its table ends at 220 | Accepted: 440 of it stand behind the shunt and have resistance of their own. The bench looks at it under a load step; C243 or C244 comes out if it rings |
| 9 | The charge pump's capacitor is at its minimum | Fixed: 220 nF |
| 10 | Which debugprobe | The probes need the Debug Probe's pins on an RP2350: a build of our own, `firmware/README.md` |
| 11 | `PLAN.md` said the power-good holds the expanders' RESET | Corrected; it holds the first two hubs' |
| 12 | 2.2 k is slow for 400 kHz | Fixed: 1.5 k |
| 13 | Supplies at their corners | Noted: 5 A at 0.8 V is at the inductor's limit |

**Its ranking of what may keep the board from working at first:** USB at 480 Mbit/s through the chain; the I2C buses (now fixed); the 12 V input (now fixed).

### The layout (2026-12-23)

Coordinates in the report are those of the board it saw (commit d2c030a).

| # | Finding | Done |
|---|---|---|
| 1 | The core regulators' coils are the wrong way round on all three RP2354As | Fixed: the dot (pad 1) is at the 1.1 V end, as in Raspberry Pi's layout. `gen/build_model.py` fails if one is turned, and first shows that it can |
| 2 | The same regulators' switching copper is cut in two | Fixed: the two capacitors have Raspberry Pi's wide 0402 land, the router may not enter that copper, no ground lies under it in the next layer. `tools/check_board.py regulators` |
| 3 | A USB pair under the centre screw | Fixed: nothing but ground within 4 mm of a hole's middle on both outsides. `tools/check_board.py screws` |
| 4 | Tracks under the USB-C sockets' shells | Fixed: only ground and the socket's own nets there. `tools/check_board.py shells` |
| 5 | The 5 V converter's ground | Fixed: six vias more in and beside pad 9, two in each input capacitor's ground. On the front the chip's ground meets that of C233 and C231 (`tools/check_board.py loops`); C230's goes down through its own two vias |
| 6 | The supplies' ground | Fixed: four vias more at pads 24 and 9 of each |
| 7 | The supplies' thermistor | Fixed: moved between supplies 2 and 3, 12.5 mm from the chip of each; its own limit, 65 C, an estimate until the bench step "The supplies' heat" |
| 8 | The supplies' names beside the wrong terminal | Fixed: SUP1 to SUP4 beside each screw terminal, as the commands have it, and a line between one supply and the next |
| 9 | Two capacitors of each supply through the back | Fixed: VCC's and BOOT2's go to their pins on the front |
| 10 | The words about the XT60 | Fixed: "its + is marked on the front" |
| 11 | Names away from their sockets | Fixed before the report came |
| 12 | The pair to hub C | Routed again: 129 mm, all on the front over unbroken ground but for one place where D+ passes under D- for 2.5 mm; the legs differ by 0.4 mm |
| 13 | The contacts' tracks | Fixed: a net class of 0.4 mm |
| 14 | The hub crystals' long legs | Measured, and left: the longest is HC_XO, 16 mm and three vias, about 3 pF (estimate). The crystals want 10 pF, and 15 pF at each leg with the chip's few pF give 9 to 11: some 15 ppm (estimate) of the 500 that USB allows |
| 15 | ALL OFF looks like BOOT and RESET | Fixed: a frame round it and the largest letters of the three |
