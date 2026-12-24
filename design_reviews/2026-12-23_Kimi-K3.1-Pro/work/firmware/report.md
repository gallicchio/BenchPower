# Independent firmware, safety, bring-up, and publishing audit

**Revision:** `cc9fa95851a0c2771d50b09c3f759464fc03e6da` (`cc9fa95`)  
**Scope:** F1–F4, G1–G3; firmware safety/output/interlock/budget/I²C/watchdog/flash/USB/PIO, models and bring-up, documentation consistency and public claims.  
**Method:** static inspection of an independent local clone under `work/firmware/project`; no hardware, instruments, serial, mains, network, or full build. Any executable checks use independently written scripts with temporary storage under `work/big/tmp`.

## Status

**Complete; static firmware/bring-up verdict: do not energize an unattended DUT or order on the strength of the current evidence.** Resolve FIR-1 and FIR-7 in firmware, make the runner fail closed (FIR-2), and add the missing protection/rating tests (FIR-3/FIR-8) before relying on the board. The remaining findings are documentation/model corrections and publication cleanup. No real-hardware behavior was measured.

## Findings

### FIR-1 — major — F2/F3 — high confidence (verified by source trace): a failed live CC command can disable unplug protection while high VBUS stays on

**Locations:** `firmware/src/outlet.c:176-198` (`port_attached`, `port_cc`), `firmware/src/outlet.c:203-223` (the same state-before-I/O pattern for data/swap), `firmware/src/outlet.c:674-705` (`watch`), `firmware/src/board.c:68-80` (contact/Qwiic failures only queue an error), `docs/COMMANDS.md:5` (failed commands allegedly change nothing).

**Reachable reproduction:** configure SUP1 for 9 V, select it on USB5, unlock and turn USB5 on with the default 0.5 A CC offer, and attach a 5.1 kΩ Rd so `seen` becomes true. During `:PORT:CC 5,3`, lose NACKs for the CC transaction, then restore the bus before the periodic expander audit. No CC hardware state need change. Nevertheless `port_cc` first clears `seen` and writes `cc=3`, `cc_side`; it returns only `bad_line()` and does not turn the outlet off. `:PORT:CC? 5` now says 3 A while the hardware still offers 0.5 A. The actual Rd is about 0.41 V, but the new software threshold is 0.8 V, so it is no longer recognized. Because `seen` is false, `watch` keeps `missing=0`; unplugging the board therefore leaves 9 V fed to the open socket. A partially applied multi-line update has additional ambiguous CC states. `:PORT:DATA` similarly changes its queryable state before a failed write, contradicting the blanket command guarantee.

**Evidence:** `port_attached` chooses thresholds from the new software `cc`, not from read-back hardware; `watch` deliberately cannot miss a board that was never `seen`. The existing unplug test (`firmware/test/test_board.py:850-866`) covers a working offer and an intentionally never-seen board, not a failed change after attachment.

**Smallest fix:** treat any live CC write/read-back failure as unknown power-control state: invoke the hardware all-off path and latch `LOST`; only commit `cc`, `cc_side`, and the reset of `seen` after successful read-back of all six drive/direction pairs. Add NACK-at-every-byte tests for CC/data/swap and repeat the unplug test after a failed offer change. Apply the same all-off escalation to failed contact-open and Qwiic-power-off writes; otherwise a transient fault can leave a contact closed or 3.3 V present after the failed OFF command. Narrow the documentation claim for commands that intentionally trip off on a safety failure.

### FIR-7 — major — F2/F3 — high confidence (verified by source trace): `HOST:LOST DROP` is inert in the USB bootloader

**Locations:** `firmware/src/board.c:19-43` (the only host-loss watchdog), `firmware/src/commands.c:598-604` (explicit bootloader entry), `firmware/src/main.c:21-30` (three hangs enter the bootloader before `board_start`), `firmware/src/hal_rp2350.c:352-357` (ROM entry does not return), `docs/COMMANDS.md:200-222`.

**Reachable reproduction:** turn outputs on; issue `:HOST:LOST DROP`; then `:SYSTem:BOOTloader` and remove the PC cable. The expanders retain the outputs, but the ROM never calls `board_task`/`host_watch`, so the configured five-second shutdown never occurs. The same state follows three watchdog hangs: `main` enters the ROM before settings, all-off monitoring, or USB command handling starts. This contradicts the HOST section’s unconditional “everything off”; the later statement that bootloader outputs hold does not disclose that it overrides DROP.

**Evidence:** host loss is firmware-only (`PIN_HOST_PRESENT` polling), not wired to `ALLOFF_N`. Existing host-loss tests exercise the running main loop, while boot tests do not combine DROP, live outputs, and subsequent host removal.

**Smallest fix:** preferably add a hardware host-loss-to-all-off path for the DROP configuration. In firmware, at minimum make every bootloader entry turn outputs off when `kept.drop_with_host` is set, and document that bootloader/ROM residence is otherwise HOLD regardless of the setting. Add DROP+bootloader and DROP+third-watchdog-hang tests with outputs initially on.

### FIR-2 — major — F4 — high confidence (verified by control-flow trace): bring-up continues into loads and shorts after prerequisite failures

**Locations:** `bringup/run.py:128-153`; step order in `bringup/steps.py:92-259`; narrow fault tests in `bringup/test_bringup.py:14-46`.

**Reachable reproduction:** run the full sequence with the existing planted fault `back OUT6 1.5` (or a failed `*TST?`, dead expander, or residual output voltage). `all_off` records a failure, but the loop does not inspect `r.bad`; it proceeds to `each_alone`, `each_loaded`, `short`, supply-to-port, and lock tests. An assertion from `b.do()` is likewise caught and converted to a result, then the next step runs. The only unconditional `:OFF` is in the outer `finally`, after every remaining step and operator prompt. Thus a board that failed “everything off” or a limit test can next be connected to a 10 Ω load or a dead short. `--cold` also enters `finally` with `b=None` and misleadingly prints that the board does not answer.

**Evidence:** the planted-fault harness calls only the one expected step, so it proves detection, not safe sequencing. There is no test that a failed prerequisite blocks the next step.

**Smallest fix:** fail closed after any `r.bad`: issue/verify `:OFF` immediately, stop the run, and require explicit operator action before restarting at the failed prerequisite. Reserve a clearly marked `--continue-unsafe` diagnostic mode for collecting later failures, never as the documented default. Skip serial cleanup when `b is None`; add a full-run test asserting that the step after a planted failure is never called.

### FIR-3 — major — F4 — high confidence (verified by coverage inspection): the bench sequence does not exercise the all-off path for X4/high-voltage outputs or three of the four CC offers

**Locations:** `bringup/steps.py:177-191` (`usb_c`), `bringup/steps.py:194-208` (`supply_to_port`), `bringup/steps.py:247-259` (`button`), generated `bringup/BRINGUP.md` steps 9, 10, and 13.

**Evidence:** `usb_c` never issues `:PORT:CC`; it tests only the reset-default 0.5 A offer and only classification A/B/NONE. It never checks the advertised 1.5 A or 3 A levels, one-sided offers, or the stated 0.41/0.98/1.72 V values. The button test energizes only USB1 (X1), OUT1 and a contact (X3). It never turns on SUP1–4 or an unlocked supply-fed USB-C port (X4), so a missing X4 reset connection or a converter remaining enabled can pass the complete automated bench sequence. `supply_to_port` uses nothing attached and never tests detach-at-high-voltage.

**Smallest fix:** at each USB-C port, measure CC A/B with 0.5/1.5/3 A, both plug orientations and each one-sided setting, including an open pin and Rd. Before the button test, turn on at least one output per expander, SUP1 at a nonzero voltage, Qwiic and a contact; separately verify an unlocked 9 V supply-fed USB-C port is physically disconnected and discharged by the button and by unplugging its Rd fixture. Check every output, not just OUT1.

### FIR-8 — major — F4/G2 — high confidence (verified by test-matrix inspection): rated current, low-voltage operation, and aggregate rail limits are absent from bring-up

**Locations:** `bringup/steps.py:132-159` (`each_loaded`), `bringup/steps.py:268-292` (`BY_HAND`, especially lines 280-292), public targets in `README.md:25-28` and `docs/COMMANDS.md:107-111`.

**Evidence:** the automated load is 10 Ω: each supply sees 5 V/0.5 A before a 0.3 A constant-current test. The manual heat test reaches 20 V/3 A (60 W), and “an hour of everything” uses 12 V/4 A, 6 A in total over USB1–4, and two 12 V outputs at 3 A—not the full 8 A 5 V rail or 8 A 12 V group condition. No step applies 0.8 V or the claimed transition to full current at 1.0 V, and no clear step applies 5 A to a supply. The 5 V step test reaches 3 A on each of two ports (6 A), not 8 A. Thus the prescribed bench program can pass while low-voltage current capability, a 5 A current-limit error, or an 8 A aggregate thermal/voltage defect remains undetected.

**Smallest fix:** add a gated electronic-load matrix at 0.8 V (with its derating), 1.0 V/5 A, 12 V/5 A/60 W, and 20 V/3 A/60 W, recording jack voltage/current and cutoff accuracy. Add an explicit combined 8 A 5 V + 8 A 12 V + supply-budget soak at the claimed input and ambient, with all temperatures and rail-end voltages recorded. Keep this after FIR-2’s prerequisite stop is fixed and use loads/cabling rated for the full current.

### FIR-9 — minor — F3 — high confidence: the documented CC examples advertise more current than the independent default limit allows

**Locations:** `docs/COMMANDS.md:23` (default 0.5 A limit), `docs/COMMANDS.md:43-49` (1.5/3 A CC examples with no matching `:PORT:LIMit`), `firmware/src/outlet.c:189-198` (no offer/limit consistency check).

**Reachable reproduction:** after `*RST`, follow the CC example `:PORT:CC 5,1.5; :PORT 5 ON`. CC advertises 1.5 A, but the monitor still trips at 0.5 A. The 3 A example has the same issue. This is safe from overcurrent because the monitor trips, but a student or agent can reasonably read “what the port says it can give” as setting the power limit and be unable to explain the cycling load.

**Smallest fix:** put an explicit warning beside the CC examples that CC is only an advertisement and never changes `:PORT:LIMit`; show a matching limit command. Prefer rejecting `cc > outlet.limit` unless a separate, clearly named override is intended, and enforce consistency when either value changes.

### FIR-4 — minor — F1/F2 — high confidence (datasheet-checked): the INA226 model clears a latched alarm on a Configuration write, unlike the specified part

**Locations:** `firmware/test/board_model.c:291-310`, especially line 306; matching firmware comment at `firmware/src/monitor.c:44-50`.

**Evidence:** the model sets `mon[m].alarm=false` after every Configuration write and raises a breach if that re-enables an outlet. INA226 SBOS547C, Mask/Enable `LEN` description (register 06h, datasheet p.27 in the supplied August 2026 revision), says a latched Alert remains active **until the Mask/Enable Register has been read**. The Configuration section (p.22) says writes restart conversion; it does not clear Alert. `CVRF`, a different flag, is what a Configuration write clears. Current firmware mostly does the safe thing by reading Mask/Enable to clear alarms, so this is a model/comment defect rather than a demonstrated live-output defect, but restart and fault-injection outcomes can differ from silicon.

**Smallest fix:** remove `mon[m].alarm=false` from the Configuration-write model and correct the firmware comment. Retain clearing only in the Mask/Enable read model, and add a test proving that a Configuration write does not clear a latched hardware alarm on the real-chip checklist.

### FIR-5 — minor — G2/publishing — high confidence: the datasheet page implies an INA237 can be substituted and supported

**Locations:** `docs/DATASHEETS.md:20`; actual behavior in `firmware/src/monitor.c:38-49`; explicit contradiction in `firmware/README.md:48-50` and `PLAN.md:140`.

**Evidence:** the datasheet page says “either can be fitted” and that firmware reads the maker ID to tell them apart. In fact firmware reads INA226 register `FEh`; INA237 places `MANUFACTURER_ID` at `3Eh` (INA237 SBOSA20A, Table 7-20), uses different conversion/limit registers, and is deliberately rejected as missing. An outlet with one fitted stays off. The pin compatibility statement is true, but the page does not say that substitution is unsupported and nonfunctional.

**Smallest fix:** write “pin-compatible, but **not a supported substitute**: INA237 is rejected and its outlet stays off” in `docs/DATASHEETS.md` and any purchasing/substitution notes. If support is intended, identify by die/manufacturer registers and implement/read back the INA237-specific configuration and alert thresholds.

### FIR-6 — note — G2/publishing — verified: the published cut count and cost rounding are not aligned

**Locations:** `firmware/README.md:35` says 1500 wires; `firmware/emu/README.md:35` and `PLAN.md:126` say 1552. `README.md:37` says about $1,035 landed; `PLAN.md:115,142` says about $1,034.

**Evidence:** these are generated/test-summary claims for the same revision, not different test scopes. The cost difference is only rounding but needlessly makes two public answers.

**Smallest fix:** generate the counts and cost summary from one result file, or write “1552 cuts” and one rounded cost consistently. Do not update the count by hand without rerunning `cuts.py` when the netlist changes.

## Independence/process note

A broad documentation grep unexpectedly returned matches from other `design_reviews/` reports despite the intended scope. Their technical contents are not evidence for any finding here; all findings above and below are independently supported by the pinned source/datasheets. No `design_reviews/README.md` was read.

## F1–F4 answers

### F1 — RP2350 hardware layer

Statically, the peripheral choices and generated pin numbers agree: I²C0 on GPIO0/1 and I²C1 on GPIO2/3; SPI1 RX/CS/SCK/TX on 8/9/10/11; ADC0/1 on 26/27; GPOUT0 on 21. The compile-time assertions cover those constraints. SPI mode 1 at 8 MHz, the 48/6 MHz ADC clock, 400 µs mux settling, 2 mA ADC-pad drive, and the 20 MHz four-instruction PIO LED waveform are internally consistent with their cited timings. `open_drain` forces `GPIO_OVERRIDE_LOW`, so a software error cannot actively drive the all-off/probe/Qwiic lines high.

The hardware I²C path has bounded 2 ms operations, waits for STOP completion, reinitializes a stuck peripheral, and uses at most nine recovery clocks; the restart-in-write test is valuable. Flash uses one 256-byte page in the last sector, CRC plus read-back, and a single-core interrupt-critical section. USB descriptors consistently place reset at interface 2, declare self-powered operation, and prevent a host-selected ROM activity GPIO. The 2 s watchdog is fed in long waits, distinguishes the SDK’s 100 ms flash reboot request, and restarts without intentionally changing expander outputs.

Defects/limits are FIR-4 (INA model), FIR-7 (ROM host-loss behavior), and the remaining real-silicon unknowns below. No wrong pin mapping or static PIO/SPI/I²C timing error was established. Emulation is evidence, not proof of the SDK/chip’s actual STOP, flash, brownout, watchdog, or converter-disable behavior.

### F2 — safety, interlock, limits, restart, and budget

The main power sequence is fundamentally sound: `begin` verifies shared and local monitor configuration/limit/arming before enable; rest-low enables are floated rather than driven low; release opens data and both USB-C power sources before clearing an alarm; supplies are discharged with enable still present; live-jack and converter read-back checks fail off. Budgeting reserves each enabled outlet’s limit, uses 5.21 V/90% for rail USB, 12 V for direct outputs, the greatest present/target supply voltage/92%, and separately enforces 8 A rail, 8 A 12 V, 60 W per supply, and the programmable input-watt ceiling. Supply current is rounded down to 50 mA. Restart adoption reads converter data twice, compares jack voltage, rejects unknown limits, and re-locks an unlocked-but-off USB-C port.

The concrete exceptions are FIR-1 (half-applied CC/output commands) and FIR-7 (DROP in ROM). The shared input/rail monitor can be reconfigured while loads remain on after a detected register loss; the fixed fuse/input protection remains, but this needs an oscilloscope/fault test to establish the unprotected interval. No ordinary command sequence was found that bypasses the per-supply ceiling, the locked-port 5.4 V software check, the 60 W check, or the aggregate budget.

Intentional residual behavior: an unlocked port whose Rd was never seen stays on, including with CC OFF (`test_a_board_pulled_out_of_an_unlocked_port`, `firmware/test/test_board.py:850-860`). That is documented and tested, so it is not counted as a new defect; it makes UNLOCK unsuitable as a general unattended mode and deserves a conspicuous fixture warning.

### F3 — commands as a student/agent meets them

The parser rejects nonfinite numbers, limits lines to 511 characters, supports the documented separators/units, checks argument counts/ranges, and stops a semicolon list after an error. Stop numbers prevent queued pre-fault commands from re-enabling outputs; `*RST` does not clear a stop. Blocking cycle/pulse behavior is documented, as is the hardware red button.

FIR-1 disproves “a failed command changes nothing” during bus faults; FIR-9 covers the CC/limit trap. `:PORT:ATTached?` deliberately works only with a live offer on both CC wires; an unlocked port with CC OFF or a never-seen board has no detach protection. These should be highlighted as operational rules, not left to a parenthetical. Asynchronous faults can also intentionally turn an output off while a limit/voltage command returns an error, so the blanket guarantee needs a safety-fault exception.

### F4 — bring-up order and missing faults

The cold resistance checks precede power, metered rails precede controller ADC trust, identity/self-test precedes deliberate outputs, and no-load mapping precedes loads and shorts: that ordering is good. FIR-2 defeats it in practice by continuing after failures. FIR-3 identifies missing X4/all-off, high-voltage detach, and CC-offer tests; FIR-8 identifies the absent rated-current and aggregate-load envelope. No hardware steps were run in this audit.

## G1–G3 answers

### G1 — feature priorities before spending the order estimate

1. **Fix the fail-safe command and ROM cases first (FIR-1/FIR-7), then make bring-up fail closed (FIR-2).** More channels or features would not compensate for an open high-voltage socket or an unsafe test sequence.
2. **Add temperature sensing at the two far converters, U3100 and U3400.** `bringup/steps.py:280-282` says the single TH501 is 12.5 mm from U3200/U3300 but 37 mm from the outer pair and “hardly feels” one alone; protection falls back to the converter’s own 175 °C shutdown. The two currently unused MUX1 channels in `gen/pins.py:38,54` are enough for the outer pair. This is higher value than more I/O.
3. **If DROP is a safety feature rather than a convenience, give host loss a hardware route to the existing all-off/reset line.** ROM and a blank/hung controller cannot implement a five-second timer. Do not spend the board spin on USB PD or more outlets; the explicit non-PD high-voltage unlock should instead be made a conspicuous fixture mode.
4. **Keep the two debug probes, per-outlet lights, voltage inputs, and contacts.** They directly serve unattended diagnosis and the runner’s load/find workflow. Do not add channels until the current matrix in FIR-8 passes. After a week, the likely convenience request is named, persistent safe profiles (per-supply ceiling/current/ramp and per-port source/limit) that never auto-enable on restore; at present only input calibration and host-loss policy persist (`firmware/src/settings.h:4-12`).
5. **Publish the connector limitation prominently:** the fitted USB-A connector is rated 1.5 A while commands permit a 2 A trip threshold. This is a known accepted risk, not a new finding here, but a 2 A-rated connector would remove it cheaply if stock permits.

### G2 — documentation consistency

Confirmed consistent: the 406 W current `PLAN.md`/`docs/DESIGN_NUMBERS.md` budget (the review brief’s 417 W is stale); 5 mm versus 5.05 mm is rounding; the ten-page PDF is one block page plus nine generated sheets; the budget example’s 103 W is 7 + (3 + 3 + 2) × 12; README and PLAN consistently say that nothing is measured and distinguish designed-for values from measurements.

Inconsistent or needing qualification: FIR-5 (INA237 substitution), FIR-6 (cut count/cost), FIR-8 (rating evidence missing even after the listed bring-up), FIR-9 (CC offer versus limit), and the unconditional command/host-loss claims in FIR-1/FIR-7. `README.md`’s 2 A USB-A target exceeds the fitted connector’s documented 1.5 A rating (`docs/DATASHEETS.md:52`). USB-C’s 3.3 A and 12 V output’s 3.5 A maxima are trip-threshold headroom, not the README’s 3 A continuous target; say so to prevent continuous operation at the trip setting.

The 60 V isolation entry is explicitly unmeasured, which is good, but the only prescribed barrier test is 32 V (`bringup/steps.py:279`), so completing bring-up still supplies no 60 V evidence. Keep it as a design objective, not a verified rating. The $1,035 cost is an estimate tied to stock, duty, and an unbuilt release package; it is not evidence of a firm quote.

### G3 — five blind mutation designs and the checker expected to catch each

These are **static determinations**, not executed mutations, so the shared tree and parent’s build were untouched. “Netlist” means `NL.Netlist()` in `firmware/emu/netlist.py`; “PCB” means the independent `.kicad_pcb`, with the circuit model unchanged. Each should be run alone and the test must fail for the stated reason, not merely because the build could not run.

| Blind mutation | First existing checker expected to catch it | Static reasoning and limits |
|---|---|---|
| **Exchange SUP1/SUP2 enables:** netlist `swap("U3100.4", "U3200.4")` | `firmware/emu/test/test_wiring.py` → `walk.differ` during per-outlet activation; for a PCB pad-net swap, `tools/check_board.py::nets` | `walk.py` turns on SUP1/SUP3 and then SUP2/SUP4 and records actual `fed`, converter and outlet voltages. This exact enable-swap class is already in `test_wiring.py`; a corresponding firmware-table swap is also caught by `test_every_outlet_is_its_own` and bring-up `each_alone`. |
| **Reverse the USB5 alert steering diode:** netlist `swap("D1500.1", "D1500.3")` (BAT54C anode 1 and common cathode 3) | `firmware/emu/rules.py::monitor` may not reject it because its topology check is broad; `walk.differ` should catch altered USB5 feed/trip behavior during the over-limit walk | `netlist.devices()` models BAT54C direction explicitly, and the walk applies an over-limit load to every USB port. A physical part rotated on an otherwise unchanged PCB is a different fault: netlist/DRC cannot see orientation, so it needs the JLC rotation/maker-drawing and pin-1 silk checks plus bench limit verification. Do not claim this netlist mutation proves placement-orientation coverage. |
| **Halve USB1’s shunt:** netlist `change("R1105", "10m")` from 20 mΩ; or change only the PCB value field | `tools/check_board.py::values` for a PCB/model mismatch; for the firmware oracle, regenerate only `firmware/test/sim_wiring.h` from the mutated netlist, leave `src/board_tables.c` unchanged, then run `test_limit_trips` | Firmware still calculates codes for 20 mΩ, so the real trip moves to twice the requested current and measured current doubles. Merely running `rules.py::monitor` is insufficient because it accepts any shunt ≤25 mΩ; merely changing the raw netlist without regenerating the simulator’s independent wiring would not exercise the firmware oracle. A wrong physical part with unchanged documentation requires the loaded bring-up limit test. |
| **Move USB1 monitor bypass C1103 10 mm away while retaining both nets** | `tools/check_board.py::bypass` | `gen/place/tiles.py` has a weight-4 spring from C1103.1 to U1101.6; `bypass` computes pad-to-pad distance and fails above 4 mm. Netlist, ERC and ordinary DRC need not change. The existing C503 planted move independently exercises this checker. |
| **Cut one GND via inside U3100 pad 24 (TPS55288 exposed ground/thermal land)** | `tools/check_board.py::heat` | `heat` counts drills/vias colliding with TPS55288 pad 24 and requires three, specifically catching redundancy loss that net connectivity can miss. The existing planted fault is this exact class. For an arbitrary non-thermal GND via there is no universal “one fewer via” checker: DRC catches it only if connectivity is lost, so add a targeted current/thermal assertion where that via matters. |

**Required blind protocol:** copy only the board/netlist/firmware file being mutated into `work/firmware`, run the smallest selected checker with caches and temporary files under `work/big`, restore by recopying, and verify the unmutated control passes. Reject a result if the checker crashes or the mutation is coherently propagated to both model and oracle. None was executed here because the parent’s full build is active and static checker paths were sufficient for this answer.

## Checks found to be right

- **Generated-table independence:** firmware pins/addresses/shunts come from `gen/pins.py`, while simulator wiring is independently read from KiCad’s netlist (`gen/firmware_tables.py`). This is the right structure for G3-type faults, provided a mutation is not propagated to both.
- **Hardware-first off behavior:** expander lines rest as inputs, rest-low enables are never driven low, and failed power-output release invokes the bus-independent all-off wire (`firmware/src/lines.c`, `outlet.c:260-286`). This is stronger than relying on a firmware loop.
- **Alarm clearing discipline:** outlet release clears the INA alarm only after enables are opened; the simulator counts clearing under a live enable as a breach. The supplied INA226 datasheet supports Mask/Enable-read clearing (FIR-4 concerns the distinct Configuration-write model).
- **Supply transitions:** port-before-supply dependent shutdown, output-off discharge with enable high, 200 ms discharge timeout, live-wire rejection, and locked-jack discharge checks are all present and tested by focused mutations.
- **Stop/restart logic:** all-off events latch a numbered stop; waiting cycles re-check it; restart adoption does not invent missing limits or ceilings. The existing restart-in-I²C-write and wrong-readback tests target the important cases.
- **Parser and numeric checks:** nonfinite input is rejected, supply current rounds down, and the 60 W/rail/input calculations use conservative present/target voltage during ramps.
- **Bring-up basics:** cold shorts and isolation resistance precede power; blank-controller outputs and real metered rails precede firmware trust; per-outlet no-load mapping precedes loaded tests.
- **Independent power arithmetic:** `analyze_power.py` reproduced the model’s 756.1 mA 5 V, 1391.8 mA 3.3 V, and 793.5 mA input maxima with the documented extras. With no extras it computes 332.3 mA input, below the 0.40 A first-power screen; the latter therefore has a small but rational margin rather than contradicting the maximum-load table.
- **Publishing hygiene:** vendor PDFs are excluded and cited by page/table rather than copied; the public files plainly say no board exists and nothing is measured. A path/key scan excluding review content found no private absolute paths or key files in the publishable source.

## Unsupported or overbroad public claims

| Claim | Assessment |
|---|---|
| “A command that fails changes nothing” (`docs/COMMANDS.md:5`) | False under the reachable bus-fault sequence in FIR-1; safety failures also intentionally turn outputs off. Qualify it and fix state handling. |
| “When the PC’s 5 V is gone for 5 s: everything off” with DROP (`docs/COMMANDS.md:200`) | False while in the ROM/bootloader (FIR-7). |
| “Either [INA226 or INA237] can be fitted” (`docs/DATASHEETS.md:20`) | Pin-compatible only; INA237 is nonfunctional and rejected (FIR-5). |
| 0.8–20 V, 5 A from 1.0 V, 60 W, and 8 A rail/output-group targets | Clearly labeled design targets, not measured lies, but the listed bring-up does not close those corners (FIR-8). Do not turn them into production ratings without the added matrix. |
| 60 V isolation | Appropriately caveated as untested, but the prescribed test reaches only 32 V. No evidence supports raising the claim after bring-up. |
| USB-A at 2 A | The fitted connector is specified at 1.5 A. This is an acknowledged design risk; the public landing page should not leave that fact to PLAN/DATASHEETS. |
| 1500 versus 1552 cuts; $1,035 versus $1,034 | Same-scope inconsistencies (FIR-6), even though the cost delta is only rounding. |

## Unresolved items / required hardware evidence

1. **Real RP2354A/SDK behavior:** I²C timeout and STOP completion, restart in every byte/bit, watchdog scratch/reboot classification, ROM entry, flash erase/program duration and settings survival, USB enumeration through the real isolator/hubs, and measured PIO/ADC/SPI timing. Use a powered controller-only fixture before connecting DUTs; no serial or instruments were used here.
2. **INA226 latch behavior:** verify FIR-4 on the ordered silicon and then keep model and datasheet revision aligned. Test overload latch, reconfiguration, restart, and brownout without allowing a live re-enable.
3. **TPS55288 behavior:** measure EN-low register reset time, output-enable transitions, discharge current/time at 0.8/20 V, current limit and hiccup, external backfeed, and what happens if I²C dies during all-off. The current model resets registers immediately when enable falls.
4. **Fault injection on real buses:** held SDA/SCL, lost ACK at each output byte, transient versus persistent expander/monitor loss, controller reset mid-write, and a short all-off pulse. Verify not only final state but no intermediate energized pulse.
5. **High-voltage attachment cases:** locked/unlocked, CC OFF, one-sided offer, source/source DUT, unplug/replug with stored charge, controller restart, and ROM residence under HOLD and DROP. Measure the jack until below the documented safe threshold.
6. **Electrical/thermal envelope:** the matrix in FIR-8, real shunt/limit accuracy, USB voltage at the far connector under concurrent loads, individual converter temperatures, switch-node overshoot, dead-short repetition, and the 32 V isolation screen. A separate qualified procedure would be needed before any 60 V claim.
7. **Emulator provenance/coverage:** the supplied boot ROM is hash-pinned but not compared with a physical chip; real host/hub behavior and analogue overloads remain outside it. G3 physical orientation and arbitrary-ground-via variants need placement and bench checks beyond the listed static mutations.
8. **Execution limits:** the initial audit was static while the parent ran the full build. The follow-up below subsequently built the host simulator and dynamically confirmed FIR-1/FIR-2; the full target build, emulated suite, and G3 mutations were not run. All other execution-dependent conclusions remain static expectations.

## Commands and artifacts

- Cloned the supplied local `project` with `git clone --no-hardlinks --no-local`, checked out `cc9fa95851a0c2771d50b09c3f759464fc03e6da`, and worked only in that clone.
- Read the supplied INA226/INA237 PDFs with `pdftotext` to stdout; no datasheet was modified or reproduced here.
- `work/firmware/analyze_power.py` independently evaluates the circuit power tree with and without the documented extras. The later focused driver is `work/firmware/reproduce_followup.py`. `TMPDIR` was under `work/big/tmp` and bytecode generation was disabled.
- No project source, shared clone file, `REPORT.md`, or `RUN.md` was edited. No network, full build, instrument, serial-port, or mains command was used.

## Dynamic follow-up — FIR-1 and FIR-2 reproduced

From `D/work/firmware`, the exact final command is `sh followup_commands.sh`. It builds only the independent host simulator and runs `reproduce_followup.py fir1 fir2` with bytecode disabled and `TMPDIR` under `work/big/tmp`. Full output is in `followup.log`; build output is in `followup_build.log`; the command file and Python driver preserve the implementation.

- **FIR-1 confirmed.** At 9.005 V, USB5 was fed/unlocked with Rd B attached and a 0.5 A offer. `dead A 0x21` made the live `:PORT:CC 5,3` fail with -240; `dead ok` restored the bus before audit. Software then reported 3.0 A while measured CC levels stayed at the old 0.5 A values. After removing Rd and advancing 150 ms, USB5 remained **ON**, fed at **9.005 V**, unlocked, and reporting 3.0 A. A useful extra observation: `:PORT:ATTached?` changed B to a false A because open A (2.46 V) falls inside the software 3 A window while real B (0.38 V) falls below it; this preserves the appearance of attachment. The original safety premise is confirmed, with orientation misclassification also demonstrated.
- **FIR-2 confirmed.** With `back OUT6 1.5`, `itself` passed, `all_off` failed (20 checks, one failed), and the full runner immediately executed `each_alone` (80 checks, 20 failed), then `each_loaded`, `short`, and all later simulated steps. No premise was disproved.
