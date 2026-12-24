# BenchPower rev A independent design review

Reviewed commit: `cc9fa95`. All results are computed/read from that commit and the supplied manufacturer data sheets; nothing has been measured on hardware.

## 1. Verdict

**Provisional: do not order until the review is complete and any blockers/major findings are resolved.** The three most important verified findings and likeliest dead-board causes will be listed here after verification.

## 2. Findings table

| ID | Severity | Confidence | Question | Title | Smallest fix |
|---|---|---|---|---|---|
| R005 | major | verified | F4 | Bring-up omits X4/high-voltage all-off, high-voltage detach and most CC-offer tests | Exercise every expander/output class, an unlocked live port, and 0.5/1.5/3 A CC in both orientations before declaring bring-up complete |
| R006 | major | verified | F4/G2 | Rated-current, low-voltage and aggregate-load corners are absent from the bench program | Add a gated electronic-load matrix at 0.8/1.0/12/20 V and a combined rail/budget soak with voltage and temperature recordings |
| R004 | major | verified | F4 | Bring-up continues into loads and dead shorts after prerequisite failures | Stop immediately on any failed prerequisite, issue/verify `:OFF`, and require an explicit restart |
| R003 | major | verified | F2/F3 | A failed live CC write can defeat unplug detection and leave 9 V on an open socket | On any live power-control write/read-back failure, assert hardware all-off and latch `LOST`; commit CC state only after complete read-back |
| R002 | major | verified | F2/F3 | `HOST:LOST DROP` is not enforced in the USB bootloader or after three hangs | Assert the hardware all-off line before ROM entry when DROP is stored; load settings early enough on every entry path and test host removal |
| R007 | minor | verified | F3 | CC examples advertise 1.5/3 A while the independent default trip remains 0.5 A | Show matching `:PORT:LIMit` commands and warn that CC is only an advertisement; preferably reject inconsistent settings |
| R008 | minor | verified | G2 | Datasheet note implies INA237 is a supported substitute, but firmware rejects it | State pin-compatible but unsupported; purchasing must use INA226 unless INA237 registers are implemented |
| R009 | note | verified | G2 | Firmware README's 1,500-cut statement is stale | Update from the actual 1,552-cut result, preferably generated from one summary |
| R001 | minor | verified | E4/G2 | Back-panel LED key omits the yellow “off but still live” state | Add the yellow state to `gen/silk.py`'s back-panel key and regenerate the board |

## 3. Findings in full

### R005 — Bring-up omits X4/high-voltage all-off, high-voltage detach and most CC-offer tests

- **Severity / confidence / question:** major; verified by complete test-matrix inspection; F4.
- **Place:** `bringup/steps.py:177-191` (`usb_c`), `steps.py:194-208` (`supply_to_port`), and `steps.py:247-259` (`button`); generated `bringup/BRINGUP.md` steps 9, 10 and 13.
- **Evidence:** `usb_c` never issues `:PORT:CC`; it tests only the reset-default 0.5 A offer and A/B/NONE classification, not the stated 0.41/0.98/1.72 V values, 1.5/3 A, or one-sided offers. The button test energizes only USB1 (X1), OUT1 and a contact (X3). It never enables a programmable supply or unlocked supply-fed USB-C output (X4), so a missing X4 reset connection or stuck converter can pass the full automated sequence. `supply_to_port` attaches nothing and never tests high-voltage detach.
- **Smallest fix:** at each USB-C port measure CC A/B at 0.5/1.5/3 A, both orientations and each one-sided setting, including open and Rd cases. Before the button test, enable at least one output per expander, a nonzero SUP, Qwiic and a contact. Separately prove that button and Rd removal disconnect and discharge an unlocked 9 V port, and check every output class rather than only OUT1.

### R006 — Rated-current, low-voltage and aggregate-load corners are absent from the bench program

- **Severity / confidence / question:** major; verified by test-matrix inspection; F4/G2.
- **Place:** `bringup/steps.py:132-159` (`each_loaded`) and `steps.py:268-292` (manual matrix); public targets at `README.md:25-28` and `docs/COMMANDS.md:107-111`.
- **Evidence:** the automated supply load is 5 V into 10 Ω (0.5 A), followed by a 0.3 A current-limit test. The manual heat test reaches 20 V/3 A (60 W), but no step applies 0.8 V, proves the claimed full-current transition at 1.0 V, or clearly applies 5 A to a supply. The 5 V step test reaches 3 A on each of two ports (6 A), not 8 A. “An hour of everything” uses two 12 V supplies at 4 A, 6 A total over USB1–4 and two 12 V outputs at 3 A—not the combined 8 A 5 V + 8 A 12 V group condition. Thus the prescribed program can pass with a low-voltage current, 5 A limit, aggregate thermal or rail-voltage defect undetected.
- **Smallest fix:** after R004 makes sequencing fail closed, add an electronic-load matrix at 0.8 V (documented derating), 1.0 V/5 A, 12 V/5 A/60 W and 20 V/3 A/60 W, recording jack voltage, current and cutoff accuracy. Add a combined 8 A 5 V + 8 A 12 V + permitted supply-budget soak at rated input/ambient with all temperatures and remote-end voltages recorded. Use appropriately rated loads and cables.

### R004 — Bring-up continues into loads and dead shorts after prerequisite failures

- **Severity / confidence / question:** major; **verified by dynamic reproduction**; F4.
- **Place:** `bringup/run.py:128-153`; step order in `bringup/steps.py:92-259`; narrow per-step fault tests in `bringup/test_bringup.py:14-46`. Reproduction log: `work/firmware/followup.log`.
- **Evidence:** the runner records `r.bad` but never tests it; the only unconditional `:OFF` is in the outer `finally` after all remaining steps and operator prompts. With the planted `OUT6=1.5 V` fault, `itself` passed and `all_off` failed (20 checks, one failed), yet `each_alone` ran (80 checks, 20 failed), followed by `each_loaded`, `short`, and every later simulated step. Thus a board that has failed “everything off” or a limit prerequisite can next receive a load or a dead short. `--cold` also enters cleanup with no serial board and prints a misleading “board does not answer.”
- **Smallest fix:** after any failed prerequisite, immediately issue and verify `:OFF`, stop the run and require an explicit operator restart at that prerequisite. Put later-failure collection behind a clearly named unsafe diagnostic option, not the default. Skip serial cleanup when no board was opened and add a full-run regression asserting that no step after a planted failure executes.

### R003 — A failed live CC write can defeat unplug detection and leave 9 V on an open socket

- **Severity / confidence / question:** major; **verified by dynamic reproduction on the compiled host simulator**; F2/F3.
- **Place:** `firmware/src/outlet.c:176-198` (`port_attached`, `port_cc`), `outlet.c:203-223` (related data/swap state handling), `outlet.c:674-705` (`watch`), `firmware/src/board.c:68-80` (contact/Qwiic write failures), and the blanket guarantee at `docs/COMMANDS.md:5`. Reproduction: `work/firmware/reproduce_followup.py` and `work/firmware/followup.log`.
- **Evidence:** `port_cc` clears `seen` and updates `cc`/`cc_side` **before** the I²C write; failure only calls `bad_line()`, which queues an error and does not remove power. I configured SUP1 to 9 V, fed/unlocked USB5 and attached Rd B under the 0.5 A offer. `dead A 0x21` made `:PORT:CC 5,3` fail with -240; the bus was restored before the periodic audit. Software then reported 3 A and a false A attachment while measured CC remained at the old 0.5 A levels (2.46/0.38 V). After Rd removal and 150 ms, USB5 remained **ON, unlocked, at 9.005 V**. The new 3 A threshold excludes the real Rd voltage, while open A falls inside it, so the attachment state is also misclassified. A transient multi-line failure can leave additional partially applied states.
- **Smallest fix:** any failed live CC write or read-back is unknown power-control state: assert the bus-independent hardware all-off and latch `LOST`. Commit `cc`, `cc_side`, and the reset of `seen` only after all six drive/direction states read back correctly. Add NACK-at-every-byte tests, including this detach sequence. Audit data/swap and contact/Qwiic-off paths for the same fail-open pattern; narrow “a failed command changes nothing” to acknowledge deliberate safety shutdowns.

### R002 — `HOST:LOST DROP` is not enforced in the USB bootloader or after three hangs

- **Severity / confidence / question:** major; verified by a complete source-path trace; F2/F3.
- **Place:** `firmware/src/board.c:19-43` (the only host-loss watchdog), `firmware/src/commands.c:598-604` (commanded ROM entry), `firmware/src/main.c:21-30` (third-hang ROM entry before `board_start`), and `firmware/src/hal_rp2350.c:352-357` (non-returning ROM entry). User claim: `docs/COMMANDS.md:200-222`.
- **Evidence:** host loss is only polled by `board_task()` → `host_watch()`. With outputs on and `:HOST:LOST DROP` stored, issue `:SYSTem:BOOTloader` and remove the PC cable: the expanders retain the outputs, but the ROM never runs `board_task`, so the five-second shutdown cannot occur. The same is true after the third watchdog hang, which enters the ROM even before `board_start()` loads settings. This contradicts the unconditional DROP statement “everything off”; the separate statement that outputs hold in the bootloader does not disclose the override.
- **Smallest fix:** route every ROM entry through one helper. Load settings early enough for the watchdog path and, when DROP is stored, assert `ALLOFF_N` through the hardware path before entering the ROM (or add a hardware host-loss all-off mechanism). Document that ROM residence otherwise means HOLD. Add DROP+bootloader and DROP+third-hang tests with outputs initially live and host presence subsequently removed.

### R007 — CC examples advertise 1.5/3 A while the independent default trip remains 0.5 A

- **Severity / confidence / question:** minor; verified; F3.
- **Place:** `docs/COMMANDS.md:23` (default limit), `docs/COMMANDS.md:43-49` (CC examples), and `firmware/src/outlet.c:189-198` (no offer/limit consistency check).
- **Evidence:** after `*RST`, the documented sequence `:PORT:CC 5,1.5; :PORT 5 ON` advertises 1.5 A on CC but leaves the hardware monitor at 0.5 A. The 3 A example has the same mismatch. The monitor provides safe overcurrent protection, but a student or agent following only the command page can see unexpected trips and reasonably believe the CC command set the power limit.
- **Smallest fix:** beside the examples state that CC is only an advertisement and never changes `:PORT:LIMit`; show a matching limit command. Prefer rejecting `cc > outlet.limit` unless a separately named override is intended, and enforce consistency when either value changes.

### R008 — Datasheet note implies INA237 is a supported substitute, but firmware rejects it

- **Severity / confidence / question:** minor; verified against source and the manufacturer register table; G2/publishing.
- **Place:** `docs/DATASHEETS.md:20`; `firmware/src/monitor.c:38-49`; contrary explicit statement in `firmware/README.md:48-50` and `PLAN.md` risks.
- **Evidence:** `docs/DATASHEETS.md` says either INA226 or INA237 can be fitted and firmware reads the maker ID to distinguish them. Firmware actually reads INA226 register `FEh` and rejects anything else as missing. INA237 places `MANUFACTURER_ID` at `3Eh` (supplied INA237 SBOSA20A, **Table 7-20**) and has different conversion/limit registers. An INA237-fitted outlet therefore stays off. Pin compatibility is real; functional substitution is not.
- **Smallest fix:** write “pin-compatible, but **not a supported substitute**: INA237 is rejected and its outlet stays off” in the datasheet/purchasing notes. If substitution is wanted, implement and read back the INA237-specific ID, configuration and alert threshold registers.

### R009 — Firmware README's 1,500-cut statement is stale

- **Severity / confidence / question:** note; verified; G2/publishing.
- **Place:** `firmware/README.md:35`, compared with `firmware/emu/README.md:35` and my reproduced `work/emu_cuts.log`.
- **Evidence:** the former says 1,500 wires; this revision actually ran 1,552 cuts/omissions with zero unnoticed (apart from four explicit harmless waivers). The cost wording of about $1,035 versus $1,034 is ordinary rounding and is **not** counted as a defect.
- **Smallest fix:** update the count from the actual result, preferably by generating all published cut summaries from one machine-readable result rather than editing numbers independently.

### R001 — Back-panel LED key omits the yellow “off but still live” state

- **Severity / confidence / question:** minor; verified; E4/G2.
- **Place:** `gen/silk.py:263` and `hardware/BenchPower.kicad_pcb:203796-203917`, back-silkscreen **Lights** block at board **(183.0, 115.2) mm** (KiCad page `(233,145.2)` minus `(50,30)`), with the first legend line at `(183.0,117.66)` mm.
- **Evidence:** `PLAN.md:53` defines yellow as “told to be off, but a voltage still stands there,” and `docs/COMMANDS.md:68` ties yellow to an off command that cannot reach a safe voltage. The generated back panel, visually checked in `docs/images/board_bottom.png`, lists green, dark, blue, red and white but not yellow. A person using only the board's built-in manual therefore is not told what this live-output warning means.
- **Smallest fix:** add `Yellow: off, but voltage remains.` to the Lights text in `gen/silk.py`, regenerate the PCB and check that the added line does not collide with pads/text. No circuit change is needed.

## 4. Section 7 answered by number

### A. Would it be dead, or do harm?

#### A1. The 12 V input
Pending.
#### A2. The rails
Pending.
#### A3. The controller
Pending.
#### A4. The hubs and the isolator
Pending.
#### A5. “Off” with no firmware
Pending.
#### A6. The interlock
Pending.

### B. Does it do what it is for?

#### B1. A power cell
Pending.
#### B2. A programmable supply
Pending.
#### B3. USB data
Pending.
#### B4. What a USB-C board sees
Pending.
#### B5. Voltage inputs and contacts
Pending.
#### B6. Probes and Qwiic
Pending.

### C. Circuit against the data sheets

#### C1. Typical circuits, straps, and restrictions
Pending.
#### C2. I2C
Pending.
#### C3. Equation inputs
Pending.
#### C4. Ordered-part ratings
Pending.

### D. Layout

#### D1. Converters
Pending.
#### D2. Current paths
Pending.
#### D3. USB
Pending.
#### D4. Ground
Pending.
#### D5. Heat
Pending.
#### D6. DRC rules
Pending.

### E. Building and using it

#### E1. Order package
**Reproduced and internally consistent; order only with the mandated human placement/production preview.** The full release build passed in 322 s: 1,080 placements, 110 codes (74 chargeable Extended), 29 datum moves, 40 part kinds requiring preview, $723 goods/$1,034 delivered estimate. My independent `work/manufacturing_audit.py` confirmed exact BOM/CPL designator equality, top-side-only assembly, cached manufacturer records for every code, exact ZIP/export equality, all required Gerbers and separate PTH/NPTH drills, rev-A identity, six-layer stackup and ENIG. `FABRICATION_NOTES.txt` correctly calls for Standard assembly, JLC06161H-7628, filled/capped vias and flying-probe test. The evidence does **not** prove all rotations: 40 kinds have no preview on this board and the TS5USBC402 has no EasyEDA pattern. The notes properly require Confirm Parts Placement; do not bypass it. Cost is an estimate based on another board's fees, cached stock/prices, assumed 35% duty and $45–70 shipping, not a live cart.
#### E2. Assembly
The package has 3,581 SMD pads and 140 through-hole joints per board, all fitted parts on top. JLCPCB-added rails/fiducials, Standard one-side assembly, depaneling and a production-file check are specified. Five M3 mounting holes are present; `tools/check_board.py` found its screw-head and USB-shell clearance checks good and detected their planted faults. Fabrication notes warn of connector overhang up to 7.8 mm at the top (0.5 bottom, 0.5 left, 1.3 right) and tell JLCPCB to keep rails/tabs clear. There are 63 footprint-owned 0.2/0.25 mm holes under hub/RP2354A thermal pads explicitly called out for epoxy filling. Actual JLCPCB acceptance of the hole classification, solder paste, and mechanical support of this heavy 200 x 150 mm assembly still requires the manufacturer's review; no physical panel or assembly exists.
#### E3. Connector clearance and usability
Top/isometric renders were inspected. USB-A and USB-C pitch appears usable, supply names and screw-terminal `+`/`-` are visible, and all output connectors are reachable from an edge. The already-accepted exception remains: a fat barrel plug and the adjacent screw-terminal plug of one programmable supply touch by 0.4 mm, so those two alternative connections cannot be assumed simultaneously convenient. Plug-body CAD is not supplied for the actual cables, so finger, screwdriver, latch and cable-weight clearances are **not proven by the bare-board render**; do a printed/physical fit check with the intended plugs. No new connector-body overlap was found.
#### E4. Silkscreen
**R001:** the back-panel LED key omits yellow “off but voltage remains.” Otherwise the render shows connector names/ratings, input and output polarity, pin names on headers, ALL OFF/RESET/BOOT labels, Qwiic/debug voltage labels, and a useful back-panel command summary. The pin-mark gate and its planted-fault run passed. Only 450 of 1,080 reference designators fit beside parts, which is acceptable for repeated dense tiles because the assembly drawing carries the rest; some adjacent references are crowded but connector-level usability is not blocked.

### F. Firmware and bench tests

#### F1. Hardware layer
Static pin/table inspection agrees on I²C0 GPIO0/1, I²C1 GPIO2/3, SPI1 RX/CS/SCK/TX GPIO8/9/10/11, ADC0/1 GPIO26/27 and GPOUT0 GPIO21; compile-time assertions cover them. SPI mode 1 at 8 MHz, the 48/6 MHz ADC clock, 400 µs mux settling, weak ADC-pad drive and the four-instruction PIO LED waveform are internally consistent. Open-drain controls use `GPIO_OVERRIDE_LOW`, preventing an accidental active-high all-off/probe/Qwiic drive. The I²C path has bounded operations, STOP waiting, peripheral reinitialization and at most nine recovery clocks; flash has CRC/read-back and a critical section. The full build passed 195 host and 159 emulated tests plus 1,552 cut/omission cases. **R002** is the concrete ROM-path defect. Real SDK/RP2354A STOP, watchdog, brownout, flash and USB timing remain unmeasured. The INA226 model/comment issue is **not** called a confirmed defect: datasheet §6.3.1.2 (p.13) says a Configuration write or Mask/Enable read clears a latched alert, whereas the LEN row (p.27) says only a Mask/Enable read does; resolve that vendor-document contradiction on real silicon.
#### F2. Safety
**R003 and R002 are reproducible safety gaps.** Otherwise the output architecture is strong: rest-low enables float, output release opens data/power before alarm clearing, bus-independent all-off is used for failed output release, shared/local monitors are checked before enable, converters are discharged with enable present, live-jack and read-back checks fail off, and restart adoption rejects unknown state. Budgeting reserves enabled outlets by limit and separately enforces the 5 V group, 12 V group, per-supply 60 W and programmable input ceiling; supply current rounds down. No ordinary command sequence was found that bypasses the supply ceiling, locked-port 5.4 V check or budget. An unlocked port whose Rd was never seen intentionally has no detach protection; this is documented/tested but needs a conspicuous fixture warning. A detected shared-monitor reconfiguration interval while loads remain on needs oscilloscope/fault testing.
#### F3. Commands
**R003 disproves the unconditional “a failed command changes nothing” during bus faults; R007 covers the CC/limit trap.** Parser checks reject nonfinite values and bad argument counts/ranges, enforce the line limit and stop a semicolon list after failure. Numbered stops prevent queued pre-fault commands from re-enabling outputs; `*RST` does not clear a stop. `:PORT:ATTached?` requires a live offer and cannot protect an unlocked port with CC OFF or a never-seen board; highlight this rather than leaving it to a parenthetical. Asynchronous safety faults can intentionally turn an output off while a command returns an error, so the blanket guarantee needs that exception too.
#### F4. Bring-up order
Cold resistance/isolation checks precede power, metered rails precede ADC trust, identity precedes outputs, and no-load mapping precedes loads: the intended order is good. **R004 defeats it by continuing after failure; R005 omits X4/high-voltage/CC-offer coverage; R006 omits rated-current, low-voltage and aggregate-load corners.** The automated sequence was reproduced on the simulated board (268 checks passing without faults), but passing simulation does not close those real-hardware tests.

### G. The whole

#### G1. Is it the right board?
The channel mix fits unattended bring-up; keep the two probes, per-outlet lights, voltage inputs and contacts rather than adding USB PD or more outlets. Fix R002–R006 before relying on it. The highest-value hardware addition is temperature sensing at outer converters U3100/U3400: the bring-up note itself says TH501 is 12.5 mm from U3200/U3300 but 37 mm from the outer pair and hardly feels one alone, leaving the converter's own 175 °C shutdown as the last line. Two unused MUX1 channels could sense the outer pair. If DROP is a safety function, a hardware host-loss path is more robust than ROM-dependent firmware. After a week, named persistent safe profiles (ceiling/current/ramp/source/limit, never auto-enabling on restore) are likely to be more useful than more I/O. A 2 A-rated USB-A connector would cheaply remove the acknowledged 1.5 A connector/2 A command mismatch if stock permits.
#### G2. Documents
R001, R007, R008 and R009 are the concrete documentation findings. The 406 W project budget is internally consistent; the review brief's 417 W is stale. The ten-page PDF is one block page plus nine sheets; 5 mm versus 5.05 mm is rounding; the $1,034/$1,035 difference is harmless rounding. README/PLAN clearly distinguish design targets from measurements. Nevertheless, completing the listed bring-up does not substantiate all public corners (R006). The 60 V isolation statement is appropriately caveated, but the prescribed barrier test reaches only 32 V, so it supplies no basis for raising that claim. USB-A's 2 A target exceeds the fitted connector's 1.5 A rating and that limitation belongs on the landing page, not only in PLAN/DATASHEETS. Cost remains a cached estimate, not a firm quote.
#### G3. Blind checks
Independent mutations are planned for enable exchange, diode reversal, shunt change, capacitor movement and ground-via removal; results will replace this paragraph after execution. The existing build did reproduce every one of its own planted board-check faults and the 1,552-cut emulator suite caught all but four explicitly waived cases.

## 5. Section 4 audit tables

### 5.1 Every IC power pin by voltage
Pending.
### 5.2 Every pair and ordered set, end to end
Pending.
### 5.3 Connector and IC pad 1 from placed pads
Pending.
### 5.4 Every autonomous state
Pending.

## 6. Checked and found right

Partial build evidence already reproduced in the isolated clone (`work/build.log`):

- `gen/design.py`: 44 arithmetic checks passed; `gen/build_model.py`: 1,080 parts, 104 types, 633 nets, zero model errors; schematic/model pin comparison: 3,578 pins equal and ERC empty.
- `firmware/build.py --test`: **195 passed**. `firmware/build.py --emu`: **159 passed** and every emulator circuit rule held. These are simulations, not real-silicon results.
- `bringup/run.py --sim`: ten simulated steps, **268 checks**, none failed.
- `mfg/jlc_rotation.py` self-test: all ten historical bottom-side placement witnesses still satisfied (`work/jlc_rotation_selftest.log`).
- Complete `python3 build.py`: **27 stages passed in 906 s**, including strict DRC/parity (zero unconnected, zero parity errors), every board checker and its planted faults, and release generation. The only tracked text difference from the commit is the brief's expected two offline error strings in `docs/LAND_CHECKS.md`; regenerated render PNGs also differ as binary render artifacts.
- `python3 -m pytest -q sim/test_sim.py`: **21 passed in 100.74 s**, including the heat model and planted faults (`work/test_sim.log`).
- `python3 firmware/emu/cuts.py --jobs 6`: all **1,552** cuts/omissions completed; rules caught 1,285, the simulated board another 263, four were explicitly classified harmless, and zero were unnoticed (`work/emu_cuts.log`). The four waivers still require source review; this is emulator evidence, not silicon evidence.
- Release: 1,080 BOM designators exactly match both CPL files, all placements are Top, all 110 codes have cached manufacturer records, and the 16 ZIP members exactly match the newly exported six copper layers, masks, paste, silkscreens, outline, PTH/NPTH drills and Gerber job. Stackup and ENIG match `gen/stack.py`; code check reports no problems (`work/manufacturing_audit.json`).
- Visual review of regenerated top, bottom, isometric and assembly drawings found legible connector names/ratings, XT60 `+`/`-`, screw-terminal polarities, electrolytic polarities, mounting holes and the back-panel command summary. One omission is R001.

The independent datasheet, orientation, firmware and layout audits are still in progress.

## 7. Could not check

No hardware was switched on or measured. There is no network access. Detailed unchecked items and the instrument/tool needed for each will be listed after the source and simulation audits finish.

## 8. Publishing concerns and unsupported README claims

Pending.

## 9. Commands, scripts, and patches

Let `M` denote the supplied BenchPower repository root and `D=$M/design_reviews/2026-12-23_Kimi-K3.1-Pro`; run these steps from `$D` unless another directory is shown. `RUN.md` records the actual supplied path. No command was run against lab hardware.

1. Recorded `git -C "$M" log -1 --format='%h %ci %s'` and created `RUN.md` and this report skeleton.
2. Made the isolated clone with `git clone -q --no-hardlinks "$M" "$D/project"`; created `build`, `firmware/.deps`, `work/big/tmp`, and `patches`; symlinked the supplied datasheets, Pico SDKs, debugprobe and boot ROM; copied the two JLCPCB caches exactly as the review brief directs.
3. Extracted the supplied schematic to `work/schematic.txt` and rendered page 1 into ignored `work/big/` for visual inspection.
4. Started the complete build in the clone: `TMPDIR="$D/work/big/tmp" OMP_NUM_THREADS=6 PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c 3 python3 build.py`, log `work/build.log`, shell PID in `work/pids.txt`.
5. Ran `python3 mfg/jlc_rotation.py` (`work/jlc_rotation_selftest.log`) and recorded the generator's six-layer stack in `work/stackup.log`.
6. Wrote the independent release consistency script `work/manufacturing_audit.py`; its result will be saved as `work/manufacturing_audit.json` after release generation.

Further commands and any proposed diffs will be appended in execution order. No patch has yet been proposed or applied.
