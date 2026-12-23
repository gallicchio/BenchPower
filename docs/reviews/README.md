# Reviews of the design

| Review | By | Of |
|---|---|---|
| [2026-12-23_electrical.md](2026-12-23_electrical.md) | a second agent (Claude), given the netlist and the data sheets and not the author's conclusions | the circuit, before routing |

## What was done about each finding of 2026-12-23

| # | Finding | Done |
|---|---|---|
| 1 | The cut-off MOSFET at switch-on is outside its operating area | Fixed: C203 is 1 uF, 0.13 A typical and 0.20 A at the most, against 0.42 A allowed for ever at 13.2 V (`gen/design.py`, checked at every build). As first drawn, with 22 nF, it was 5.9 A |
| 2 | A supply that is off may hold its I2C bus down | Fixed: a 2N7002 in SCL and SDA of each supply, its gate on that converter's own VCC. `gen/build_model.py` fails if a TPS55288 meets a bus any other way |
| 3 | The probes' boot pins pull each other | Fixed: a BAT54C in each, and a pull-up |
| 4 | The probes' RUN lines float at half level under a blank controller | Fixed: 10 k to 3.3 V on each |
| 5 | The gate capacitor lifts HGATE over OUT at power-off | Fixed: a 12 V Zener diode from HGATE to 12V_SW |
| 6 | 5.21 V is close to the LEDs' 5.3 V | Fixed: 5.10 V, 5.23 V at the most |
| 7 | 20 V on a CC wire with the unit off: 155 mW in a 125 mW resistor. 20 V is also the most a fuse's output takes then (21 V) | Accepted and written into `PLAN.md` section 4 |
| 8 | 550 uF on the 5 V converter; its table ends at 220 | Accepted: 440 of it stand behind the shunt and have resistance of their own. The bench looks at it under a load step; C243 or C244 comes out if it rings |
| 9 | The charge pump's capacitor is at its minimum | Fixed: 220 nF |
| 10 | Which debugprobe | The probes need the Debug Probe's pins on an RP2350: a build of our own, `firmware/README.md` |
| 11 | `PLAN.md` said the power-good holds the expanders' RESET | Corrected; it holds the first two hubs' |
| 12 | 2.2 k is slow for 400 kHz | Fixed: 1.5 k |
| 13 | Supplies at their corners | Noted: 5 A at 0.8 V is at the inductor's limit |

**Its ranking of what may keep the board from working at first:** USB at 480 Mbit/s through the chain; the I2C buses (now fixed); the 12 V input (now fixed).
