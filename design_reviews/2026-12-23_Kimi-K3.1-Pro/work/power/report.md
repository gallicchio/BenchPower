# BenchPower rev A independent power/state audit

Scope: questions A1, A2, A5, A6, B1, B2 and section 4.4 at commit `cc9fa95851a0c2771d50b09c3f759464fc03e6da`. Evidence is from the isolated generator/netlist/schematic and supplied manufacturer PDFs only. No hardware was accessed.

## Verdict

Audit in progress. Do not treat this artifact as complete until the final state table and unresolved-limits sections are filled.

## Verified findings

| ID | Severity | Confidence | Question | Title | Location | Smallest fix |
|---|---|---|---|---|---|---|

| PWR-1 | major | verified | A2 | 3.3 V inductor saturates far below the converter's current limit | L260; `gen/blocks.py:174-177`; `gen/design.py:125-131` | Fit an inductor with guaranteed Isat at least 5.8 A (and adequate RMS rating); re-run startup/short tests. |
| PWR-2 | major | verified | A6 | Locked USB-C supply paths operate OVLO outside its recommended range | U1501/U1601/U1701/U1801 pin 2; `gen/blocks.py:198-200`; `gen/design.py:67-74` | Clamp/level-shift OVLO to a verified 0.5–1.5 V operating range, or redesign the lock comparator; recheck trip spread. |
| PWR-3 | major | likely | B1 | Fixed eFuse limits can trip below permitted load/limit settings | R2100-family 845 Ω; USB-A R_ILM 1.5 kΩ; USB-C R1504-family 931 Ω; `gen/design.py:59-65,81-83`; `firmware/src/outlet.c:548` | Lower the three ILM resistances with guaranteed margin above each allowed setting (or reduce settings and remove the 2 A USB-A claim). |
| PWR-4 | major | verified | A1 | A 12 V bus short is not disconnected at the rated 20 A source limit | F200, Q201/U200 EN pin 6, U201 ALERT; `gen/blocks.py:131-152,332-333,366` | Add a fail-safe upstream current limit/cutoff and prove coordination at 20 A constant-current and foldback; do not rely on F200. |

### PWR-1 — 3.3 V inductor is not rated for the converter's fault current

**Location/evidence.** U220 is TPS62933P and L260 is FNR4020S4R7MT (`gen/blocks.py:174-177`, netlist refs U220/L260). TPS62933 PDF p6, §8.5 specifies high-side current limit **4.2 A minimum, 5.8 A maximum** and low-side limit 2.9–4.5 A (p7). The ordered-inductor table on FNR4020 PDF p8, FNR4020S4R7MT row, gives Isat **2.35 A guaranteed / 2.50 A typical** and heat rating 1.34 A guaranteed / 2.00 A typical. Thus the converter can drive more than twice the saturation current. This is not a theoretical preference: TPS62933 PDF p30 explicitly says Isat should be at least IHS_LIMIT to prevent short-circuit saturation, and warns of runaway/component damage. `gen/design.py:128-131` checks only the 2.18 A full-load peak, so its pass does not cover the fault.

The 5 V rail has the same unreviewed fault-mode margin, though a less direct datasheet prohibition: TPS56A37 PDF p5, §5.5 gives 12.75–17.25 A peak limit, while MWSA1004S PDF p8, MWSA1004S-3R3MT row, gives 12.8 A guaranteed Isat. The 11 A INA alert resets expanders but does not disable U210 (`gen/blocks.py:156-170`), so it is not a converter-current ceiling. Resolve this at the same time, either with a suitably rated coil or a separately verified fault-energy design.

**Smallest fix.** Replace L260 with a part whose *guaranteed* saturation rating is at least 5.8 A and whose heat rating covers the recomputed load; also rate or experimentally validate L230 against U210's actual short-circuit behavior. Confidence is verified for the numerical/rating mismatch; no hardware damage is claimed to have been observed.

### PWR-2 — OVLO exceeds its recommended voltage during normal locked operation

**Location/evidence.** Each programmable-to-USB-C fuse has a 37.4 kΩ/10 kΩ divider directly from SUPn to OV_Vn (`gen/blocks.py:198-200`): U1501, U1601, U1701 and U1801 pin 2. With UNLOCK off, the pin voltage is `VSUP × 10/(37.4+10) = VSUP/4.74`. It is therefore 1.90 V at a normal 9 V setting and **4.22 V at 20 V**. TPS25947 PDF p8, §6.3 specifies OVLO operation only from **0.5 V to 1.5 V**; p9 characterizes its leakage only over 0.5–1.5 V. The 6.5 V figure on p7, §6.1 is an absolute-maximum survival rating, not a recommended operating condition. Above about 7.11 V at SUPn, every locked channel is outside the recommended range even with firmware working correctly; no-firmware/external-backfeed states do the same. `gen/design.py:72` checks only the absolute maximum and does not establish interlock accuracy or long-term operation above 1.5 V.

**Smallest fix.** Add a properly characterized clamp/level-shift that keeps each OV_V5…V8 pin within 0.5–1.5 V up to 20 V without loading the 1.183–1.223 V trip threshold, or use an external window comparator/interlock architecture. Recalculate threshold spread and test the clamp at no firmware, backfeed, and unlocked states. Merely citing the 6.5 V absolute maximum is not sufficient.

### PWR-3 — Backup eFuse thresholds have no guaranteed headroom above allowed settings

**Location/evidence.** `firmware/src/outlet.c:548` allows 3.5 A on a 12 V outlet, 2.0 A on USB-A and 3.3 A on USB-C. `gen/design.py:81-83` checks the fixed eFuse threshold only against 3.0 A, 1.5 A, 3.0 A and 3.0 A, respectively—not those allowed settings. TPS25947 PDF p30, equation 5 gives `ILIM(typ)=3334/RILM`; p9, §6.5 gives minimum/typical ratios of 1.800/2.028 at 1.65 kΩ and 3.960/4.452 at 750 Ω. Applying the more adverse ratio (0.8876) and the ordered resistors' ±1% tolerance (`gen/passives.json`) gives:

| Cell | Fitted RILM | Conservative low threshold | Allowed monitor/load setting |
|---|---:|---:|---:|
| 12 V | 845 Ω | 3.467 A | 3.500 A |
| USB-A | 1.50 kΩ | 1.953 A | 2.000 A |
| USB-C from 5 V | 931 Ω | 3.147 A | 3.300 A |
| USB-C from programmable supply | 604 Ω | 4.851 A | 3.300 A |

The first three can therefore circuit-break before the INA226 limit, with USB-A unable to promise its advertised 2 A worst case. The 2.2 nF ITIMER then permits roughly 1.02–3.51 ms of overcurrent before the circuit breaker (p10 and p30, equation 6, including ±10% capacitor tolerance). Exact minima at the interpolated resistor values are not tabulated, so occurrence is **likely**, while the missing guaranteed margin and incorrect check inputs are verified. Calculation: `work/power/calculations.py`.

**Smallest fix.** Reduce the three RILM values enough that the manufacturer's guaranteed low threshold, including resistor tolerance, exceeds each allowed monitor setting and the 2 A USB-A delivery claim; alternatively cap settings and remove that claim. Preserve a safe margin above the INA threshold so the programmable monitor, not the coarse backup fuse, is the normal trip.

### PWR-4 — The 25 A time-lag input fuse and ALLOFF do not clear a 20 A bus short

**Location/evidence.** F200 is 25 A (`gen/lib.py:68`, netlist F200). Its manufacturer table is BSMD2410C-2250T: 25 A, typical melting I²t 1187 A²s (fuse-2410 PDF p2). The electrical-characteristic table on p1 guarantees only **4 h minimum at 100% rating** and 60 s maximum at 200%. A 12 V, 20 A constant-current source is at 80% of this fuse's rating, so the fuse is not a bus-short disconnect at the design's rated source current.

U201 measures the bus current and pulls ALLOFF_N (`gen/blocks.py:146`), but ALLOFF_N reaches only expander RESET pins and the controller (`gen/blocks.py:332-333,366`). U200 EN/UVLO pin 6 remains biased by R202/R203 directly from 12V_IN (`gen/blocks.py:140-143`); neither U210 nor U220 is disabled by ALLOFF either. Consequently a short on the 12 V bus downstream of R205 leaves Q201 enhanced and the source connected at 20 A indefinitely. Resetting outlet expanders cannot remove that fault. At 20 A the two input FETs alone dissipate about 0.78 W each (using the design's hot-RDS estimate), R205 0.40 W and F200 typically 0.72 W from its 1.8 mΩ cold resistance; the short and wiring remain energized even if the board survives thermally. A supply that folds below the 8.54–9.43 V UVLO falling range will instead cycle/cut off, so behavior is source-dependent.

**Smallest fix.** Add an upstream hardware current limit or latched cut-off that is valid before and without the 3.3 V rail, and coordinate it with F200 and Q201's SOA. Test a hard bus short with both a stiff 20 A constant-current source and a foldback source. Merely relying on the INA226/ALLOFF path or the 25 A time-lag fuse does not satisfy this case.

## Checks found right

Pending.

## Autonomous-state table (section 4.4)

Pending. Output classes are 12 V jacks, USB-A VBUS, USB-C 5 V path, USB-C programmable path, programmable jacks/terminals, contacts, Qwiic power, data switches/CC, LEDs, and controller/probes/hubs. Enable and I2C A/B behavior will be stated separately.

## Recomputed worst-case values

Pending.

## Question-by-question results

- **A1:** pending.
- **A2:** pending.
- **A5:** pending.
- **A6:** pending.
- **B1:** pending.
- **B2:** pending.
- **4.4:** pending.

## Unresolved limits and required measurements

Pending.

## Reproduction notes

Read-only inspection of `project/`; PDF text and independent arithmetic/scripts are confined to `work/power/` (large scratch under `work/big/`). `TMPDIR=work/big/tmp` and `PYTHONDONTWRITEBYTECODE=1` are used for extraction/calculation commands.
