# The concept and the choice of parts (question G1), written before the helpers reported

## Is it the right board?

**Yes.** What a hand does at a bench while a board is brought up is plug, unplug, switch, limit, ramp, press and measure, and every one of those has its circuit here. Three things about the concept are better than usual and should be kept in any later revision:

1. **Safety does not depend on the program.** Every enable is an expander line that is an input after power-up and after reset, behind 10 k, with 100 k to ground at the part's own pin (`work/enables.py`
   lists all 80 lines: none is left to float but the eight relay LEDs, which hold themselves low). One wire resets all five expanders, and the input's and the 5 V rail's monitors can pull that wire too.
2. **A limit set by a command trips in hardware** (the monitor's alert on the fuse's own enable), and a fixed limit of the fuse stands behind it.
3. **What is shared is small.** Of 1080 parts, about 160 are needed by everything: the input, the 3.3 V converter, the isolator, hub 0 and the controller. The other 900 are twenty cells, eight ports and four supplies
   that fail one at a time. So a dead board can come only from that shared part, which is where the bring-up should begin and where this review looked hardest.

## What I would have done differently (none of it is a reason to hold the order)

| | Cost of leaving it | Cheapest answer |
|---|---|---|
| **One way in.** If the isolator, its crystal or hub 0 does not work, no command reaches the board | A good board that cannot be talked to, until a wire is soldered | Nothing on the board. In the firmware: accept the same commands on the controller's debug UART (J301). The second probe of another BenchPower, or a Raspberry Pi debug probe, then drives a board whose USB is dead. Its SWD socket (J300) already loads the first program without USB |
| **A supply's output goes straight to its jack** (the fuse cannot pass less than 2.7 V) | A board with a battery, or a second supply set higher, feeds the TPS55288's output. What the converter then does is in its data sheet, not in a part that blocks | Known and written down in `PLAN.md`; the helpers' report on the supply says what the chip does. A sentence in `docs/COMMANDS.md` if it is not there |
| **No small-current range.** 20 mohm and 2.5 uV a step: 0.125 mA a step and about +-0.5 mA of offset | Sleep currents of a board cannot be read | A later revision: a second shunt. Not now |
| **No case.** 20 A and 20 V on an open board among boards under test | A dropped screw | Two acrylic plates on the five mounting holes |
| **The lock opens if one resistor is missing.** The top resistor of a USB-C port's lock (R1505, 37.4 k) open leaves the fuse's over-voltage pin at ground: unlocked for good | A port that passes 20 V without the command, on one board, from one bad joint | It is tested: `:PORT:LOCK:TEST?` on each port of each board is in the bring-up. Keep that step for every board, not only the first |

## The parts

| Part | Why it is the right one | What could go wrong | Verdict |
|---|---|---|---|
| **ADuM3165** isolator, $16.77 | The only stocked 480 Mbit/s isolator; clock on the PC's side, so the bench side may be off | Needs a 24 MHz crystal of <= 50 ppm with a load under 10 pF: the X322524MMB4SI is 10 pF, +-10 ppm, with 8.2 pF on each pin (about 7 to 9 pF with the copper). Counts as two hubs; no USB "sleep" (L1), which neither the hubs nor this firmware offer | right |
| **USB2514B** hub, four | Works from straps alone, so a blank controller is reachable; one footprint four times | A reset that ends before its crystal runs; straps read at reset | right |
| **TS5USBC402** data switch | One part cuts, exchanges and stands 18 V on the connector's side | 0.4 mm DSBGA, the finest part on the board; 117 in stock for 16 | right; the part to X-ray |
| **TPS259474L** fuse, twenty | 2.7 to 23 V, reverse blocking, latching, a circuit breaker with a timer; the adjustable over-voltage pin is what makes the lock | The "4" is a circuit breaker, not a current limiter: an inrush longer than the timer trips it. That is the wanted behaviour on a bench | right |
| **INA226** monitor, twenty-two | 36 V, an alert that latches, sixteen addresses | 349 in stock for 44 | right |
| **TPS55288** buck-boost, four | Its own worked example is this supply; limit and voltage by I2C; output off at power-up | Two addresses only: two on each bus, each behind a pair of pass transistors that take it off the bus when it has no supply | right |
| **TPS56A37**, **TPS62933P** | 28 and 30 V parts on a 12 V bus that may see 15 | | right |
| **LM74800** with two BSC014N04LS | Reverse, over-voltage and slow switch-on in one part | A big MOSFET is weak in linear operation: the switch-on must stay slow, and the loads must wait (both converters' enables are dividers that start at about 8 V) | right |
| **RP2354A**, three | Flash inside, a USB boot loader in ROM, the group's standard block | | right |
| **TCA6416A**, **TCA9539** | Inputs after reset: the whole "all off" | | right |
| **ADS131M08**, two | More converter than 16 slow inputs need ($8.70); it buys simultaneous readings and no multiplexer on a 1 M divider | | fine |
| Connectors | Barrel jack by listing 5 A, 24 V; USB-A 1.5 A; XT60 35 A | A barrel jack at 5 A is at its listed limit: the screw terminal beside it is the one to use for hours | fine, and said |

**Stock on 2026-12-24** (JLCPCB's own records, `tools/jlc_cache.json`): every one of the 109 codes at least seven times the need of two boards; the thinnest are the data switch (117) and the INA226 (349).
