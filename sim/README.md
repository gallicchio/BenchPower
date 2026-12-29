# sim: what the board does, computed from its files

Everything here is computed from `hardware/BenchPower.kicad_pcb`, KiCad's netlist and the parts' data sheets. **Nothing in it has been measured on a board.** What each result
rests on is at the top of its script; `bringup/` has the measurements that would show it wrong.

| Script | What | Result, 2026-12-23 |
|---|---|---|
| `pi/dc.py` | volts lost and amperes per via in every power net | in the build's report |
| `field/usb.py`, `field/eyes.py` | the USB 480 Mbit/s links in three dimensions: 15 solves for the 21 links (the pieces from switch to plug are one copper four times, for USB-A and for USB-C), then the eye with the chips' capacitance and the clamps, at the plug, before any cable | with usual parts every link clears its template of USB 2.0: the ports 333 mV open where 300 are needed, the PC's plug 301 (the isolator's pins have 19 pF), the links between chips 274 where a receiver needs 150. **With every part at its limit at once** (10 pF at a hub, the switch at 9 ohm and 6.2 pF) three of the eight ports are 1 to 4 mV under the 300, the links between chips at 251 or more; crossings within 57 ps of a bit's 2083; 68 to 92 ohm; 45 ps between D+ and D- at the most, of 100 |
| `field/hot.py`, `spice/ring.py` | the converters' switching loops in three dimensions, then how far the switching nodes overshoot | 0.6 to 1.0 nH a loop, 1.3 at the supplies' gate drivers. A supply's output node reaches 23.6 V of 25 at 60 W and 24.7 at the coil's limit, with the snubber (up to 28.4 without: it was added for this); its input's transistors 29.8 V of 30 with the 4.7 ohm in the gate (33.8 without). The other two converters 28 V of 32 at the most |
| `thermal.py` | heat, from the board's copper; calibrated on TI's figure for its own board (29 K/W against 30) | three supplies at 60 W, 5 V at 8 A and 20 A at the input: hottest chip 110 C in a room of 25, 123 C at 40. No fan. It is more than the firmware allows at once (248 W by its sum, of 228). In that hot room the thermistors stand 2 C under their limits: with much more than that the firmware stops everything, which is meant |
| `spice/short.py` | a dead short at each kind of outlet, with the cable's inductance | the fuses' inputs stay under 26 V of 28. Their outputs go 1 to 4.4 V under ground for up to 8 us, where TI allows 0.8 V for 1 us; TI's own circuit does the same. A supply shorted at 20 V: its chip's output pin 1.9 V under ground (0.3 by its sheet) for a moment, and 6.9 V across its shunt (6) if the short is at the jack itself. **A bench test repeats it twenty times** |
| `spice/loops.py` | the converters' control loops, with what a user may hang on | supplies 62 degrees or more alone, 51 with 2200 uF, 28 with 10 mF; the 5 V rail 68 and more; 3.3 V 38 to 53, and 30 to 40 with 100 uF on a Qwiic board |
| `spice/input.py` | the 12 V input: plugged in live, switched on, cut off at 20 A | every part inside its limits; 35.6 V of 40 across the switch at the worst |
| `spice/i2c.py` | both internal buses with their tracks as lines | rise 236 ns of 300 at the worst, low 0.40 V |
| `spice/digital.py` | SPI, SWD, clocks and enables: ringing, set-up and hold | all inside, once the ADC's wires had the controller's weakest drive |
| `spice/crosstalk.py` | 1197 pairs of neighbours | none beyond what its victim allows |

`python3 -m pytest -q sim/test_sim.py` (some 100 s) runs these on the board as it is **and with a fault planted in each** (the 10 nF that was first drawn, no 150 pF, no 22 uF at the fuse,
no gate capacitor, ...): each has to be noticed. The field solves take hours and are kept as numbers in `field/links.json` and `field/hot.json`.

**Do not put polymer capacitors in place of C243 and C244, the 5 V rail's 220 uF electrolytics, and do not leave out C241.** The TPS56A37's loop needs C241's 150 pF across its upper
feedback resistor (without it 20 degrees) and rests partly on those capacitors' resistance.

    ~/.local/micromamba/envs/em/bin/python sim/field/hot.py          the field solves need openEMS, the heat model scipy and pyamg
    python3 sim/spice/ring.py                                        the SPICE decks need numpy and libngspice, which KiCad brings along
