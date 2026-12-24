# power-cell: the twenty power cells and "off with no firmware"

Helper `power-cell`, second review of BenchPower rev A, 2026-12-24. Read from the netlist (`hardware/checks/netlist.net`), the
makers' data sheets in `~/pcbs/BenchPower/datasheets/`, the board file and the firmware's sources. Nothing in the project was changed.

**Result: no blocker and no major finding in this part.** The fuse variant is the right one, every pin of the fuse, the INA226 and
the TPS2553 is used as its data sheet defines it, the footprint's pads equal TI's land pattern, no two chips share an address on a
bus, and every enable is low in each of the four states asked for. What is left are limits of use and readings that are slightly off.

Scripts beside this report (all read only, `python3 -B`):
`cells.py` (fuses, INA226 straps and addresses, buses), `same.py` (are all blocks of a kind the same), `off.py` (every enable walked
back to its expander pin), `lines.py` (the firmware's expander lines against the netlist), `inrush_heat.py` (heat in a fuse while its
output ramps), `kelvin.py` (where the sense traces leave the shunt; KiCad's Python).

## 1. Findings, worst first

### F1. minor: a fuse may latch off in thermal shutdown when it is switched onto a load that draws current during the ramp

- **Place:** every TPS259474L; C(dVdt) 4n7 (C1101, C1504, C2101 ...). Worst at U1501, U1601, U1701, U1801 (a supply at 15 to 20 V onto a USB-C port).
- **Evidence:** the output ramps at 2000 / 4700 pF = 0.43 V/ms (SLVSFC9C equation 4), so 12 V takes 28 ms and 20 V takes 47 ms; the pin's
  current is 0.81 / 2.21 / 3.82 uA (section 6.5), so the ramp is 0.37 to 1.7 times that. During the ramp the fuse is a linear regulator.
  TI's own procedure (8.2.2.3, equation 15, figure 8-3 on page 45) asks that the time to thermal shutdown at the average power be longer
  than the ramp. Figure 8-3 read off the picture: 5.8 W 450 ms, 7 W 125 ms, 8 W 32 ms, 10 W 6.5 ms, 20 W 1 ms.
  - A resistive load R gives V²/(6R) average and V²/(4R) at the middle. **20 V onto 6.7 ohm (3 A): 10 W average for 47 ms against 6.5 ms:
    it shuts down by TI's own method.** 15 V onto 5 ohm: 7.5 W for 35 ms against about 60 ms: thin.
  - 12 V onto 4 ohm (3 A): 6 W average (about 350 ms allowed, 28 to 77 ms needed): passes by TI's method. With the peak of 9 W taken into
    account (`inrush_heat.py`: figure 8-3 turned into a thermal impedance, start at 25 C assumed) the junction rises by 113 to 142 K where
    129 K is shutdown: **at the edge.** 3.5 A resistive: 132 to 165 K. 1000 uF alone at 12 V: 24 to 83 K, fine. 1000 uF alone at 20 V: 42 /
    101 / 160 K for a slow / typical / fast part.
  - An electronic load in constant current set to amperes before switch-on is worse (12 V x 3.3 A x 1/2 = 20 W: 1 ms).
  - The "L" variant latches on thermal shutdown (table 7-2); nothing is damaged; the firmware reports a trip.
- **Why it is not worse:** boards with their own converters draw little until their voltage is there; `bringup/BRINGUP.md` uses 10 ohm
  (1.2 A, 3.6 W at the peak) and raises the electronic load after switch-on.
- **Smallest fix:** none on the board (a smaller capacitor helps resistive loads and hurts capacitive ones; 4n7 is a fair middle). Say it
  in `docs/COMMANDS.md`: a port that takes its supply above about 9 V is switched on with the supply low and the supply raised afterwards
  (the firmware already allows `supply_set_volts` with the port on); a 12 V output is not switched onto 3 A of resistance.
- **Confidence:** likely for 20 V and 3 A (TI's own method and figure); suspected for 12 V and 3 A (my reading of a steep curve, +-15 %,
  and an assumed 25 C start). **What settles it:** on the first board, `OUT1` on into 4 ohm and into 3.4 ohm; USB5 from SUP1 at 20 V into
  6.8 ohm. Or TI's design calculator for the TPS25947.

### F2. minor: a locked port that has once seen an over-voltage stays off while its input is above about 5.17 V

- **Place:** OVLO dividers 37k4 / 10k: R1100/R1101 (and 12xx..18xx) from the 5 V rail, R1505/R1506 from SUP1 (and 16xx..18xx).
- **Evidence:** OVLO rising 1.183 / 1.20 / 1.223 V, falling 1.076 / 1.09 / 1.116 V (SLVSFC9C 6.5). Times 4.74 (and 1 % resistors):
  off above 5.52 to 5.89 V (5.69 typical), **on again only below 5.02 to 5.37 V (5.17 typical)** (7.3.3: "wait for the voltage at the OVLO
  pin to fall below the falling threshold"). The 5 V rail is 5.10 V (5.19 at most, `docs/DESIGN_NUMBERS.md`), and a locked port may be fed
  from a supply set up to 5.4 V (`LOCKED_VOLTS`, `firmware/src/outlet.c:32`). So after an overshoot above the trip a port on a 5.4 V supply
  never comes back by itself, and one on the 5 V rail only on a part with a falling threshold above the rail. Also: 5.4 V plus 2 % is
  5.51 V, 10 mV under the lowest trip.
- **Effect:** the safe side (off), enable still high; the firmware sees the voltage gone. No over-voltage should ever happen on the rail.
- **Smallest fix:** firmware only: `LOCKED_VOLTS` 5.25 V, and treat "enable high, input present, output 0 V, no alarm" as an OVLO
  lock-out that a switch off and on clears. No change to the order.
- **Confidence:** verified (thresholds and netlist); how often it happens depends on overshoot I did not measure.

### F3. minor: every monitor reads its own bleeder, and a supply's monitor also reads the port fuse

- **Place:** the 4k7 bleeders (R1106, R1512, R2104, R3107 and their sisters) and the SS34 and SMF20A sit on the load side of each shunt (`netdump.py net VBUS1`,
  `OUT1`, `VBUS5`); on SUP1..4 also U1501's supply current (428 uA typical, 610 max, SLVSFC9C 6.5) and R1505 + R1506 (47k4).
- **Evidence:** V / 4.7 k = **1.09 mA at 5.1 V, 2.55 mA at 12 V, 4.3 mA at 20 V**; a supply at 20 V with nothing connected reads about
  5.1 mA. One step of the INA226 is 0.125 mA (20 mohm) or 0.25 mA (10 mohm). The SS34 adds its leakage (0.5 mA at most at 40 V and
  25 C, 5 mA at 125 C; far less at 12 V and room temperature). Neither `firmware/src/monitor.c` nor `docs/COMMANDS.md` mentions it.
- **Effect:** a board's sleep current of a few mA reads 1 to 5 mA too high.
- **Smallest fix:** firmware: subtract V(bus) / 4700 from each reading (and 0.9 mA at a supply whose port fuse is fed); or say it in the manual.
- **Confidence:** verified.

### F4. note: 20 V from outside on a USB-C port of a unit that is off is at the fuse's limit

- U1500/U1501 and their sisters: OUT may be at most IN + 21 V (IN + 22 V from -10 C up), SLVSFC9C 6.1; recommended IN + 20 V (6.3). With the
  unit off, or a supply off, IN is 0 V. A source that puts 20 to 21 V on VBUS without being asked sits at that limit, and the SMF20A
  (breakdown 22.2 to 24.5 V) does not hold it under it. TI names this case and a TVS from OUT to IN (8.3.1, last bullet). In normal use
  the worst is a supply that collapses (short at its jack) while a board's capacitors hold the port at 20.3 V: 20.3 to 20.8 V of 21.
  Within the absolute maximum; no change asked. A compliant USB-C source gives nothing to a port that shows Rp.

### F5. note: what a user must know about the two limits

- The monitor's limit acts on single conversions of 332 us with no averaging (`CONFIG 0x4017`, `monitor.c:6`): the charging current of
  a board's capacitors, 0.43 A into 1000 uF (0.16 to 0.74 A by the dVdt pin's spread), trips a limit set below it.
- A board with a large empty capacitor plugged into an outlet that is already on draws more than twice the fuse's limit: fast trip
  (500 ns), restart in current limit, thermal shutdown, latched. Switch on after plugging.
- A USB-C port takes nothing from its supply below 2.64 V (UVP rising 2.44 / 2.53 / 2.64, falling 2.35 to 2.55 V): the firmware refuses
  under 2.8 V (`PORT_LEAST`), which is right.
- The 12 V fuse's own limit, 3.56 to 4.43 A, straddles the monitor's full scale of 4.096 A (81.92 mV / 20 mohm): known in `docs/DESIGN_NUMBERS.md`.

## 2. The tables

### 2.1 The fuse that is ordered: TPS259474LRPWR (C2864845)

`mfg/jlc_footprint_cache.json` holds the supplier's record for C2864845: maker's part TPS259474LRPWR, VQFN-10 2 x 2 mm.
Device comparison table, SLVSFC9C page 4 (read as a picture):

| | TPS259470x | TPS259472x | **TPS259474x** |
|---|---|---|---|
| Over-voltage | adjustable lock-out (OVLO pin) | clamp, 3.8 / 5.7 / 13.8 V by a pin | **adjustable lock-out (OVLO pin)** |
| Over-current | active current limit | active current limit | **circuit breaker: off after the ITIMER interval** |
| Pin 3 | AUXOFF | PG | **PG** |
| Pin 4 | FLT | PGTH | **PGTH** |
| Suffix A / **L** | auto-retry after 110 ms / **latch-off** | | |

"4" is the breaker with an adjustable lock-out and PG/PGTH (no fault pin); "L" latches. **Right for both uses:** no fixed clamp (a clamp
variant would hold a 20 V port at 13.8 V), input 2.7 to 23 V recommended and 28 V absolute, an OVLO pin that can be tied low (12 V
outputs) or pulled low by a transistor (unlocking a port), and a latch that needs the firmware to switch on again. There is no fault
output; the firmware tells a trip from the readings and the INA226's flag, which is how it is written (`outlet.c`, `gone()`).

Every pin (netlist `cells.py fuses`; table 5-1 and figure 5-1, page 5, as a picture; all twenty the same within a kind, `same.py`):

| Pin | Name | Net (12 V / USB 5 V / supply to port) | The data sheet asks | Verdict |
|---|---|---|---|---|
| 1 | EN/UVLO | ENA_x: 100k to GND, 10k to the expander, the INA226's ALERT (direct, or through a BAT54C) | active high; do not float; at most 6.5 V, 5 V recommended | ok: 0 V or 3.0 V |
| 2 | OVLO | GND / 37k4 from IN over 10k / the same from SUPn, and a 2N7002 to GND | do not float; low = no lock-out; at most 6.5 V | ok: 0 V; 1.08 V; 4.2 V at 20 V locked (4.64 V at 22 V) |
| 3 | PG | open | open drain | ok |
| 4 | PGTH | GND | analog input, at most 6.5 V | ok: PG never rises, and nothing else depends on it (7.3.11) |
| 5 | IN | 12V / 5V / SUPn, 1 uF 50 V beside it | 2.7 to 23 V; 1 uF rated twice the supply (8.3.1) | ok |
| 6 | OUT | to the shunt | at most min(28, IN + 21) V; -0.3 V | ok, see F4 |
| 7 | DVDT | 4n7 50 V to GND | capacitor rated IN + 5 V; 100 ohm in series only above 10 nF | ok |
| 8 | GND | GND | | ok |
| 9 | ILM | 825R / 1k43, 866R / 604R to GND, nothing else on the net | 549 to 6650 ohm; under 50 pF; do not float | ok |
| 10 | ITIMER | 2n2 50 V to GND | capacitor rated 4 V | ok |

**Footprint** `hardware/lib/BenchPower.pretty/Texas_RPW0010A_VQFN-HR-10_2x2mm_P0.45mm.kicad_mod` against TI's land pattern (page 73) and
figure 5-1 (top view): 1 top left, 2, 3, 4 down the left, 5 the left bar, 6 the right bar, 7 bottom right, 8, 9, 10 up the right: **the
same.** Dimensions: side pads 0.6 x 0.25 at x = +-0.9, y = +-0.225 (TI the same); bars 0.3 x 2.4 at x = +-0.25 (the same); corner pads
an L of 0.6 x 0.3 and 0.25 x 0.65 reaching y = +-1.2 (the same; ours is centred at y = 0.70, TI's at 0.725: 25 um).

### 2.2 The fuse's settings

Limit = 3334 / R (equation 5). Spread from the accuracy rows of 6.5 (750 ohm: 3.960 / 4.452 / 4.840 A, that is -11 % and +8.7 %; the
same at 549 and 1650 ohm), and 1 % for the resistor.

| Kind | Fuses | R(ILM) | Limit, A: least / typical / most | Fast trip (201 %) | Highest limit a command may set | OVLO | Shunt, full scale |
|---|---|---|---|---|---|---|---|
| 12 V output | U2100..U2800 | 825R | 3.56 / 4.04 / 4.43 | 8.1 A | 3.5 A (70 mV) | none (pin at GND) | 20 mohm, 4.096 A |
| USB-A | U1100..U1400 | 1k43 | 2.05 / 2.33 / 2.56 | 4.7 A | 2.0 A (40 mV) | 5.69 V (5.52 to 5.89) | 20 mohm, 4.096 A |
| USB-C from 5 V | U1500, U1600, U1700, U1800 | 866R | 3.39 / 3.85 / 4.22 | 7.7 A | 3.3 A (33 mV) | 5.69 V | 10 mohm, 8.19 A |
| USB-C from its supply | U1501, U1601, U1701, U1801 | 604R | 4.86 / 5.52 / 6.06 | 11.1 A | 3.3 A (33 mV) | 5.69 V until unlocked | the same shunt |

- **ITIMER 2n2:** between the limit and twice the limit a load may stay 1.51 V x 2.2 nF / 1.8 uA = **1.85 ms** (1.13 to 3.19 ms from the
  chip's spreads, equation 6); then the breaker opens within 2 us and latches. Above twice the limit: off within 500 ns.
- **dVdt 4n7:** 0.43 V/ms (0.16 to 0.74); 12 V in 28 ms, 20 V in 47 ms; into 1000 uF 0.43 A (0.16 to 0.74 A); see F1.
- **EN/UVLO:** on above 1.183 / 1.20 / 1.223 V, off below 1.076 / 1.09 / 1.116 V; under 0.45 V (0.74 typical) is shutdown, and only that
  clears a latch ("pulling the EN/UVLO just below the UVLO threshold has no impact", 7.3.9). The expander's low gives 0 V: ok.
- **A short at the output:** fast trip in 500 ns, a new start after 30 us in current limit at ILIM (7.3.5.4), then thermal shutdown
  (48 W at 12 V: under 1 ms by figure 8-3), latched. The INA226 flags it at its next conversion as well.
- **Re-arming:** EN under 0.45 V or IN to 0 V (table 7-2, 7.3.9). The firmware drives the line low on every trip (`release()`), then
  reads the INA226's mask register, which clears that latch too.
- **Reverse current:** blocked in every state (7.3.7); 4.9 uA into OUT with 12 V there and the input at 0 V.
- **Nothing floats that must not:** EN 100k, OVLO to GND or its divider, ILM its resistor.

### 2.3 INA226AIDGST (C2653870): pins, addresses, shunts

Pins, table 4-1 on page 3 as a picture, against the netlist: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS (3V3), 7 GND, 8 VBUS, 9 IN-, 10 IN+:
**the same.** IN+ is on the fuse's side of the shunt and IN- and VBUS on the jack's side, at all 22: current to the load reads positive,
which the alert "shunt over limit" needs, and the bus voltage is the jack's. VBUS and the inputs bear 36 V in use and 40 V absolute
(5.1, 5.5); the highest here is 20.3 V, and the SMF20A's 32.4 V clamp is under 40 V. Common mode 0 to 36 V: an output at 0 V is inside.

Addresses from the straps (table 6-2, page 18, as a picture; `cells.py ina`), and every other chip on each bus (`cells.py bus`):

| Bus | Chip | Address | From |
|---|---|---|---|
| I2CA | U500 TCA6416A | 0x20 | ADDR at GND (SCPS194F, address table) |
| I2CA | U501 TCA6416A | 0x21 | ADDR at 3V3 |
| I2CA | U1101, U1201, U1301, U1401 (USB1..4) | 0x40, 0x41, 0x42, 0x43 | A1 GND; A0 GND, VS, SDA, SCL |
| I2CA | U1502, U1602, U1702, U1802 (USB5..8) | 0x44, 0x45, 0x46, 0x47 | A1 VS; A0 GND, VS, SDA, SCL |
| I2CA | U3301, U3401 (SUP3, SUP4) | 0x48, 0x49 | A1 SDA; A0 GND, VS |
| I2CA | U230 (5 V rail) | 0x4A | A1 SDA, A0 SDA |
| I2CA | U3300, U3400 TPS55288 (behind 2N7002 pairs) | 0x74, 0x75 | MODE 6k19, 24k9 (SLVSF01B table 7-2) |
| I2CA | U504 TCA9539 | 0x76 | A1 3V3, A0 GND (1110 1 A1 A0) |
| I2CB | U502, U503 TCA6416A | 0x20, 0x21 | ADDR GND, 3V3 |
| I2CB | U2101..U2801 (12V1..8) | 0x40..0x47 | A1 GND x4 then VS x4; A0 GND, VS, SDA, SCL |
| I2CB | U3101, U3201 (SUP1, SUP2) | 0x48, 0x49 | A1 SDA; A0 GND, VS |
| I2CB | U201 (12 V input) | 0x4A | A1 SDA, A0 SDA |
| I2CB | U3100, U3200 TPS55288 | 0x74, 0x75 | MODE 6k19, 24k9 |

**No two alike on a bus.** The TCA9539 at 0x76 is the only free neighbour of the converters' 0x74 and 0x75: right. The firmware's tables
(`firmware/src/board_tables.c`: 22 monitors with bus, address and shunt, 5 expanders, 4 supplies) equal this table, and its 80 expander
lines equal the netlist (`lines.py`: 0 differ).

**ALERT** is open drain, active low after reset (mask register 0 at power-on: no alert, pin released).
- 12 V and USB-A cells and the four converters: ALERT is tied straight to the enable node. Its pull-up is the expander's pin through 10k.
  ALERT low: the node is at about 0.04 V (0.4 V at 3 mA guaranteed; 0.33 mA flows): under 1.076 V, the fuse is off; under 0.4 V, a TPS55288 is in shutdown.
- USB-C: one INA226 for two fuses. D1500 (BAT54C: 1 and 2 anodes, 3 common cathode, Nexperia table 2) has its anodes on ENA_U5 and
  ENA_V5 and its cathode on ALERT: **the right way round**; ALERT low pulls both to 0.04 V + 0.32 V at most (25 C) = 0.36 V: off. One
  enable cannot raise the other: the second diode is reverse biased (2 uA at most into 9.1k: 18 mV).
- **Does it stay off?** The fuse does not latch on its enable; the INA226 does, if LEN is set. The firmware writes mask 0x8001 (SOL and
  LEN, `monitor.c:7`) and reads the mask register (which clears the latch, SBOS547C 7.1.7) only after the expander's line is low
  (`outlet.c`, `release()` and the comment at line 730). So yes, as long as the firmware is that one. Conversion 332 us shunt + 140 us
  bus, no averaging: the alert comes within 0.5 to 1 ms, before the fuse's own 1.85 ms.
- U201 and U230 (input and 5 V rail) pull ALLOFF_N, which is every expander's RESET (R313 10k to 3V3, C318 100n): all enables fall.

**Sense traces** (`kelvin.py`, two cells looked at: R2103/U2101, R1511/U1502): each 0.2 mm trace starts inside its shunt pad at the edge
that faces the other pad, not in the pour that carries the current: a proper four-wire tap for a two-pad part.

### 2.4 "Off with no firmware" (`off.py`: all 46 enables follow the pattern, none differs)

| What (how many) | Path from the expander | 3V3 there, expander in reset (inputs) | 3V3 absent, 12 V or 5 V there | Expander low | Expander high | Threshold |
|---|---|---|---|---|---|---|
| Fuse EN (20) | pin, 10k, node with 100k to GND and ALERT (or a BAT54C anode) | at most 0.11 V (1 uA of the pin, table 6.5 of SCPS194F, + 0.1 uA of EN, in 100k) | 0 V: nothing on the node leads to 12 V or 5 V | 0 V | 3.0 V (3.3 x 100/110) | on at 1.183 to 1.223 V, off under 1.076 to 1.116 V |
| Converter EN/UVLO (4) | the same, ALERT direct | at most 0.11 V | 0 V | 0 V | 3.0 V | high above 1.15 V, UVLO 1.20 to 1.26 V, shutdown under 0.4 V (SLVSF01B 6.5) |
| Unlock, 2N7002 gate (4) | pin direct, 100k to GND | at most 0.11 V: off, port locked at 5.69 V | 0 V: locked | 0 V | 3.3 V: OVLO pin at about 40 mV | gate threshold 1.0 to 2.5 V (CJ) |
| Qwiic TPS2553 EN (2) | pin direct, 100k to GND | at most 0.15 V | its input is 3V3: no supply | 0 V | 3.3 V | high 1.1 V, low 0.66 V |
| USB data switch OE (8), low = on | pin direct, 100k to 3V3 | at least 2.7 V (5 uA + 1 uA in 100k): off. The chip's own 6 Mohm pulls down, so this resistor is what keeps it off | chip without supply | 0 V: on | 3.3 V: off | high 1.4 V, low 0.5 V |
| Contact, relay LED (8) | pin, 200R, LED to GND | at most 1 uA of leakage: open (it closes at 0.8 mA typical and releases at 0.35 mA typical, GAQY212GS table) | 0 | 0 | about 9.5 mA: closed | no resistor across the LED: the maker's guaranteed figure for open is under 0.7 V at the LED, which 1 uA does not strictly give; physically 350 times too little light |

No enable has a pull-up to a rail that comes before 3.3 V. An unpowered expander's pins are diodes to its own 0 V supply. Reset is by
power-on (1.0 to 1.4 V) or by ALLOFF_N low; both make every pin an input (SCPS194F section 8, overview; SCPS202C for the TCA9539); neither chip has
internal pull-ups on its port pins. The INA226's ALERT can only pull down.

### 2.5 The parts around a cell

| Part | For | Rating against use | Verdict |
|---|---|---|---|
| SS34, MDD (C8678), D_SMA, cathode (pin 1) on the output, anode on GND | takes the negative swing when the fuse cuts an inductive cable (TI's own advice, 8.3.1) | 40 V reverse against 20.3 V; 0.55 V at 3 A | ok, the right way round. -0.55 V is past the fuse's and the INA226's -0.3 V DC, as in TI's circuit; the fuse bears -0.8 V for 1 us |
| SMF20A, Jingdao (C353298), cathode on the output | positive spikes and ESD at the jack | stand-off 20 V, breakdown 22.2 to 24.5 V at 1 mA, 32.4 V at 6.2 A | ok at 20.3 V (0.3 V over the stand-off, 1.9 V under the lowest breakdown: microamperes). 32.4 V is over the fuse's 28 V, but only at amperes of surge, and 22 uF stands before it; under the INA226's 40 V |
| 22 uF 25 V X5R 1206 (C12891) at each jack | the 1 uF or more that TI asks at OUT | 20.3 V of 25 V | ok (a few uF are left at 20 V) |
| 4k7 0805 bleeder | empties the jack | 88 mW of 125 mW at 20.3 V | ok; see F3 |
| Shunt 20 mohm HoYLR1206 1 W 1 %, 10 mohm RLM12FTCMR010 1 W 1 % | | 0.39 W at 4.43 A; 0.37 W at 6.06 A | ok |
| WS2812B-2020-V6 (C52917434): 1 DO, 2 GND, 3 DI, 4 VDD | the outlet's light | VDD 3.3 to 5.3 V: the rail is 5.10 V, 5.19 at most. DI high from 0.55 VDD = 2.9 V: the first is driven by U301 SN74AHCT1G125 at 5 V through 330R, the others by the LED before | ok, 0.11 V under the maximum. Chain: D300, 12V1..8, SUP1..4, USB8..1 = the firmware's `led_of` |

### 2.6 Qwiic switches U720, U721: TPS2553DBVR (C55266)

Device comparison (SLVS841G page 3, as a picture): TPS2553DxVx = **enable active high, auto-retry (constant current), no discharge**; the
"-1" latches. DBV pins (page 4): 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT: the netlist has 3V3, GND, EN_QWn (100k to GND), open,
80k6 to GND, QWn_3V3 (10 uF, the socket's pin 2, the bus pull-ups). **As defined.** Limit with 80k6 (equations 1 to 3, range 15 to 232 k):
**292 / 329 / 371 mA.** The socket: 1 GND, 2 3V3, 3 SDA, 4 SCL, as Qwiic has it.

### 2.7 Supply pins by voltage

| Chip | Pin | Rail | Allowed |
|---|---|---|---|
| TPS259474L | IN | 12V; 5V (5.10); SUPn 0 to 20.3 V | 2.7 to 23 V in use (off under 2.35 to 2.64 V), 28 V absolute |
| INA226 | VS | 3V3 | 2.7 to 5.5 V |
| TPS2553 | IN | 3V3 | 2.5 to 6.5 V |
| TCA6416A | VCCI, VCCP | 3V3, 3V3 | 1.65 to 5.5 V each |
| TCA9539 | VCC | 3V3 | 1.65 to 5.5 V |
| TS5USBC402 | VCC | 3V3 | 2.3 to 5.5 V |
| WS2812B-2020 | VDD | 5V | 3.3 to 5.3 V |
| SN74AHCT1G125 | VCC | 5V | 4.5 to 5.5 V |

## 3. Checked and found right

- All blocks of a kind are the same but for the address straps, the end of the LED chain and the converters' MODE resistor (`same.py`:
  4 USB-A of 29 parts, 4 USB-C of 56, 8 outputs of 17, 4 supplies of 45).
- Order codes against the supplier's cached records in `mfg/jlc_footprint_cache.json`: C2864845 TPS259474LRPWR, C2653870 INA226AIDGST,
  C55266 TPS2553DBVR, C182336 TCA6416ARTWR, C131972 TCA9539PWR, C37704 BAT54C,215 (Nexperia), C8678 SS34 (MDD), C353298 SMF20A,
  C8545 2N7002 (CJ), C52917434 WS2812B-2020-V6.
- TCA6416A in the RTW package: the netlist uses the RTW numbers (1 P00 ... 18 ADDR, 19 SCL, 20 SDA, 21 VCCP, 22 INT, 23 VCCI, 24 RESET;
  figure 5-2, page 3, as a picture), not the TSSOP's. TCA9539PW: 1 INT, 2 A1, 3 RESET, 21 A0, 22 SCL, 23 SDA, 24 VCC: as in the netlist.
- The two fuses of a USB-C port share their output: with one at 20.3 V the other (input 5.1 V) blocks and sees 15.2 V of its 21.
  Both on at once does no harm. The lock (OVLO from SUPn, opened by the 2N7002) is in hardware and is closed in reset and without 3.3 V.
- The OVLO pin at 20 V locked: 4.2 V of 6.5 V. The 2N7002 holds it at about 40 mV with 0.53 mA (gate 3.3 V, threshold 2.5 V at most).
- Capacitor ratings: dVdt and ITIMER 50 V X7R, input 1 uF 50 V (`gen/passives.json`).
- I2C pull-ups 1k to 3V3: 2.9 mA at 0.4 V, inside the 3 mA of every chip on the bus.

## 4. Not checked, and what would

- **F1's numbers** rest on one figure read off a picture; a bench test on the first board settles it (above).
- The fuse's steady heat (1.1 W at 5 A and 45 mohm in a 2 x 2 mm package, 41.7 to 74.5 K/W) and the copper under pads 5 and 6: the
  layout's and the heat test's part, not looked at here.
- The sense taps of the other 20 shunts (two looked at; the cells are tiles, so they should be alike): `kelvin.py` prints four cells, and more with their references added to its list.
- JLCPCB's rotation and pin 1 for the RPW package (`mfg/jlc_rotation.py`): not my part.
- The TPS55288's side of its enable beyond the thresholds, and its level shifters: the converters' helper.
- Behaviour of an expander's pins while its supply ramps through 0 to 1 V: the data sheet promises inputs after power-on reset and says
  nothing before; at 1.0 to 1.4 V of supply a pin could give at most 1.27 V at the enable node, at the threshold. A scope on ENA_P1
  during power-up of the first board shows it.
