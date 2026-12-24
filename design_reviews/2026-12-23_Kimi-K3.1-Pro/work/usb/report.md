# BenchPower rev A independent USB/controller audit

Reviewed commit: `cc9fa95851a0c2771d50b09c3f759464fc03e6da`. Scope: A3, A4, B3, B4, B6 and brief §4.2. No hardware was measured; no network, instruments, serial ports or mains were used. Manufacturer PDFs in `project/datasheets` are read-only. This audit is in progress; findings are entered as verified.

## Verdict

Provisional: do not order until all blocker/major findings below are resolved. The controller, hub/isolator, ordered-pair, USB-C and probe/Qwiic checks are not yet complete.

## Findings

| ID | Severity | Confidence | Question | Title | Smallest fix |
|---|---|---|---|---|---|
| USB-1 | major | verified (model limitation; hardware unmeasured) | B3 | HS eye evidence is neither worst-case nor end-to-end; the H0_UP model fails at 10 pF | Re-run with justified/maximum pin, switch and ESD capacitance and a full cable/retimer budget; shorten/reduce H0_UP discontinuities if it still fails, then measure the eye. |
| USB-2 | major | verified current path; resulting rail voltage unresolved | B4 | Powered-off 3.3 V rail is back-fed through the USB-C CC clamps | Isolate D530/D531 pin 5 from the logic rail while retaining a safe clamp (or use a rated high-voltage CC protector); recheck all connected pins and total off-state current. |
| USB-3 | minor | verified | B6 | Debug sockets do not meet the standard's zero-current unpowered failsafe requirement | Remove/isolate target-line pull-ups to local 3.3 V and put a failsafe input buffer in the controller UART RX path (or use an FT GPIO). |
| USB-4 | major | verified transient path; peak current unresolved | B6 | Qwiic “reverse blocking” permits up to 7 ms of reverse current before turn-off | Add immediate reverse-current isolation to each Qwiic power feed, or document and test the transient against a powered target with BenchPower off. |

## Findings in full

### USB-1 — HS eye evidence is neither worst-case nor end-to-end; H0_UP fails at 10 pF
- **Severity / confidence / question:** major; verified limitation of the supplied evidence, not a prediction of measured failure; B3.
- **Full location:** `sim/field/eyes.py:9-12,60-74,151-181` and `sim/field/usb.py:7-25`; H0_UP is U100.12/13 (`H0_UP_DP/DM`) to U120.31/30. Claim in `sim/README.md` table row `field/usb.py, field/eyes.py`.
- **Evidence:** the model itself says each chip is assigned an estimated 5 pF although 10 pF is allowed, and uses only the switch's typical 4.5 pF (`cap(2.25)` at each end). TS5USBC402 SCDS375A PDF p.7, AC Characteristics, gives `CON = 6.2 pF max`; p.5 gives `RON = 9 Ω max`. My unchanged-code rerun (`work/usb/eye_default.txt`) gives the advertised worst +20 mV at 5 pF, but the same stored S-parameters at 10 pF give **H0_UP 291 mV opening and −9 mV template margin**, exit 1 (`work/usb/eye_10pf.txt`). At 15 pF additional links fail (`eye_15pf.txt`). `main()` evaluates each copper link separately; it does not chain PC→isolator→two hubs→switch→jack, and contains no cable model despite the file/README description. It also cannot include the isolator/hubs' actual retiming and jitter. Thus “every eye open … every part at its worst” is unsupported, and the only quantitative stress I recomputed already fails.
- **Smallest fix:** first correct the evidence: use manufacturer or justified worst-case pin/ESD/TS5USBC402 capacitance, include the specified cable and an isolator/hub/repeater jitter-and-eye budget. If H0_UP still fails, reduce its capacitance/discontinuities and re-solve. Verify all eight ports, both switch states, with a USB HS eye/BER test on hardware before claiming 480 Mbit/s.

### USB-2 — Powered-off 3.3 V rail is back-fed through the USB-C CC clamps
- **Severity / confidence / question:** major; current path and arithmetic verified, final off-rail voltage unresolved without a load model or measurement; B4.
- **Full location:** every USB5–8 CC pin, e.g. J1500.A5 → `CC5A` → R1517 (2.2 kΩ) → `CC5A_R` → D530.1 → D530.5 → `3V3`. D530 also covers CC5B/CC6A/CC6B; D531 covers CC7A/CC7B/CC8A/CC8B. Generator: `gen/blocks.py:225-232,268-273`. The model's per-pin-only exception is `gen/build_model.py:63-91`.
- **Evidence:** the SRV05-4 function diagram on manufacturer PDF p.1 ties each I/O's upper steering diode to pin 5; its electrical table on p.2 gives `VBR = 6.0 V min` at 1 mA and `VF = 0.8 V typ / 1.0 V max` at 10 mA. Unlike the probe/Qwiic arrays, D530/D531 pin 5 is explicitly `3V3`. Therefore an externally powered CC line supplies the otherwise-off logic rail through the steering diode; the per-pin check accepts it only because each path is below an arbitrary 10 mA threshold. Recomputing one path: **(20−0.8)/2200 = 8.73 mA typ**, or 8.64 mA at the 1.0 V maximum diode drop; eight lines can source about **69 mA**, not the checked single-pin current. If the floating rail instead rises to the array's 6 V breakdown region, current remains roughly (20−6−0.8)/2200 = **6.0 mA per line** while 3.3 V devices are overvolted. The actual voltage depends on unspecified off-state loads and cannot be claimed safe from the resistor's power rating. `PLAN.md` §4 explicitly contemplates 20 V on CC.
- **Smallest fix:** retain a correctly rated CC clamp but prevent conduction into `3V3` when it is absent (for example a properly engineered one-way supply to the clamp, or a high-voltage CC-protection part). Recompute the clamp voltage at every expander/mux pin, total current from all eight CC lines, and 3.3 V absolute maxima with 12 V absent; add an off-board-powered CC fault test.

### USB-3 — Debug sockets do not meet zero-current unpowered failsafe behavior
- **Severity / confidence / question:** minor (small, verified back-feed currents; no functional failure or damage claimed); verified; B6.
- **Full location:** probe 1 J350.3 and J351.3 through R359/R358 to `3V3`; probe 2 J400.3/J401.3 through R409/R408 (`gen/blocks.py:345-356`). Controller UART target socket J301.1 → `DBG_RXJ` → R307 (4.7 kΩ) → `DBG_RX` → U300.43/GPIO29 (`gen/blocks.py:325-329`).
- **Evidence:** Raspberry Pi debug connector specification RP-003139-SP-4, PDF p.2, “Voltages,” requires **both hosts and targets** to survive 3.3 V+10% while unpowered continuously **and draw no current**; p.3 requires a host to read a 1.8 V target on pin 3. The probe input buffers and FT GPIOs satisfy the level direction, but each of the four external SWDIO/UART-RX lines has a 100 kΩ pull-up to the local rail. A powered target at 3.3 V with BenchPower unpowered therefore sources **33 µA per line** into `3V3` (36.3 µA at 3.63 V). More importantly, RP2350 datasheet PDF p.1333 identifies QFN-60 GPIO26–29 as non-FT; p.1336 limits their pin voltage to `IOVDD+0.5 V`. With IOVDD=0 and a standard 3.3 V host driving controller J301.1, R307 delivers approximately **(3.3−0.5)/4700 = 0.596 mA** into IOVDD, not zero. The 4.7 kΩ resistor limits current but does not make the socket failsafe.
- **Smallest fix:** delete the four target-line pull-ups or isolate them so they cannot draw current with local power absent; use an FT GPIO for controller UART RX or insert a unidirectional buffer with a failsafe input. Re-test each debug socket with either end powered and the other off. Keep the SN74LV1T34 input buffers: their PDF p.5 independent 7 V input absolute maximum and p.6 1.8 V input thresholds are appropriate for the probes' pin-3 inputs.

### USB-4 — Qwiic reverse blocking has a millisecond-scale back-power interval
- **Severity / confidence / question:** major (uncontrolled transient into the whole logic rail; damage not asserted); verified from the manufacturer timing, peak current unresolved; B6.
- **Full location:** externally powered J720.2/J721.2 → `QW1_3V3`/`QW2_3V3` → U720.6/U721.6 (OUT) → U720.1/U721.1 (IN) → `3V3`; `gen/blocks.py:404-416`.
- **Evidence:** the design treats TPS2553 reverse-voltage protection as if it prevented back-power. TPS2553 SLVS841G PDF p.7, Reverse-Voltage Protection, specifies **3 ms min / 5 ms typ / 7 ms max from reverse voltage to MOSFET turn-off** and only then `IREV = 1 µA max`; §8.3.2 on PDF p.15 explicitly says reverse current `(VOUT−VIN)/rDS(on)` is present before turn-off. The DBV switch resistance is 85 mΩ typ, 135 mΩ max over temperature (PDF p.6). Thus a target supplying Qwiic pin 2 while BenchPower is off drives the local input rail for up to 7 ms; a 3.3 V ideal source into 0 V has an initial resistor-only value of 24–39 A, limited in reality by the target, cable, local capacitance and loads. Those limits are not designed or measured here, so neither target safety nor the resulting 3.3 V waveform is established. Steady-state reverse leakage after turn-off is correctly small.
- **Smallest fix:** put reverse-current isolation with immediate/specified disabled-state blocking in each Qwiic feed (while preserving the 3.3 V socket range), or explicitly accept and characterize the 7 ms interval with a powered-target hot-plug test. Add total rail capacitance and worst target source capability to the check rather than treating `IREV` as the whole fault response.

## Answers by question

### A3 — three RP2354A controller minimal circuits and blank-chip programming
In progress.

### A4 — USB2514B hubs and ADuM3165 isolator
In progress.

### B3 — USB data and high-speed eye evidence
In progress.

### B4 — USB-C CC/VBUS behavior and back-power
In progress.

### B6 — debug probes and Qwiic
In progress.

## §4.2 exhaustive ordered-set audit

The final table will enumerate every endpoint-to-endpoint path and pin, including both TS5USBC402 states. `PASS` means verified against the netlist/generator and cited documentation; it does not mean measured on hardware.

| Set / state | Ordered path (reference.pin, endpoint pin, net) | Verdict | Evidence |
|---|---|---|---|

## Checked and found right

In progress.

## Unresolved items and required measurements

In progress.

## Methods and reproducible artifacts

Local clone: `work/usb/project`; scratch and generated audit artifacts: `work/usb/` and `work/big/`. `TMPDIR=work/big/tmp` and `PYTHONDONTWRITEBYTECODE=1` are used for commands. No full build is run.
