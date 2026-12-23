# Data sheets

Vendors' documents are copyrighted and are **not in this repository**: they sit in `datasheets/`, which git
ignores. `python3 tools/fetch_datasheets.py` fetches them again (its table holds every address). This page says what
was read in each, and what it changed.

Read on 2026-12-23 unless a row says otherwise. "Read" means the pin table, the absolute maximum and recommended
ratings, the electrical rows quoted here, and the application and layout sections. It does not mean every page.

## Parts chosen

| Part | What it settled |
|---|---|
| **ADuM3165** (USB isolator), Rev. B, 9/2025 | Needs a 24 MHz crystal or clock **on the PC's side** (the ADuM3166 takes it on the other side; it is not stocked). VBUS1 takes 4.5 to 5.5 V, 60 mA idle and 69 mA busy at most. Side 2 at 3.3 V on VBUS2 and VDD2 together; VDD2 must stay below 3.5 V until 3 ms after side 1 is up, so 3.3 V is safe in any order. VDD1 wants 0.1 uF and no more when its own regulator is used. PGOOD (side 2) says whether the PC is there. **It counts as two hubs** when the depth of the tree is reckoned. Creepage 5.3 mm. Not L1 sleep |
| **TPS259474L** (electronic fuse), SLVSFC9C | 2.7 to 23 V, 5.5 A, 28 mohm typical and 45 at most; **blocks reverse current**; input stands -15 V, 28 V absolute maximum; output at most the smaller of 28 V and VIN + 21 V. Limit = 3334 / R(ILM), 549 ohm to 6.65 k. OVLO trips at 1.20 V in 1.2 us. Latches off after a fault until EN falls below 0.45 V. EN at most 5 V. Slew 0.6 V/ms with 3.3 nF. **It cannot pass a supply under 2.7 V**, so the programmable supplies' own jacks do not go through one. The "A" suffix retries every 110 ms; the "470" has a fault pin and an active limit, the "472" a clamp and no lockout |
| **TPS55288** (buck-boost), SLVSF01B | Its own worked example is this supply: 9 to 20 V in, 5 to 20 V out, 5 A, 400 kHz, 4.7 uH. Four-switch; the buck pair is external. **The output-enable bit is 0 at power-up and EN has no pull-up**, so it is off with no firmware. Limit 0 to 6.35 A in 50 mA steps across 10 mohm. Two I2C addresses only (0x74, 0x75, by the MODE resistor), so four parts need two buses. VOUT, ISP and ISN at most 25 V. Discharges its output with about 100 mA when told to. EN stands 20 V |
| **TPS56A37** (5 V, 10 A), SLVSHC9 | 4.5 to 28 V in (32 V absolute), 500 kHz, 3.3 uH, 73.2 k over 10 k for 5 V with 150 pF across the top. MODE **must** have 52.3 k. 30 C/W on TI's board |
| **TPS62933P** (3.3 V, 3 A), SLUSEA4D | The P version has a power-good output, which holds the hubs in reset until 3.3 V is up. RT open is 500 kHz |
| **LM74800-Q1** (input ideal diode and cut-off), SNOSD95C | Reverse polarity to -65 V, over-voltage cut-off, slewed turn-on. **Its exposed pad must be left floating, not grounded** |
| **INA226**, SBOS547C, and **INA237**, SBOSA20A | The same ten pins in the same order, so either can be fitted; their registers differ and the firmware reads the maker's ID to tell them apart. INA226: 40 V absolute, 81.92 mV full scale, 16 addresses. ALERT is open drain and can latch |
| **TCA6416A**, SCPS194F, and **TCA9539** | 16 lines each, all inputs at power-up **and when RESET is pulled low**. That is the whole "all off" button: one line, and resistors do the rest. TCA6416A: 0x20 and 0x21. TCA9539: 0x74 to 0x77 |
| **TS5USBC402** and **TS5USBC400** (USB data switch) | A dual 2:1 "cross switch": one part disconnects D+ and D-, exchanges them, and stands 20 V (402) or 18 V (400) on the connector's side. Same pins, so either fits. On 5.6 ohm, 4.5 pF on, 3.5 pF off. 12 balls at 0.4 mm |
| **USB2514B** (4-port hub), DS00001692C | CFG_SEL = 00 gives a self-powered hub with no memory and no firmware. RBIAS 12.0 k 1 %. 3.3 V must rise within 400 us unless RESET_N is held low. Every ground is the exposed pad. USB pins stand 5.5 V, so the data switch ahead of them earns its place |
| **ADS131M08** (8-channel ADC), SBAS950B | Bipolar about ground: +-1.2 V full scale, 330 k input impedance at gain 1 (it loads the divider: calibrate). Clock 8.192 MHz. Inputs stand AGND - 1.6 V to AVDD + 0.3 V, or 10 mA |
| **Raspberry Pi debug connector**, RP-003139-SP-4 | JST SH, 3 pins, 1.0 mm. Pin 1 RX or SC, 2 GND, 3 TX or SD, named from the target. A target's pins stand 3.3 V even when it runs from 1.8 V, and **a host must read 1.8 V levels on pin 3**, which an RP2350 pin at 3.3 V does not promise (2.0 V): a level buffer goes in front |

## Read and turned down

| Part | Why |
|---|---|
| TPD2S701-Q1 ("D+ and D- protector" in the listing) | Its data pins stand **7 V**. It guards against a short to 5 V VBUS, not to 12 or 20 V. The TPD2S703 (18 V) has 12 in stock |
| TPS55289 (buck-boost, every FET inside) | Simpler to lay out, but $5.51 against $1.99, and all of a 60 W channel's loss would be in one 3 x 5 mm package |
| USB2517 (7-port hub) | Four USB2514B do the same job with one part, one footprint and one layout, for $6.08 against $6.55 |
| TPS548A28 (15 A, $1.22) | 16 V input at most; the TPS56A37 stands 28 V |
| INA3221 | One critical alarm for three channels, so it cannot trip one port by itself |

## Not read yet

The connectors' drawings, the photo-relay, the MOSFETs, the inductors and the crystals.
