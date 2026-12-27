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
| 2026-12-23 | GPT-6.3 Astra, in two sittings, started through GitHub's Copilot CLI: [report](2026-12-23_GPT-6.3-Astra/REPORT.md) | commit bb62cd9, then 3ecaaa5 with the first 25 findings fixed: the whole board | do not order, both times; 25 findings and then 36 more, two of them blockers; all answered below. It took 4,741 credits (about $47) |
| 2026-12-23 | Kimi K3.1 Pro, through OpenRouter, with five helpers of its own: [report](2026-12-23_Kimi-K3.1-Pro/REPORT.md) and [theirs](2026-12-23_Kimi-K3.1-Pro/work) | commit cc9fa95: the whole board | do not order. Stopped by us after 36 minutes, when it had cost $16.77 and passed its limit of $15, so its report is unfinished: 9 findings in it and 33 in its helpers' reports; all answered below |
| 2026-12-24 | Claude Fable 5.2, in the author's session but another model, with eight helpers that had only the brief: [report](2026-12-24_Claude-Fable-5.2/REPORT.md) and [theirs](2026-12-24_Claude-Fable-5.2/work) | commit c70f50c: the concept, the parts, and the whole board again | **order it.** No blocker, no major finding; 13 minor and 5 notes. One resistor's value and the assembly remark changed, the rest is firmware and the manual; two are left open for the owner |
| 2026-12-26 | the author again (Claude Opus 5.6), with the shared guide's rules in hand and what five other boards' reviews found that day: [report](2026-12-26_Claude-Opus-5.6/REPORT.md) | commit bccf7f8 and its order files: from the concept to the pads, and the mechanical side | **order it,** with one line of the form changed (baking); 12 findings, none that would keep a board from working; six small improvements of the board, put in the same evening at the owner's word |

No person has reviewed it yet.

## What was found, and what was done

### From the concept to the pads, by the author again (2026-12-26)

Asked for by the owner: "another big top to bottom design review yourself, from concept all the way down to PCB pads and mechanical issues". Commit `bccf7f8`. [Report](2026-12-26_Claude-Opus-5.6/REPORT.md).
**The six improvements of the board (F2, F3, F4, F7, F9, F12) are in it since that evening, at Jason's word: "put the improvements in, but be sure they don't break anything".** How that was shown: section 7 of the report.

| # | Severity | Finding | Done |
|---|---|---|---|
| F1 | major for the order | "Bake Components: No", though the 21 lights of a board are moisture level 5a | Yes, about $8, in `mfg/order_form.py`; a check holds the row to the parts. The order files of 16:08 still said No |
| F2 | minor | No fiducials; the table of gates did not say so | Fixed: seven, with a check of the board file and one of the Gerbers |
| F3 | minor | A PC's cable pushed in live: 5.3 to 6.9 V at a pin that bears 6.5 (estimate) | Fixed: 0.47 ohm in the bead's place (R102), 5.7 V at the most |
| F4 | minor | The 12 V and 3.3 V planes 0.2 mm from the screw holes' walls | Fixed: 0.5 mm |
| F5 | minor | The edge with the USB sockets bends 2.7 to 4.3 mm under 10 N on a plug (estimate) | Rubber feet, in the bring-up's list and the shopping list |
| F6 | minor | A port's lock may stay open after its supply stood high while the port was off | In the manual, both simulators and a bench step that writes down which it is |
| F7 | note | The print "3A or SUP1" | Fixed: "5V 3A / SUP1 20V" |
| F8 | minor | Nobody asked for the USB-C sockets' shell legs to be soldered; they have no paste | Asked for in the remark and the assembly notes |
| F9 | note | Ground pours up to 23 mm from a via | Fixed: 137 vias; 14 mm at the most |
| F10 | note | `tools/plotted.py` passed a covered leg beside an open one | Mended, with a planted fault |
| F11 | note | The front does not say that the barrel jacks are centre positive | Left for a rev B; the back does |
| F12 | minor | Under the USB-C sockets' grounded steel shells runs the ports' own power, up to 20 V, under solder mask alone | Fixed: ink over it, with a check |

### The concept, the parts and the whole board again, by Claude Fable 5.2 (2026-12-24)

Asked for by the owner after the order was decided: "a high level review of the whole concept and parts selection and a second top to bottom
design review". Commit `c70f50c`. Eight helpers with nothing but the brief and one part of the board each, and the reviewer's own work on the
concept, the states the board can get into by itself, and six faults planted blind. **Its verdict: order it; no blocker, no major finding.**
[Report](2026-12-24_Claude-Fable-5.2/REPORT.md); the fixes are in the commit after it. **The gerbers and the placement file did not change;** the
BOM changed in one resistor's value.

| # | Its severity | Finding | Done |
|---|---|---|---|
| F1 | minor | JLCPCB has no drawing for the eight data switches (0.4 mm, 12 balls): their rotation can be seen only in the preview. The three coils' dots rest on one reading of JLCPCB's drawing | The assembly remark names all eleven parts and where ball A1 and the dot belong, and asks for an X-ray of the eight (`mfg/order_form.py`; the release fails if either part leaves the board). To be looked at first in the preview. **Until 2026-12-24, 15:24, that remark had 371 characters, and the form takes 200: it would have ended at the seventh name, before a word about ball A1 or the coils.** It has 195 now, and the release checks it |
| F2 | minor | A fuse switched straight onto a heavy load is a linear regulator for 28 to 47 ms: 20 V onto 6.7 ohm overheats it and it latches off; 12 V onto 4 ohm is at the edge | Said in `docs/COMMANDS.md`: switch on, then load; a port for more than 9 V at amperes goes on with its supply low. 4.7 nF stays: a faster rise would trip on capacitors. To be measured on the first board |
| F3 | minor | A supply's own current limit is good to about 0.2 A and unspecified below 3 A's sense voltage and under 2 V out; the manual promised steps of 0.05 A | Said in `docs/COMMANDS.md`. The bring-up asked a good board to hold 0.3 A within 0.1 A, and would have stopped there: it now judges 1 A from 15 V, and writes down what happens at 0.3 A |
| F4 | minor | A locked port could be given 5.4 V: inside the lock's hysteresis (closes again only under 5.02 to 5.37 V), and 10 mV under its lowest trip with the converter's 2 % | 5.25 V, in the firmware, its test, the manual and the bring-up |
| F5 | minor | The 5 V converter may limit from 10.9 A, before its monitor's 11 A switched everything off | 10 A, and `gen/design.py` checks that the monitor is first |
| F6 | minor | With the controller in reset, blank or in its boot ROM, its pad's pull-down left the all-off wire at 0.78 of the supply at the worst; the expanders ask 0.7 | R313 is 3.4 k: 0.91. A value already on the board; nothing moved |
| F7 | minor | The controller's low level on I2C was guaranteed to 0.41 V, the TPS55288 asks 0.4 | The four pads drive 12 mA: 0.14 V at the most |
| F8 | minor | `:HUB:RESet` let a hub wake with boards on its data lines, which it reads as straps: both high switches that port off | The hub's four switches are open round its reset. The simulated board counts ports that were connected as a hub woke; two planted faults |
| F9 | minor | Nothing watches a PC that hangs or sleeps with its 5 V still there | Added 2026-12-24, when the owner asked for the firmware to be written out: `:HOST:WATCH seconds`, a timer that every line feeds. **Off as delivered,** so nothing changes for a program that does not set it |
| F10 | minor | `*TST?` took the 5 V rail from 4.9 V; a good board can read 4.79 V, because the ADC's reference is the 3.3 V rail | 4.7 V |
| F11 | minor | A probe's three wires stay at 3.3 V on a board that is switched off | Said in `docs/COMMANDS.md` |
| F12 | minor | Every monitor reads its own bleeder, 1 to 4 mA | Said in `docs/COMMANDS.md`, with the figure to take off |
| F13 | minor | Of six faults planted blind, one was noticed by nothing: 1 uF where the isolator's regulator pin must have 0.1 uF. The rule allowed up to 1 uF | The rule is 0.09 to 0.11 uF, with its planted fault (`firmware/emu/test/test_rules.py`) |
| F14 | note | The input fuse carries 80 % of its rating at 20 A | Left: its table holds 100 % for four hours. The 30 A part fits the pads if the hour's test finds it hot |
| F15 | note | `gen/design.py` took the ceramics at half for the inrush where they are whole, and gave the buck's crossover for the boost | Corrected: 0.22 A at the most of the 0.42 A that the MOSFET bears for ever, for a quarter of a second; the check asks for 0.6 of it now; the comment says which mode |
| F16 | note | The isolator's crystal runs 25 to 150 ppm fast, by its sheet's own recipe | Left; the bring-up says where to measure it and what to change |
| F17 | note | 12 V for the outputs passes one 9.5 mm corridor of the inner plane | Left: 0.15 W there at 20 A |
| F18 | note | One way in: with the isolator or hub 0 dead a good board cannot be talked to | Added 2026-12-24: the same commands on the debug UART (J301, 115200 baud), tested at the emulated chip's pins. The bring-up says how to tell, and that J300 loads the controller regardless |
| after it | minor | **Found while fixing F6,** by the button sweep on the emulated board at another step: the button coming down in the middle of a converter's status byte takes its enable away, the rest of the byte reads as ones, and the firmware said "SUP1: more than 22 V stood on its output" beside the button's own error. One press in 160 | Fixed: nothing of a converter's answer is believed if the stop is down after it. The simulator can press the button inside that read (`press status`), with a test and its planted fault. And F6's faster wire needed the simulated board's step made finer and the firmware's wait tried on a slower wire, or two planted faults went unnoticed |

### After the reviews: found by running the probes' program (2026-12-24)

No reviewer's findings, but they changed the circuit, so they are listed here. Raspberry Pi's debugprobe had run on nothing; on the emulated chip at U350's
pins (`firmware/emu/README.md`) it showed two faults that every review had passed, mine included.

| # | Severity | Finding | Done |
|---|---|---|---|
| P1 | major | The probes could not debug anything. debugprobe never switches on the input of the pin that reads SWDIO back; an RP2040's pads have it on after a reset, an RP2350's do not | `firmware/boards/benchpower_probe.c`, added to debugprobe's build. A test builds the program without it and asks that the session fails |
| P2 | minor | SWDIO stood at 0.9 to 1.75 V at the buffers U351 and U401 whenever no debugger was connected: the probe's own pad pulls down with 36 to 113 k, against a pull-up of 100 k | R359 and R409 are 10 k: values only, nothing moved. The emulated board now has the probes' pads, and the suite fails with 100 k |
| P3 | note | The pad erratum E9, read again in full for every pin of the three RP2354As. The second review had asked only whether an input relies on the pad's own pull-down; the data sheet also says that an outside pull-down must be 8.2 k or less. It is in chips of revision A2: an enabled input between its levels feeds about 120 uA from 2.2 V | Nothing to change: no pin of an RP2354A has a resistor to ground, and none is read while only its pad's pull-down holds it. On an A2 chip two wires would rest near 2.2 V and not at zero (from the data sheet's description, not simulated): a Qwiic supply switched off with nothing plugged in, and a probe's SWCLK after a debugger has gone. Raspberry Pi mended it in revision A4, launched the RP2354 together with A4 and withdrew A2 from sale (their announcement of 2025-07-29, which does not say outright which revision an RP2354 is). **Which revision the board's chips are is still not known;** `picotool info -a` on the first board will say |

### The whole board, by Kimi K3.1 Pro (2026-12-23)

It rebuilt everything from a clone (27 stages, all passed) and then asked what no check had compared: **a rating of one part with the limit of another.** Three fuses could trip under
the firmware's own highest limits, one coil could saturate in an overload, and the USB calculation had left out the isolator's 19 pF. Numbers beginning with R are its report's; the others
are its helpers'.

| # | Its severity | Finding | Done |
|---|---|---|---|
| R003, FIR-1 | major | A bus fault while a live port's CC offer changes leaves 9 V on the socket after the board is pulled out | Fixed: the port goes off (`LOST`), and the offer counts as changed only once it has arrived. The same for data. A contact or a Qwiic socket that does not go off takes everything with it. Tested with the fault at each of the 13 transfers |
| R002, FIR-7 | major | `:HOST:LOST DROP` is dead while the controller is in its USB bootloader | Fixed: every way into the ROM (the command, `picotool`, three hangs) goes through one function, which switches everything off by the wire if `DROP` is chosen. Tested on the emulated chip with the real ROM; two faults of that emulator came out on the way |
| R004, FIR-2 | major | The bring-up goes on to loads and shorts after a step that failed | Fixed: it ends there, with everything off and seen to be. Steps with a load stop at the first wrong value |
| R005, FIR-3 | major | The bring-up tries no offer but 0.5 A, no pulled-out board, and the button on two chips of five | Fixed: all three offers on both wires, a new step that pulls a board out at 9 V, and the button with something on at every expander. The firmware used to hide a chip that the wire did not reach, by switching it off itself; now it says so (-240) |
| R006, FIR-8 | major | No bench step reaches the ratings: 0.8 V, 5 A, 60 W, 8 A + 8 A | Three steps for a person with an electronic load; the hour at the end is now 8 A, 8 A and 60 W together |
| PWR-1 | major | The 3.3 V converter's coil holds 2.35 A, the converter limits at up to 5.8 A | **True, and TI's sheet asks for more:** another coil, 7 mm, 7.5 A at the least. The converter and its input capacitors did not move |
| PWR-3, CIR-1, CIR-2 | major | Fuses may open under the highest limits that a command may set (3.47 A for 3.5, 1.95 for 2.0, 3.15 for 3.3) | Fixed: 825 ohm, 1.43 k and 866 ohm. The limits now stand once, in `gen/design.py`, which holds the fuses to them at the low end of their spread |
| USB-1 | major | The USB calculation assumes 5 pF at every chip, and calls it the worst case | True, and more so: the isolator's sheet says 19 pF. Recalculated, each link against its own template. With usual parts all pass; **with every part at its limit at once three ports are 1 to 4 mV under the 300 mV** at the plug. Said in `sim/README.md`; copper cannot mend it |
| CIR-3 | major | 5 A at 1.0 V rests on a guessed spread of the converter's limit | True: with its table's it is 4.9 A. We say 5 A from 1.1 V up, and it is checked |
| CIR-5 | major | At -60 V an input's pin is 2.0 V under ground, 1.6 allowed | The claim is -44 to +60 V now |
| CIR-6 | minor | +-35 V rests on the ADC's typical input resistance | Fixed: 37.4 k. 35.4 V are left if that resistance is 30 % higher |
| CIR-10 | minor | The contacts carry 0.8 A only up to 30 C or so | Said: 0.45 A at 85 C |
| R001 | minor | The key on the back does not explain the yellow light | Fixed |
| R007, FIR-9 | minor | The examples offer 3 A while the limit stands at 0.5 | Said beside them |
| R008, FIR-5 | minor | A note says that an INA237 fits as well | Corrected: only the INA226 |
| R009, FIR-6 | note | An old count of cut wires | Corrected |
| CIR-11 | minor | The ESD array's data sheet on file was another maker's | ST's is there now: 5.25 V, 3.5 pF at the most |
| CIR-12, CIR-15 | minor | No evidence for the barrel jack's 5 A and the pin headers | JLCPCB's listing says 5 A and 3 A a pin; noted, with the advice to take the screw terminal for 5 A by the hour |
| CIR-14 | minor | The 7 W for the unit itself leave out the lights at full white | They cannot be: the firmware's brightest is a quarter of that, for one light. 5.5 W for all of 3.3 V and 0.3 W for the lights |
| FIR-4 | minor | The simulated monitor lets go of its alarm at a write to its configuration; its sheet says two things | Left: the firmware clears an alarm by reading the register that both passages name, and the simulator calls either a fault while the outlet's line is high |
| LAY-1 | major | 1810 vias in pads are not marked as filled in KiCad's file | They are ordered so: `FABRICATION_NOTES.txt` and the remark ask for filled and capped vias, a choice for the whole board at JLCPCB |
| USB-4 | minor | A board on Qwiic may feed the unit for up to 7 ms | Only while the switch is enabled. With the unit off its sheet gives 1 uA |
| USB-3 | minor | A board on a debug socket feeds 0.6 mA into a unit that is off | True and left: far under what lifts the rail, and a bench step measures it |
| CIR-4 | minor | A supply set to 20 V may give 20.3, the USB-C socket is rated 20 | Left: 1.5 % over a rating that is for a connector's insulation |
| PWR-2, PWR-4, USB-2, CIR-7, CIR-8, CIR-9, CIR-13 | | The lock's comparator, a short on the 12 V planes, 20 V on CC, the clamps, the diodes at a short, VCC's capacitors | As before: I1, N10, N3, U2, P1 below, and the bench step that shorts each outlet twenty times. A dead short pulls the input under 8.5 V, where the LM74800 opens |
| its advice | | A thermistor at each outer supply; a wire from the PC's 5 V to the all-off line | Not in this revision: the heat model has a supply alone at 75 C, and holding the outputs when the PC goes is what this unit is for |

### The whole board, by GPT-6.3 Astra, second sitting (2026-12-23)

It looked at the board with the first sitting's findings fixed, and found 36 more. **Both blockers were in the firmware, and again in what happens after something
has gone wrong.** The rest of the firmware's are fixed with a test from the reviewer's own sequence and a planted fault each. Five parts have other values, on the same
pads: no copper moved.

| # | Its severity | Finding | Done |
|---|---|---|---|
| N28 | blocker | One wrong reading of a converter lets a 60 W supply be asked for 95 W | Fixed: every write to a converter is read back, a restart takes only two equal readings that agree with the voltage at the jack, and what cannot be read back goes off (`LOST`) |
| N29 | blocker | A line sent before the button was pressed switches 12 V on after it | Fixed: a stop holds until it is named by its number (`:STOP:CLEar 3`), which no line sent before it can know. `*RST` does not clear it |
| N27 | major | An "off" sent across an expander's reset can pulse an output on | Fixed: an enable is never driven low. Off is letting go of it, and its resistor pulls it down |
| N33 | major | Holding one hub in reset takes the next one's reset to 1.9 V, under the 2.0 it needs | Fixed: the power-good's pull-up is 6.8 k, 2.15 V at worst; `gen/design.py` checks one low and both low |
| N34 | major | After a restart a USB-C port may report the wrong way round | Fixed: what the port offers is read back first |
| N35 | major | Heat stops the ports but not the contacts, and a new pulse gets through | Fixed: one rule for everything that switches |
| N3 | major | 20 V on a CC wire feeds the dead 3.3 V rail through the clamp | True and left: 8.6 mA at most. With the unit on, the rail uses more than that by itself. With it off, no output has power to give, and the chips on the rail take 8.6 mA long before 3.3 V. The tap to the multiplexer carries 0.16 mA, of 20 allowed: readings of other CC wires may be wrong while that fault lasts |
| N9 | major | A port that is locked again can still hold a high voltage at its jack | Fixed: `OFF` answers when the jack is under 5.5 V, else -221; a locked port does not switch on over more; its light is yellow meanwhile |
| N10 | major | The input's slow gate is no protection against a short on the board itself | True: the fuse is, and the bench supply's limit at first power. The cold step now measures behind the input's MOSFETs: 12 V, 5 V on both sides of its shunt, 3.3 V and the three cores |
| N4 | major | A supply goes on, or counts as off, without a voltage at its jack being known | Fixed: both need a reading |
| N5 | major | The I2C edges take 250 ns, the converter's table wants 120 | Pull-ups of 1 k: 170 ns with 200 pF (estimate). The 120 are the converter's at up to 1 MHz; its text allows standard mode too, with 1000. A bench step looks at the edges |
| N6 | major | 100 V at an input, across a resistor made for 75 | The claim is withdrawn: 60 V |
| N7, N12 | major | The coils' saturation and heating were checked against the typical column | Fixed: against the column that every piece holds, peak for saturation and RMS for heating. All pass with the 5 V rail at 8 A |
| N16 | major | The 5 V rail was allowed 10 A for good | Fixed: 8 A, and nothing says 10 any more |
| N13 | major | The fuse opens on a short and then conducts again, at its limit | True (its data sheet, 7.3.5.4). The monitor's limit lies under the fuse's and latches: now a check in `gen/design.py`, and the simulated fuse does the same |
| N8 | major | The test of the 5 V rail could pass on a dead port | Rewritten: an electronic load, a probe on each side of the shunt |
| N14 | major | The lock test could end with the port already off for another reason, and joins two live supplies | Replaced: `:PORT:LOCK:TEST? 5` raises the port's own supply until the lock opens, with nothing connected. A planted fault shows that it can fail |
| N24 | major | One thermistor for four supplies, 37 mm from two of them | A heat model of the board (`sim/thermal.py`, held to TI's figure for its own board) says that a supply alone at 60 W stays under 75 C, and that all the budget allows brings the hottest chip to 109 C with this thermistor at 82; its limit is now 85 C, since 65 would have tripped at the permitted load. The bench step heats each supply alone. The converters stop themselves at 175 C. A sensor each is for a rev B |
| N26 | major | A good frame from an ADC may hold an old reading | Fixed: both chips must say the same of their readings |
| N2 | major | The PC side's clamp is made for 5.0 V, USB gives up to 5.25 | Fixed: ST's part, 5.25 V, same pads |
| N1 | minor | The relays' LEDs get less than the maker's 5 mA at worst | Fixed: 200 ohm, 5.4 mA at least |
| N11 | minor | The ADC's input resistance was taken at another clock | Fixed: 338 k, and the clock is now one number for the firmware and the arithmetic |
| N15 | minor | A copper case is named for loads it does not have | Its name says what it has |
| N17 | minor | The CC inputs float when nothing is plugged in | True and left: it costs supply current, 2 mA at most for all 24 (the expander's table). The firmware reads a CC wire only while the port offers something |
| N18 | minor | The supplies' output cans are called polymer | Corrected: aluminium electrolytic, 0.6 ohm |
| N19 | minor | The survey of polarity marks fails | The survey was wrong about cans; they have their "+". It runs at every build now, with a planted fault |
| N20 | minor | 63 filled holes are not marked as vias in the drill file | Named in the order notes, with a line for the remark field |
| N21 | minor | `PLAN.md` on the inner balls and the lights | Corrected. A light says what was commanded, and yellow says that an "off" jack still has a voltage |
| N22 | minor | Qwiic reports success although the stop was never seen | Fixed |
| N23 | minor | The same voltage on all sixteen inputs hides crossed ones | One wire, walked over the inputs; the others must stay at zero |
| N25 | minor | The converters' two grounds are joined all over | Left joined: solid ground under all of it, and each analog part has its own via into it. What TI's note is about is the gate drivers' current: their capacitor's loop came out of the field solve at 1.3 nH through a single via, so it now has four, as TI asks (SLVAER0C) |
| N30, N31, N36 | minor | A ceiling creeps up by a step at each restart; a current rounds up; two limits for a supply that feeds a port | Fixed |
| N32 | minor | A wrong value or a missing thermal via passes the board's checks | Fixed: `tools/check_board.py heat` and `values`, each with a planted fault |

Of the first sitting's, it calls some fixed only in part. **P1:** 10 uF at VCC is what fits; TI's own examples have 4.7 uF nominal, less than half of ours. **I1:** 4.2 V on the
comparator's pin is under its absolute maximum of 6.5. **U2:** as answered below.

### The whole board, by GPT-6.3 Astra, first sitting (2026-12-23)

**Nearly all of it held up** when read against the code and the data sheets. Most blockers were in what the firmware does after something has already gone
wrong: a restart with outputs on, a chip that is silent, a reset that did not arrive. The tests until then had one fault at a time and no restart in the
middle. Every fix in the firmware has a test made from the reviewer's scenario and a planted fault; the hardware's are new values on the same pads, so no
copper moved.

| # | Its severity | Finding | Done |
|---|---|---|---|
| I2 | blocker | An unlocked USB-C port that was off is still unlocked after a restart, unseen | Fixed: locked again at the restart. The interlock also asks where the supply is now, not only where it is going, and waits for it to come down |
| F9 | blocker | A converter that is silent at a restart is taken for off, and stays on | Fixed: what cannot be read back goes off (`LOST`) |
| F12 | blocker | A monitor that lost its limit gets the default 1 A at a restart | Fixed: that outlet goes off. A shared monitor that falls silent also takes off what hangs on it |
| M1 | blocker | A disconnected ADC reads a good 0.0000 V | Fixed: every frame's CRC and status word are checked, one retry, then -240 |
| F8 | blocker | The power budget counts a supply at its new voltage while it is still at the old; `RAMP 0` stops a ramp for good | Fixed: the higher of the two counts; `RAMP 0` finishes at once |
| F10 | blocker | A restart raises a ceiling of 3.3 V to 5.3 V | Fixed: the ceiling is then the voltage it has |
| U1 | blocker | 20 V on D+ or D- is the data switch's absolute maximum, and the hub may see 9.6 V for an instant | True, and claimed too much: `PLAN.md` section 4 promises the switch's 18 V only as its maker does, for a VBUS that touches D+; the bench no longer tries 20 V there |
| P3 | blocker | `OFF` drops the converter's enable before it has emptied its output: 254 uF then stay for seconds | Fixed: output off first, under 0.8 V in at most 125 ms, then the enable; the same after the button. The bleeder went from 10 k to 4.7 k: 3.5 s when nothing else works |
| F7 | blocker | A `CYCLe` that waits switches on again after the button or a lost PC | Fixed: nothing in that line switches on, error 102 |
| F1 | blocker | After a failed reset of an expander the firmware believes it, and may write old levels back | Fixed: each chip is read back; lines are made inputs before any level is written; no line is written to a chip that is not as it was left. A chip that neither resets nor answers still needs a hand on the plug |
| F4 | major | A broken thermistor is never hot | Fixed: it counts as hot for what it watches; heat latches until 10 C cooler |
| H1 | major | Holding hub A and hub C in reset pulls the other two hubs' reset to 1.66 V | Fixed: R198 and R199 are 47 k, 2.2 V at worst against the 2.0 V they need; checked by `gen/design.py` |
| D1 | major | The controller's debug UART is on two pins that are not fault tolerant | Fixed: 4.7 k in series, 0.9 mA at most from 5 V. `gen/build_model.py` now knows which pins have a diode |
| U2 | major | The TVS diodes let 32 V through, more than the fuse and the converter stand | True: they are for a plug's spark. Said in `PLAN.md` section 4; no small part clamps between 20 and 25 V |
| F5 | major | `DROP` is forgotten if the controller restarts while the PC is away | Fixed |
| F6 | major | A supply's 0.02 A fails at `ON`, 0.026 A becomes 0.05 | Fixed: 0.05 A at least, rounded down, and the query gives what is applied |
| C1 | major | A cable's marker is taken for a board; a port gives 5 V with nothing attached | The first fixed, by USB Type-C's thresholds. The second is what this unit is for, and is now said in `docs/COMMANDS.md`; what a port offers and its limit stay two settings |
| V1 | major | 5 V at a USB-C port is 4.73 V at worst: the rail's own shunt and the copper were not counted | Fixed: 0.1 % resistors in the feedback, 4.76 V with both counted |
| P2 | major | 5 A at 0.8 V is not certain, and 50 mV are lost after the point it regulates | True: 5 A from 1.0 V up, and the 50 mV, are in the README and `docs/COMMANDS.md` |
| F2 | major | A monitor whose alarm is masked still reads well | Fixed at every switch-on, when it may be read. While an outlet is on, reading that register would clear a real alarm |
| P1 | major | The converters' VCC wants more than 4.7 uF | Fixed: 10 uF, same land. About half is left at 5 V (estimate) |
| I1 | major | The lock's comparator sees 4.2 V from a supply at 20 V, over its recommended 1.5 V; its leakage was not counted | The leakage is (4 mV). 6.5 V is the pin's absolute maximum. The bench now tries the lock itself up to 20 V: the firmware refuses first, so nothing had |
| F3 | minor | Over-voltage at a supply is not reported | Fixed: an error. Short circuit and over-current both stay `CURRENT` |
| F11 | minor | `:OUTP? 1` is taken for `:OUTPuts?` | Fixed: `:OUTPUTS?`, and a test that no two commands share a short form |
| T1 | minor | `*TST?` measures 3.3 V against itself; the longest pair is 132 mm, not 129 | True: the bench now measures that rail with a voltage input, which has its own reference; the length is said by `tools/check_board.py` and no longer typed into the bench's steps |

### The whole board (2026-12-23)

The [report](2026-12-23_Claude-Opus-5.6/REPORT.md) has the 17 findings that were fixed before the reviewed commit, each with what was done. Of those on the commit:

| # | Finding | Done |
|---|---|---|
| N1 | The pairs to hub A and hub C run side by side for 21 mm | Left: 1.5 % of the signal at most, by a field solve. The bench now reads two drives at once, one behind each hub |
| N2 | More than one supply at 60 W for long wants a fan | Not by the heat model made since (`sim/thermal.py`): hottest chip 109 C with three supplies at 60 W and the rest at its rating. The remark is gone from the README; the bench step "The supplies' heat" measures it |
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
| 7 | The supplies' thermistor | Fixed: moved between supplies 2 and 3, 12.5 mm from the chip of each; its own limit, first 65 C and now 85, from a heat model, until the bench step "The supplies' heat" |
| 8 | The supplies' names beside the wrong terminal | Fixed: SUP1 to SUP4 beside each screw terminal, as the commands have it, and a line between one supply and the next |
| 9 | Two capacitors of each supply through the back | Fixed: VCC's and BOOT2's go to their pins on the front |
| 10 | The words about the XT60 | Fixed: "its + is marked on the front" |
| 11 | Names away from their sockets | Fixed before the report came |
| 12 | The pair to hub C | Routed again: 129 mm, all on the front over unbroken ground but for one place where D+ passes under D- for 2.5 mm; the legs differ by 0.4 mm |
| 13 | The contacts' tracks | Fixed: a net class of 0.4 mm |
| 14 | The hub crystals' long legs | Measured, and left: the longest is HC_XO, 16 mm and three vias, about 3 pF (estimate). The crystals want 10 pF, and 15 pF at each leg with the chip's few pF give 9 to 11: some 15 ppm (estimate) of the 500 that USB allows |
| 15 | ALL OFF looks like BOOT and RESET | Fixed: a frame round it and the largest letters of the three |

### By eye, across the boards, and the copper on a finer grid (2026-12-24, evening)

Three reviewers of another session (Claude agents; one looked at pictures of this board, one at how Jason's boards connect to each other, one at the order files), and one question from it. The first
two would order the board; the third found eight parts misplaced in the order files (not on the board), and would order once they are mended. None found a fault that needs a
change of the board.

| # | Finding | Done |
|---|---|---|
| **B1 (order files)** | **The upload file places the eight MOSFETs of the supplies (Q3100 to Q3401, AON7544) 0.68 mm off: every lead beside its pad.** JLCPCB draws them from another zero; `FOOTPRINT_CHECK.txt` said "NOT moved" and the check after it allowed for that | Fixed in the program, and the release of 2026-12-24 15:24 is void. The zero is now where most of each of their pads lies on ours (`mfg/footprint_check.py`), 0.677 mm for these eight. U210, the 5 V converter, was 0.08 mm off by the same fault and is moved too. The check after placing (`simulate()`) is no longer given the fit and forgives nothing; + and - of two-pad parts are read from JLCPCB's drawing (`polarity()`, from ECP5-white-rabbit); and every release plants its faults: moved parts put back, every part 0.5 mm off, every part turned round |
| C1, D1 (order files) | The notes did not say when the stock was asked, and INA226 goes fast; setup and stencil were counted for two sides | The notes give the time and name it; the cost counts one side |
| C3 (order files) | Connectors stand over all four edges; the remark does not say which may have rails | Left: the remark asks for rails and tabs clear of them, and the production file is confirmed by Jason, as `FABRICATION_NOTES.txt` says |
| B1 (interfaces) | A board that charges its capacitors at its start trips its USB-C port: ECP5-white-rabbit takes 3.5 to 3.9 A for 0.7 ms, the port's monitor judged by 0.33 ms, and its limit goes to 3.3 A | Fixed in the firmware, for USB ports and 12 V outputs: a reading takes 2.1 ms, in which that start is 1.4 to 1.8 A. Averaging would not have helped: the chip compares its limit after every single conversion (SBOS547C, figure 6-1). An overload now lasts up to 4.4 ms (it was 0.8), a short as long, at the fuse's own limit; the input's and the 5 V rail's monitors are as quick as before. Tests with six planted faults; a bench step, "A board that starts" |
| The same, what it costs | A short on a USB-C port whose limit is under 2.2 A, while the other ports really draw more than 5.8 A, now more likely takes the 5 V rail's monitor (10 A) with it, and everything goes off | Left: until the fuse's 4.2 A are cut off the rail is over its limit, and the converter would give up 0.26 ms later |
| C1 (by eye) | The front says "3A or SUP1" at USB 5 to 8: neither 5 V, nor that it can be 20 V | In the first lines of `README.md` and `docs/COMMANDS.md`. The print, on 2026-12-26: "5V 3A / SUP1 20V" |
| D1, D2 | Short necks: 0.41 mm at U210's pin 6, 0.54 mm in SUPPLY 2's output | Left: under 1 C and 20 mW (the reviewer's figures); `docs/COPPER.md` has both paths |
| D3 to D5 | D300 has no name; some part numbers over vias; the printed date is a day old | Left for a rev B. What D300 says is now in `docs/COMMANDS.md` |
| D1, D2 (interfaces) | USB-A is printed "5V 2A" and its socket is rated 1.5 A; the barrel jacks' pin is 2.0 mm | The first is in the README. For the second: leads with a plug of 5.5 x 2.1 mm, not 2.5 |
| The copper on a finer grid | `sim/pi/dc.py` joined cells across gaps in the copper, as ECP5-white-rabbit's copy did, where that hid a via at 3.2 A | Mended: cells are joined only where all between them is copper; each path is solved on two grids that must agree; the fault is planted (`sim/test_sim.py`). **No via is over its limit** (0.93 A of 1.4 at the most). The 12 V bus at 20 A is denser than it was said to be, 1.14 A/mm and not 0.89: 34 C by the formula for a lone strip, 6 C with its loss spread by two planes. SUPPLY 1 to USB 5 drops 128 mV and not 106: allowed are 160, from USB-C's 4.75 V at the jack |

