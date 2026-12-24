# Independent circuit audit — BenchPower rev A @ cc9fa95

**Scope.** Netlist and sources are from the independent clone at `cc9fa95851a0c2771d50b09c3f759464fc03e6da`. Circuit locations below are relative to `work/circuit/project/`; PDF page/table references are to the supplied files in `project/datasheets/` (read-only). The netlist has 1,080 components and 3,578 connected nodes. No generated `MODEL_CHECKS` result is treated as manufacturer evidence. This was a static audit only: no build, network, instruments, serial, or mains.

Severity means **High** = possible damage or a principal rating is not delivered, **Medium** = functional/protection guarantee fails or is not demonstrated, **Low** = limited budget/documentation error. Confidence is in the stated circuit/rating comparison, not in a prediction of failure. Each question is the design decision needed to close the finding.

## Findings

### CIR-1 — USB-A cannot be rated 2 A with the chosen connector

- **Severity / confidence:** High / high.
- **Question:** Should USB-A be limited to 1.5 A, or should the connector and protection be changed for a real 2 A rating?
- **Refs / pins / locations:** J1100, J1200, J1300, J1400, pin 1 VBUS (`hardware/checks/netlist.net:18924-19166`); U1100, U1200, U1300, U1400 pin 9 ILM and their 1.5 kΩ programming resistors (`gen/blocks.py:46-58,188-193`); firmware limit (`firmware/src/outlet.c:554`).
- **Evidence:** The actual Connfly DS1095 drawing, `ds1095.pdf` p1, specifications 4–5, says **1.5 A max, 30 V max**. `README.md:29` says 2 A and firmware permits 2.0 A. Independently, TPS25947 p9 electrical table gives only about 0.89 of nominal at the low threshold; 3334/1500 × 0.89 = **1.978 A**, or **1.959 A** including the resistor's ±1% high endpoint. Thus even a connector substitution alone would not guarantee 2 A without nuisance trips.
- **Smallest fix:** Cap USB-A at 1.5 A in firmware and documentation. If 2 A is required, choose a connector rated above 2 A and reduce RILM (about 1.47 kΩ is the starting point), then repeat worst-case threshold, shunt-power and connector checks.

### CIR-2 — Firmware maxima lie inside the eFuses' possible trip windows

- **Severity / confidence:** Medium / high.
- **Question:** Are the documented 3 A USB-C and 3 A 12 V ratings the intended hard maxima? If so, the looser firmware maxima should be removed.
- **Refs / pins / locations:** 12 V: U2100, U2200, U2300, U2400, U2500, U2600, U2700, U2800 pin 9 (`netlist.net:80954,80970,80986,81002,81018,81034,81050,81066`); USB-C 5 V source: U1500, U1600, U1700, U1800 pin 9 (`netlist.net:81146,81162,81178,81194`). Firmware maxima are 3.5 A and 3.3 A (`firmware/src/outlet.c:554`); fitted RILM values come from `gen/design.py:64-67` and `gen/blocks.py:46-58`.
- **Evidence:** TPS25947 p9 gives 1.800/2.028 A at 1.65 kΩ and 3.960/4.452 A at 750 Ω (approximately 0.89 low). Using 3334/R and also the actual ±1% resistor tolerance gives **3.477 A** for the 12 V outputs and **3.156 A** for USB-C. Both are below the corresponding firmware maximum. The nominal checks in `gen/design.py:80-81` use 3.0/1.5 A targets and do not include RILM tolerance.
- **Smallest fix:** Use firmware maxima no greater than the guaranteed thresholds (the simplest consistent choices are 3.0 A USB-C and 3.0 A 12 V), or change RILM and re-run the complete worst-case limit/monitor calculations.

### CIR-3 — “5 A from 1.0 V” relies on an unjustified 15% limit derating

- **Severity / confidence:** High / high.
- **Question:** Is a typical 5 A capability acceptable, or must every TPS55288/RILIM combination deliver 5 A at 1.0 V?
- **Refs / pins / locations:** U3100.17, U3200.17, U3300.17, U3400.17 ILIM (`netlist.net:85435,85825,86215,86605`), each R = 31.6 kΩ (`gen/blocks.py:261-283`); `gen/design.py:141-146`; rating in `README.md:30`.
- **Evidence:** TPS55288 p19, equation 5, gives 6.266 A typical at 1 V. `design.py` assumes 0.85 minimum and passes at 5.318 A. But p7's actual guaranteed limits are **14/16.5 A** at 20 kΩ and **4/5.5 A** at 60 kΩ. Applying the latter documented min/typ ratio (0.727) at 1 V gives **4.557 A**. The datasheet supplies no evidence that 0.85 is a guaranteed ratio at 31.6 kΩ and 1 V.
- **Smallest fix:** Reduce RILIM to about 27 kΩ as a starting point (28.8 kΩ is the zero-margin calculated boundary using the 60 kΩ spread), then recheck inductor saturation, peak current and output power. Alternatively derate the published low-voltage current specification and characterize production parts.

### CIR-4 — A 20 V USB-C receptacle can receive 20.3 V

- **Severity / confidence:** Medium / high.
- **Question:** Should the programmable USB-C path be limited so its worst-case output stays below 20 V, or should a higher-voltage receptacle be selected?
- **Refs / pins / locations:** J1500, J1600, J1700, J1800 VBUS A4/A9/B4/B9 (`netlist.net:27440-27829`); their sources are U1501/U1601/U1701/U1801 pin 5 and U3100/U3200/U3300/U3400 pins 11,26 VOUT (`gen/blocks.py:188-208,261-283`).
- **Evidence:** The actual TYPE-C-31-M-12 drawing, `type-c-31-m-12.pdf` p1, electrical performance 4-1, specifies **5 A, 20 V**. TPS55288 p7 specifies **19.7–20.3 V** at the 20 V full-scale setting. At light load there is no 10 mΩ shunt drop to bring 20.3 V back inside the connector rating.
- **Smallest fix:** Prefer a receptacle rated at least 30 V. Otherwise cap the programmable setting sufficiently below 20 V to include the full 1.5% converter error and verify the path cannot be enabled above that cap.

### CIR-5 — The +60 V input check does not cover −60 V

- **Severity / confidence:** High if −60 V tolerance is required / high for the arithmetic and pin limit.
- **Question:** Must each voltage input survive −60 V as well as +60 V? The present design does not demonstrate that and its own calculation predicts an absolute-maximum violation.
- **Refs / pins / locations:** J600/J601 odd pins 1,3,5,7,9,11,13,15; U600 and U601 positive inputs AIN0P–AIN7P = pins 29,32,1,4,5,8,9,12 (`netlist.net:69971-70474`), with sixteen 1 MΩ/39.2 kΩ dividers (`gen/blocks.py:416-420`). The check is `gen/design.py:225-236`.
- **Evidence:** ADS131M08 p6, absolute maximum table, requires AINxP/N ≥ **AGND −1.6 V**, with ±10 mA as a separate limit; p20 explicitly says not to add ordinary shunt diodes to AGND because of the negative charge pump. At 8 MHz clock, the design's own equation gives Zin = 337.92 kΩ and the divider gives **−2.036 V at −60 V**, below −1.6 V. The current check `60/1 MΩ < 10 mA` does not waive the independent voltage limit. At +60 V the predicted +2.036 V is below AVDD and the 1 M resistor sees 57.964 V/3.36 mW, within its 75 V/100 mW rating (`gen/passives.json:170-175`).
- **Smallest fix:** If bipolar 60 V survival is required, redesign the input protection/attenuation using a clamp compatible with the ADC's negative charge pump, and verify both polarities and power-off states. Otherwise explicitly limit the survival claim to +60 V and retain ±35 V as the operating range.

### CIR-6 — Guaranteed ±35 V full scale depends on a typical, unbounded ADC input impedance

- **Severity / confidence:** Medium / high.
- **Question:** Is ±35 V a guaranteed usable range or only a nominal, calibration-dependent range?
- **Refs / pins / locations:** Same sixteen input channels and dividers as CIR-5; `gen/design.py:225-236`; `README.md:32`.
- **Evidence:** ADS131M08 p8 lists 330 kΩ input impedance as a **typical** value, not a guaranteed minimum. The nominal calculation gives 35.36 V full scale. With the ADC load removed (the limiting direction), the 1 MΩ/39.2 kΩ divider alone gives only **31.81 V** full scale and 35 V produces 1.320 V at AIN, above the 1.2 V reference. Calibration cannot recover codes clipped above full scale. The implemented assertion only checks 0.96 × nominal full scale > 30 V, not the advertised ±35 V.
- **Smallest fix:** Change the divider to guarantee ≥35 V with no ADC loading and calibrate out the nominal load, or reduce the guaranteed range to a justified value using a manufacturer minimum Zin. Add a test at both polarities and across resistor tolerances.

### CIR-7 — A 20 V CC fault can pump the unpowered 3.3 V rail

- **Severity / confidence:** High / medium (the injection path is certain; the final nonlinear clamp voltage is not characterized).
- **Question:** What limits 3V3 below every connected IC's absolute maximum during a sustained 20 V CC short with the unit off?
- **Refs / pins / locations:** D530 pins 1,3,4,6 and D531 pins 1,3,4,6 connect to CC5A_R/CC5B_R/CC6A_R/CC6B_R and CC7A_R/CC7B_R/CC8A_R/CC8B_R (`netlist.net:70643-71553`); D530.5 and D531.5 VCC are both on 3V3 (`netlist.net:67715,67721`; `gen/blocks.py:236-240`). Each CC line has a 2.2 kΩ series resistor. `gen/design.py:216-219` checks only resistor power.
- **Evidence:** SRV05-4 p1–2 shows steering diodes to VCC and a 6 V-minimum breakdown device; it provides no continuous 20 V fault or rail-sink analysis. With 3V3 initially at 0 V, one line initially injects about **8.77 mA**; eight lines can inject about **70 mA** before their shared rail rises. The 3.3 V buck cannot sink current to hold the rail down. Raising 3V3 toward the array's breakdown region conflicts with 3.63/3.9/4.6 V absolute maxima of the RP2354A/ADS131M08/USB2514B. The same generator deliberately leaves D350/D400/D720 VCC open to avoid backfeeding (`gen/blocks.py:355,414`), but does not do so for D530/D531.
- **Smallest fix:** Remove the direct 3V3 pump path (start by evaluating D530/D531 VCC open as on the other arrays) and add a properly DC-rated fault clamp or a 20 V-rated CC protector. Verify one and eight simultaneous sustained faults, off and on, including clamp power and every rail absolute maximum.

### CIR-8 — SMF20A clamp voltage exceeds the ICs it is meant to protect

- **Severity / confidence:** High for protection against a large surge / high.
- **Question:** Which positive fault/surge waveform are the output guards required to survive? Their present clamp ratings do not protect the connected IC absolute maxima at the TVS's rated pulse current.
- **Refs / pins / locations:** D1100, D1200, D1300, D1400, D1501, D1601, D1701, D1801, D2100, D2200, D2300, D2400, D2500, D2600, D2700, D2800, D3100, D3200, D3300, D3400, pin 1 cathode on each output and pin 2 on GND (`gen/blocks.py:66-70` and corresponding output nets in `netlist.net`). Protected pins include TPS259474L pin 6 OUT and, on SUP1–4, TPS55288 pins 11/26 VOUT, 12 ISP and 13 ISN.
- **Evidence:** `smf20a.pdf` p2, Table 1, specifies VRWM = 20 V, VBR = 22.2–24.5 V and **VC = 32.4 V at 6.2 A**. TPS25947 p7 limits OUT to 28 V (and VIN+21/22 V); TPS55288 p5 limits VOUT/SW2/ISP/ISN to **25 V**. A TVS's lower-current curve may be adequate for a particular transient, but no such waveform/impedance is established by the static design; the rated clamp itself is not coordinated with the protected maxima. The 22 µF/25 V output ceramics also sit below the 32.4 V clamp.
- **Smallest fix:** Define the actual fault current and duration, then choose a clamp/series impedance whose clamp at that current stays below the weakest connected rating (including capacitors), or add a second protection stage. Do not claim 20 V connector-short and surge immunity from VRWM alone.

### CIR-9 — SS34 does not guarantee the required −0.3 V steady-state output clamp

- **Severity / confidence:** Medium / high.
- **Question:** Is a sustained negative output fault in scope, or only a sub-1 µs transient?
- **Refs / pins / locations:** SS34 companions to every SMF20A in CIR-8: D1101, D1201, D1301, D1401, D1502, D1602, D1702, D1802, D2101, D2201, D2301, D2401, D2501, D2601, D2701, D2801, D3101, D3201, D3301, D3401, cathode pin 1 on output, anode pin 2 on GND (`gen/blocks.py:66-70`).
- **Evidence:** TPS25947 p7 permits only −0.3 V continuous on OUT and −0.8 V for a pulse under 1 µs. TPS55288 p5 likewise starts at −0.3 V. `ss34.pdf` p1 specifies **VF = 0.55 V max at 3 A** for SS34. The code comment cites the eFuse's 0.8 V pulse tolerance but does not establish pulse duration or a steady-state clamp below 0.3 V.
- **Smallest fix:** Specify and test the negative fault waveform. If sustained faults matter, add a lower-voltage/active clamp or series blocking element rated for that energy; otherwise restrict the claim to the demonstrated sub-1 µs case.

### CIR-10 — Contact rating ignores relay ambient derating and has zero voltage margin

- **Severity / confidence:** High / high.
- **Question:** Should the contacts be advertised as 60 V/0.8 A only at 25 °C, or over the board's full operating temperature range?
- **Refs / pins / locations:** U700–U707 output pins 3/4 on K1A/B–K8A/B (`netlist.net:82165-82436`); J700 pins 1–16; `README.md:33`; LED drive is `gen/blocks.py:397-403`.
- **Evidence:** GAQY212GS p2 gives **60 V and 0.8 A as absolute maxima at Ta = 25 °C**, and 450 mW output dissipation. Its p3 load-current-versus-ambient curve is flat at 0.8 A only to roughly 30 °C, then falls to roughly **0.45 A at 85 °C**. At 0.8 A and maximum 0.6 Ω on-resistance, dissipation is 0.384 W before applying ambient derating. The datasheet also requires external clamping when inductive spikes exceed 60 V (p5).
- **Smallest fix:** Publish separate voltage/current versus ambient limits (approximately 0.45 A at 85 °C from the graph) and required inductive clamps, or choose a relay with margin above 60 V/0.8 A and recheck header ratings and thermal rise.

### CIR-11 — Supplied USBLC6 evidence is a 5 V Tech Public part, not the claimed ST part

- **Severity / confidence:** Medium / high.
- **Question:** Which exact manufacturer and order code is D100? If it is the supplied Tech Public device, PC_5V exceeds its working-voltage specification.
- **Refs / pins / locations:** D100.5 VBUS on PC_5V, pins 1/6 and 3/4 on PC data pairs, pin 2 PC_GND (`netlist.net:84051-84076`); `gen/lib.py:88-89` assumes VBUS 0–5.5 V; `docs/DATASHEETS.md` calls it ST's own C7519.
- **Evidence:** The supplied `usblc6-2.pdf` visibly bears **Tech Public**, not STMicroelectronics. Its p1 says operating voltage 5 V and p2 gives **VRWM = 5 V**, VBR minimum 6 V. The declared PC_5V range is 4.5–5.25 V (`gen/blocks.py:34`). This both exceeds the supplied part's working-voltage table and contradicts the provenance used to waive the earlier 5.0 V concern.
- **Smallest fix:** Lock D100 to a verified manufacturer/order code and replace the cached PDF with that manufacturer's actual sheet. If the Tech Public part is intended, use a device with VRWM ≥5.25 V (with margin preferred) and recheck capacitance/clamping.

### CIR-12 — The barrel-jack PDF does not substantiate its 5 A rating

- **Severity / confidence:** Medium unresolved / high that the evidence is absent.
- **Question:** Where is the manufacturer's continuous current and operating-voltage rating for the exact DC-005-5A-2.0 jack?
- **Refs / pins / locations:** J2100–J2800 and J3100/J3200/J3300/J3400 pin 1 output, pin 2 GND, pin 3 NC (`netlist.net:41568-41673,50212-50655`); `gen/lib.py:160` describes “5 A” from the part name.
- **Evidence:** `dc-005-5a.pdf` p1 gives contact resistance, 500 VAC one-minute dielectric withstand and insulation resistance, but **no continuous current rating and no DC operating-voltage rating** in its electrical characteristics. A dielectric test is not a continuous operating rating, and “5A” in a filename is not a pin table/rating. Programmable channels are specified for 5 A; 12 V channels for 3 A.
- **Smallest fix:** Obtain the exact manufacturer's rating/qualification for ≥5 A continuous at the maximum ambient and ≥20.3 V, or derate/change the jack. Add the missing rating to the connector checklist.

### CIR-13 — Effective MLCC capacitance is unverified at DC bias

- **Severity / confidence:** Medium unresolved / high.
- **Question:** What are the measured/manufacturer C(V,T,aging) minima for the exact ordered MLCCs, especially TPS55288 VCC?
- **Refs / pins / locations:** C3115, C3215, C3315, C3415 on S1_VCC–S4_VCC (C3115.1 at `netlist.net:85607`; U3100.19 at `netlist.net:85624`, repeated at +390/+780/+1170 line offsets); `gen/blocks.py:275`; six 22 µF output capacitors per converter and the 5 V/3.3 V banks (`gen/blocks.py:159-180,273`).
- **Evidence:** TPS55288 p4 requires **more than 4.7 µF** on VCC. The ordered C19702 is only a seller description: 10 µF, 10 V, X5R, ±10%, 0603 (`gen/passives.json:14-20`), with no manufacturer bias/temperature curve in the supplied datasheets. After tolerance alone it must retain >52.2% at about 5.2 V. TPS56A37 p16 likewise explicitly requires effective, not nameplate, output capacitance. Voltage ratings themselves are adequate in normal operation (10 V VCC capacitor; 25 V 22 µF on 12/20.3 V rails), but effective capacitance, stability and discharge timing cannot be signed off from nominal values.
- **Smallest fix:** Obtain exact-part C(V,T,aging) data or measure it. Add/change VCC capacitance until worst-case effective C is >4.7 µF with margin, then rerun converter stability, inrush and discharge calculations with effective bank values.

### CIR-14 — Firmware's own-power and 5 V rail calculations omit full-white LED load

- **Severity / confidence:** Low / high.
- **Question:** Should the 8 A USB allocation include or exclude the board's own 0.756 A full-white LED current?
- **Refs / pins / locations:** D300, D1104, D1204, D1304, D1404, D1505, D1605, D1705, D1805, D2102, D2202, D2302, D2402, D2502, D2602, D2702, D2802, D3102, D3202, D3302, D3402, all pin 4 on 5V (`netlist.net:68865-68985`); `firmware/src/outlet.c:20-25`; `gen/design.py:89-110,239-250`.
- **Evidence:** WS2812B-2020 p1 says 12 mA per channel, so 21 RGB devices can draw **0.756 A**. `outlet.c` uses OWN_WATTS = 7 W and independently lets USB limits total 8 A. The 3.3 V system alone needs about 5.46 W from 12 V and full-white LEDs about 4.26 W after 92% conversion, or **about 9.7 W**, exceeding the 7 W budget by about 2.7 W. The 5 V converter/shunt sees 8.756 A, not 8 A. The shared 5 mΩ shunt adds 3.78 mV beyond the existing USB-C calculation, reducing its nominal worst-case 4.762 V result to about **4.759 V**, still above 4.75 V but with little margin.
- **Smallest fix:** Account for actual LED brightness in OWN_WATTS and converter current/thermal checks, or cap LED current in firmware. Recheck the complete 5 V worst-case drop with load distribution and production resistor/converter tolerances.

### CIR-15 — Header electrical ratings are not evidenced for voltage-input/contact use

- **Severity / confidence:** Medium unresolved / high.
- **Question:** What are the exact C68234 header's working voltage and current ratings at 60 V and 0.8 A, and are they certified for the intended mating header?
- **Refs / pins / locations:** J600/J601 (sixteen voltage inputs and grounds) and J700 (sixteen relay contacts), all pins 1–16 (`netlist.net:55706-55987`); `gen/lib.py:164-165` gives only “2 x 8 header, 2.54 mm” and LCSC C68234.
- **Evidence:** No manufacturer PDF for C68234 is present in `project/datasheets/`; the supplied SH/XT60/terminal/USB sheets cannot be substituted for it. Thus J600/J601's ±60 V survival question and J700's 60 V/0.8 A claim have no connector-level voltage/current evidence.
- **Smallest fix:** Add the exact manufacturer's mating-connector datasheet and verify working voltage, current per contact, derating and creepage. Otherwise lower the documented limits or choose an evidenced header.

## 4.1 Exhaustive IC power-pin audit

The table is generated from `hardware/checks/netlist.net`, not from the model's declared supplies. “3V3” below means the independently calculated possible feedback range **3.212–3.447 V** (TPS62933 VFB 784–816 mV and ±1% divider resistors), “5V” means **5.015–5.186 V**, PC_5V is **4.5–5.25 V**, and 12V means normal **11.4–12.6 V** with the separate LM74800 cutoff window noted. A “PASS” verdict applies to the named pin/rail comparison only; findings above still apply to system behavior. Netlist locations are abbreviated `N:<line>`.

[POWER_TABLE_PLACEHOLDER]

## Checks found right and unresolved

[CHECKS_PLACEHOLDER]
