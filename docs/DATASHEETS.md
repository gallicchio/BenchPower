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
| **INA226**, SBOS547C, and **INA237**, SBOSA20A | **Fit the INA226 only.** The INA237 has the same ten pins, but other registers: the firmware finds no INA226 there and keeps that outlet off. INA226: 40 V absolute, 81.92 mV full scale, 16 addresses. ALERT is open drain and can latch. **The sheet contradicts itself on what clears a latched alarm:** 6.3.1.2 says a write to the configuration too, the table of the mask register only a read of it. A real one kept its alarm through the write (2026-12-25, [`firmware/test/real_ina226/`](../firmware/test/real_ina226/README.md)) |
| **TCA6416A**, SCPS194F, and **TCA9539** | 16 lines each, all inputs at power-up **and when RESET is pulled low**. That is the whole "all off" button: one line, and resistors do the rest. TCA6416A: 0x20 and 0x21. TCA9539: 0x74 to 0x77 |
| **TS5USBC402** and **TS5USBC400** (USB data switch) | A dual 2:1 "cross switch": one part disconnects D+ and D-, exchanges them, and stands 18 V on the connector's side (20 V is the 402's absolute maximum, not a working range). Same pins, so either fits. On 5.6 ohm, 4.5 pF on, 3.5 pF off. 12 balls at 0.4 mm |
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

## Small parts and connectors

LCSC gives its PDFs to no script; JLCPCB's parts search returns a link of its own, good for 30 minutes, which `tools/fetch_datasheets.py` follows.

| Part | What it settled |
|---|---|
| **BSC014N04LS**, input MOSFETs, rev. 2.7 | **Diagram 3, the safe operating area, changed the design:** 0.51 A at 12 V for ever, 1.1 A for 10 ms. Switch-on was drawn at 5.9 A and is now 0.13 A |
| **AON7544**, supplies' MOSFETs | 6.7 mohm typical, 8.5 at most at 4.5 V of gate; the TPS55288 drives 5.2 V. 7.5 nC at 4.5 V |
| **TI's evaluation board for the TPS55288**, SLVUBO4B; its layout note, SLVAER0C; TI's forum, thread 1056397 | Read after the field solve, and should have been before the block was drawn. The board has 1 ohm in the gates, places for a snubber at both switching nodes and three or four vias at VCC's capacitor; ours now has a snubber at the output's node, 4.7 ohm in the upper gate and four vias. The thread has the only published waveforms of the output's node at speed: `sim/spice/ring.py` is fitted to them |
| **GAQY212GS**, photo-relay | Closes at 2.0 mA at the most; its maker recommends 5 mA or more; ours gets 5.4. 0.6 ohm at the most |
| **BSMD2410C-2250T**, 25 A fuse | Carries its rating for 4 hours at least; 95 % of it at 60 C; 60 s at the most at twice. Slow, 1.8 mohm |
| **WS2812B-2020-V6** | 3.3 to 5.3 V: the 5 V rail went from 5.21 to 5.10 V. High is 0.55 VDD, 2.9 V |
| **XT60PW-M**, Amass 2025V0 | Holes of 2.9 mm (+0.1) and slots of 0.8 x 1.9: KiCad's own pattern has 2.7 and 0.6 x 1.7. Ours follows the drawing. 35 A |
| **KF2EDGR-5.08** | Holes 1.6; pins 1.3 mm from the back of a 12.2 mm body. 15 A (UL 10 A) |
| **DC-005-5A-2.0**, barrel jack | Slots 1.0 x 3.5; terminal 1 is the pin, 2 the sleeve's spring, 3 opens with a plug. A 2.0 mm pin, for 5.5 x 2.1 mm plugs. **5 A and 24 V by JLCPCB's listing and by its name;** its drawing gives no rating, so the screw terminal beside it (15 A) is the one for 5 A by the hour |
| **DS1095**, USB-A | Pattern as KiCad's. **1.5 A, 30 V: the ports go to 2 A when asked** |
| **SMF20A**, **SMBJ24CA**, **SMBJ15A**, **PESD24VF1BL**, **SRV05-4**, **USBLC6-2** | Breakdown 22.2 to 24.5 V, 26.7 V, 16.7 V, 26 V; the arrays 6 V. USBLC6-2 is ST's own (C7519): it works up to 5.25 V, as USB gives; the copy chosen first stopped at 5.0 |
| **2N7002**, **BAT54C**, **SS34**, **BZT52C12**, **74HC4067** | Common parts, inside their ratings |

The contacts' and inputs' pin headers (C68234, 2 x 8): 3 A a pin by JLCPCB's listing.

## Pictures only

The inductors' (MWSA1004S, AOTA-B201610), crystals' and USB-C socket's PDFs hold pictures, not text. From their tables, the column that every piece holds:
12.8 A of saturation for the 5 V converter's 3.3 uH (MWSA1004S), which needs 11.9 where the rail's monitor trips. The FXL series' sheet is text: 10.4 A for the supplies' 4.7 uH (FXL1040), 7.5 A for the 3.3 V converter's (FXL0630),
whose chip limits at 5.8 A at the most.
