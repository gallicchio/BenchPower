# Evidence behind the BenchPower plan

Collected on 2026-12-22 by the planning agent. `PLAN.md` holds the numbers; this page says where each came from and how far to trust it. The same day's evidence for the whole bench is in `~/mudd/other/big-plans/self-driving-bench/EVIDENCE_2026-12-22.md`.

Tags: [checked] read in the named file that day. [survey] read by a sub-agent that day and not re-checked line by line. [listing] a seller's or JLCPCB's page, not a data sheet. [search summary] a search engine's summary of a page that was not opened. "From memory" means not checked at all.

---

## 1. The hand work this board removes

- **ECP5-2ADC-2DAC "cannot be power-cycled from the PC while USB PROG is plugged in":** `~/pcbs/ECP5-2ADC-2DAC/bringup/REVB.md` row 2 [checked].
- **ECP5-2ADC-2DAC** [survey; files `BRINGUP.md`, `bringup/REVB.md`, `CONFIGS.md`, `STATUS.md`]:
  - 5 V from USB-C PROG or a 2-pin header; 0.37 to 0.39 A unconfigured, 0.6 to 0.7 A running.
  - Ten USB-pull power cycles; BTN0, BTN1 and PROGRAMN pressed by hand.
  - Faults: USB never enumerated (D+ and D- swapped, the bridge's rails wrong: found from the kernel log and the netlist); 0.47 V lost in the supply leads.
  - Its own wish list: a USB load switch for an unattended cold boot.
- **CostasLink-PYNQ-Z2** [survey; `BRINGUP.md`, `bringup/REVB.md`, `FINDINGS.md`]:
  - USB-C, 5.1 to 5.3 V at the plug; 0.89 A typical, 1.37 A full. The PYNQ has its own 12 V.
  - One hand power cycle of a hung PYNQ; 192 milliohm in the 5 V path found by probing part by part.
- **AMOD-and-RFMOD** [survey]: 5 V from an E3646A through a hand-made USB-C lead; IQ-MOD draws about 0.9 A.
- **GPSDO-PYNQ-Z2** [survey]: a heater on a barrel jack, 0.477 A at 12 V.
- **OWLternatingCurrent** [survey]: a 12 V barrel, 55 to 80 mA running, about 3 A peaks.
- **Supplies across the built boards** [survey]: 5 V, 12 V, +-15 V; milliamperes to about 3 A peaks.
- **The hub on `bell` keeps its 5 V on when a port is switched:** `~/mudd/lab-instrument-control/AGENTS.md`, the row for `99-usb-port-power.rules` [checked]. So today's "remote unplug" does not remove power.

---

## 2. JLCPCB stock

The table is in `PLAN.md` section 7. How it was made:

- JLCPCB's parts search, through a copy of `~/pcbs/DroneChirp-TXR/tools/jlc_api.py` run from a scratch directory, 2026-12-22, 18:20 to 18:29 and about 20:30 PST.
- "Stock" is `stockCount`; "free" is `canPresaleNumber`; the price is at 10 pieces. Rows marked "not read" had only the stock read, in the first batch.
- The descriptions are JLCPCB's text.
- **A trap in the results:** 51 of 412 rows had an eleven-character code beginning C99, no stock and a price of a few cents. They are catalogue placeholders, not offers (`~/pcbs/ai-pcb-design/guide/parts/`).
- No stocked row: ISOUSB211, ADuM3166, ADuM4165. ISOUSB111 (full speed): 32, oversold. ADuM3160 (12 Mbit/s only): 2,576 at $4.49.

---

## 3. Facts from the web

| What | Fact | Source | Tag |
|---|---|---|---|
| TI TPS55288 | 2.7 to 36 V in, 0.8 to 22 V out; output set over I2C through a 10-bit DAC in 20 mV steps; output current limit 0 to 6.35 A in 50 mA steps with a 10 milliohm sense resistor; four-switch buck-boost. Data sheet SLVSF01B, not opened | https://www.ti.com/lit/pdf/SLVSF01B | [search summary] |
| ADI ADuM3165 | 3.75 kV rms; low, full and high speed (480 Mbit/s); high speed needs a clock or crystal. Data sheet not opened | https://www.analog.com/en/products/adum3165.html | [search summary] |
| Raspberry Pi 3-pin Debug Connector Specification (RP-003139-SP) | A 3-pin JST-SH, 1.0 mm pitch; pin 1 RX or SC, pin 2 GND, pin 3 TX or SD; carries a UART or a 2-wire debug interface; boards mark "UART" or the debug type | https://datasheets.raspberrypi.com/debug/debug-connector-specification.pdf | [search summary] |
| Qwiic and STEMMA QT | A 4-pin JST-SH, 1.0 mm pitch: GND, 3.3 V, SDA, SCL; "The STEMMA QT connector is identical to the Qwiic connector"; Qwiic is 3.3 V only | https://www.sparkfun.com/qwiic ; https://learn.adafruit.com/introducing-adafruit-stemma-qt | [search summary] |
| USB Type-C Debug Accessory Mode | Entered with Rd on both CC1 and CC2 (TI data sheets quoting the specification). What each pin carries beyond that was not found | https://www.ti.com/document-viewer/TUSB320/datasheet | [search summary] |
| Acroname programmable hubs | USBHub2x4 $425; USBHub3+ $825 (list $845); USBHub3c $900 to $1,200 | https://acroname.com/usbhubs | [search summary] |
| LXA TAC (Linux Automation, for labgrid) | Switches a board's supply with current and voltage measurement to 48 V and 5 A; USB; controlled and powered over Ethernet; open software (`tacd`); no price found | https://pengutronix.de/en/blog/2024-04-23-linux-automation-test-automation-controller-a-one-device-labgrid-exporter.html | [search summary] |

**Is there a standard "bench port"?** None was found that bundles a console, reset, telemetry and rail taps. There is a published or well-established connector for each piece, so the board uses those (Jason: "As a consumer of open hardware projects, I'd be turned off by someone's custom bench port"). Besides the rows above: Arm's 10-pin 1.27 mm Cortex debug connector, Tag-Connect pads, Digilent Pmod and JTAG boundary scan (IEEE 1149.1) were named from memory and not looked up.

---

## 4. Not verified

- **Every candidate part's figures.** No data sheet was opened.
- **The trip time of a monitor's alarm,** "about a millisecond": an estimate.
- **The current a barrel connector carries,** "about 5 A": from memory.
- **How many I2C addresses a TPS55288 or an INA226 offers:** from memory.
- **Whether Raspberry Pi's `debugprobe` firmware builds for an RP2350:** from memory. *It builds (2026-12-23, `firmware/build.py --probe`), and as built it would have heard no board: run on the emulated chip on 2026-12-24 it read nothing over SWD, because an RP2350's pads have their inputs off after a reset. `firmware/boards/benchpower_probe.c` mends that; `firmware/emu/README.md`.*
- **All costs:** estimates from the listed prices with assumed assembly fees and an assumed 35% duty, which is the figure Jason's earlier orders used.
- **Nothing was tried on a bench.** The planning session ran on a computer that cannot reach the lab's network.
