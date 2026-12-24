# Bringing up a board

Written by `bringup/run.py --write` from [`steps.py`](steps.py); do not edit. **No board exists yet** (2026-12-23): the steps have run on the simulated board, where planted faults show that they can fail (`test_bringup.py`).

**To have ready:** the bench supply (12 V, 3 A) and, for the last steps, the 12 V, 20 A supply that the unit is for, a meter, a 10 ohm 50 W resistor on a 5.5 x 2.1 mm barrel plug, a 10 ohm 10 W resistor on a USB-A plug and on a USB-C plug, a 100 ohm 10 W resistor, an electronic load, a 9 V battery, one plug of each kind with its wires joined, two USB 2.0 flash drives, a Pico.

**Start:** `python3 bringup/run.py /dev/serial/by-id/usb-Gallicchio_BenchPower*`. It says one thing to do at a time, and writes what it measured. The first three steps need no USB cable: `python3 bringup/run.py --cold`.

## Steps it carries out

1. **Cold, with a meter** (`cold`, with a meter)
   - *Connect:* Nothing connected at all. A meter on ohms.
   - *Why that number:* A solder bridge on a rail is found here for nothing, and with power for the price of a board. The lowest values are estimates: a bridge is under 5 ohm, chips are far over them. The cans take a while to fill from a meter.
2. **First power** (`first_power`, with a meter)
   - *Connect:* The bench supply on the XT60: 12.0 V, limited to 1.5 A (it fills the board with 0.2 A for a quarter of a second, then the converters start; a much lower limit makes it start over and over). No USB cable, nothing on any output.
   - *Why that number:* A blank controller, so only resistors hold the outputs off. Everything on 3.3 V takes 1.42 A at the very most with every port busy (docs/DESIGN_NUMBERS.md), 0.45 A of 12 V; with nothing running it must be less.
3. **The rails, by a meter** (`rails`, with a meter)
   - *Connect:* The same. The meter's black lead on a USB shell.
   - *Why that number:* Before the controller gets a program: its own ADC cannot say whether 3.3 V is right, because that is its reference.
4. **Who it is, and its own rails** (`itself`)
   - *Connect:* The PC's USB cable; the firmware loaded (picotool, or the BOOT button held while RUN is pressed).
   - *Why that number:* *TST? asks every chip on both I2C buses for its address, both ADCs for their identity and the rails for their voltage.
5. **Everything off is off** (`all_off`)
   - *Connect:* The same.
   - *Why that number:* What the expanders' reset must give, and what a fuse leaks: under 0.1 V into the monitor's own resistance.
6. **Each outlet alone** (`each_alone`)
   - *Connect:* The same: nothing on any outlet.
   - *Why that number:* One outlet on, and only that one: a crossed enable, monitor or address shows as a voltage somewhere else.
7. **Each outlet with a load** (`each_loaded`)
   - *Connect:* The 10 ohm load, moved from outlet to outlet: every light is white where it is wanted next. No key to press.
   - *Why that number:* The current is the voltage over 10 ohm. With the limit set below it, the outlet must go off by itself, by its monitor and not by the firmware.
8. **A short circuit** (`short`)
   - *Connect:* A plug with its two wires joined: on USB1, USB5, OUT1 and OUT8 in turn.
   - *Why that number:* The electronic fuse opens in microseconds (it trips at twice its limit); the rail must not dip enough to disturb the neighbour.
9. **USB-C: which way round, and what is offered** (`usb_c`)
   - *Connect:* A USB-C cable with a board or a 5.1 k plug on USB5 to USB8, each way round.
   - *Why that number:* 5.1 k to ground on one CC wire, against the pull-ups of the offer: 0.41, 0.98 and 1.72 V at the board; the other wire stands higher, at 2.4 to 3.1 V. A wire that offers nothing lies at ground.
10. **A supply on a USB-C port, and its lock** (`supply_to_port`)
   - *Connect:* Nothing on USB5 to USB8, or on the supplies' jacks.
   - *Why that number:* Above 5.4 V the port refuses; unlocked it follows its supply; and off, it is locked again.
11. **A board pulled out at 9 V** (`pulled_out`)
   - *Connect:* The USB-C cable with its 5.1 k plug, or a board that bears 9 V, into each of USB5 to USB8, and out again.
   - *Why that number:* An unlocked port must not leave its voltage on an open socket: the firmware looks at the CC wires fifty times a second and switches off when the board has gone.
12. **The lock itself** (`lock`)
   - *Connect:* Nothing on USB5 to USB8, or on the supplies' jacks.
   - *Why that number:* The firmware refuses before the comparator is ever asked. Here it raises a port's own supply past the lock, 20 mV at a time, until the port's fuse opens by itself: 5.52 to 5.89 V by its resistors, and a step.
13. **The voltage inputs** (`inputs`)
   - *Connect:* One wire on SUP1's screw terminal (15 V, 0.1 A). It goes from input 1 to input 16 in turn, half a second on each; the others stay open. No key to press.
   - *Why that number:* One input at a time, so that crossed or joined ones show: every other input must stay at zero. The board measures its own supply, which its monitor also measures; 4 % before calibration, and each input is calibrated against that monitor (0.1 %, a 1 % shunt does not enter) on the way.
14. **The button** (`button`)
   - *Connect:* A finger on the red button. Nothing on any outlet.
   - *Why that number:* One wire resets every expander: everything goes off with no firmware in the way, and the firmware says so. Something of each of the five is on, and a supply at 9 V; the firmware also says if a chip was not reset by the wire and had to be told.

## Steps for a person

| Step | Connect | Must be | Rests on |
|---|---|---|---|
| **Every USB port at 480 Mbit/s** | A USB 2.0 flash drive, moved from port to port, each USB-C port both ways round. `bringup/usb_walk.py` watches Linux and says which port it saw. Then two drives at once, one in USB 1 and one in USB 5, each read whole while the other is. | The drive appears at the hub port it is in, at 480 Mbit/s, and 64 MB read back without an error, alone and beside the other. With `:PORT:SWAP` on it must not appear. | The isolator, two hubs, the data switch and the pairs between them (`tools/check_board.py` says how long). A port that only comes up at 12 Mbit/s is a fault of the pair. |
| **The probes** | `:PROBe:BOOT 1`, load `firmware/build-probe/debugprobe.uf2` (`python3 firmware/build.py --probe`; not the file Raspberry Pi offers, which is for an RP2040), then a Pico on the SWD and UART sockets. | openocd reads the Pico's ID; text goes both ways. | Raspberry Pi's own firmware and pinout. |
| **The 5 V rail under a step** | An electronic load on USB5 (`:PORT:LIMit 5,3.3; :PORT 5 ON`), 0.3 to 3 A at 100 Hz, edges of 1 A/us; then the same on USB5 and USB6 at once. A scope, AC coupled, on C238 (the converter's side of its shunt) and on the can C243. | Under 0.15 V down and up at either, and at most one ring after an edge. The same ring grows with the load: stop. | The converter has 550 uF behind its shunt, and its data sheet's table ends at 220. A port switched on by its fuse rises in milliseconds and would show none of this. If it rings on, take C243 or C244 out. `sim/` has what it should look like. |
| **The I2C edges** | A scope with a short ground spring on SDA and SCL of each bus, at the chip farthest from the controller, while `:MEASure:ALL?` runs. | Up from 1.0 to 2.3 V in under 300 ns, down to under 0.4 V, no ledge between. | 1 k pull-ups on an estimated 200 pF. The slowest part asks 300 ns at 400 kHz; TI's converter names 120 for its fast mode plus. |
| **The inputs' sign** | A 9 V battery the wrong way round on input 1, then on input 9; a meter beside it. | The meter's voltage, negative, within 0.5 %; the others at zero. | Everything else the board can measure on itself is positive. |
| **20 V on every pin a board could put it on** | The bench supply at 20 V **through 100 ohm, 10 W**, its ground on the unit's, onto USB1's 5 V, USB5's CC wires and OUT1, one after another; then USB1's own 5 V onto its D+ and D-, as a bent plug does it. **Not 20 V on D+ or D-:** that is the data switch's absolute maximum. Then steps `itself` and `each_alone` again. | Nothing changes, and the PC's port never drops. | PLAN.md section 4, line by line. The last step: it may cost the board. |
| **The 3.3 V rail** | Nothing on Qwiic 1. `:QWIic:POWer 1,ON`, and a wire from its 3.3 V (the red wire of a Qwiic cable) to voltage input 1, calibrated. `:MEASure:INput? 1`. | 3.23 to 3.43 V. | `*TST?` measures this rail with the controller's ADC, whose reference it is: it would say 3.3 V of any. The voltage inputs' converter has a reference of its own. |
| **A live board on a unit that is off** | The XT60 and the USB cable out. 3.3 V (a Pico's) through 1 k and a meter onto pins 1 and 3 of each debug socket, then onto SDA and SCL of both Qwiic sockets. | Under 0.5 mA at each, and the unit's 3.3 V rail stays under 0.3 V. | The clamps on these sockets have their supply pin open, so that nothing leads from a board's pins to the unit's rail. |
| **The barrier** | The bench supply's 32 V between the PC's shell and the unit's ground, through 1 M and a meter. | Under 1 uA; and USB keeps working with the bench's ground 32 V up. | ADuM3165, 3.75 kV; 5.05 mm of gap. Nobody claims more than was measured. |
| **The supplies' corners** | An electronic load on each supply's jack in turn, a meter on the jack: 0.8 V into 3.5 A, 1.1 V into 5 A, 12 V into 5 A, 20 V into 3 A, a minute each; then its limit at 1 A and at 5 A (`:SUPPly:CURRent`) and the load raised until the voltage falls. | The voltage it was set to, less 10 mV for each ampere, within 1 % and 10 mV; the current at which it falls within 5 % of the limit; `:MEASure?` within 1.5 % of the meter and of the load. | 5 A are promised from 1.1 V up, because the converter's own limit falls with the voltage (`docs/DESIGN_NUMBERS.md`); 60 W; and `docs/COMMANDS.md`: the shunt lies between what is regulated and the jack. |
| **The outlets' limits** | The electronic load on USB1 (`:PORT:LIMit 1,2`), USB5 (3.3) and OUT1 (`:OUTPut:LIMit 1,3.5`): raised slowly to 5 % under the limit, a minute there, then over it. | It stays on under the limit and goes off within 3 % over it, and `:PORT?` says `TRIPPED,LIMIT`, never `FUSE`. | Each fuse carries its outlet's highest limit even at the low end of its spread (`gen/design.py`). |
| **The supplies' heat** | Each supply **alone**, SUP1 to SUP4: 20 V into 20 ohm, then 10, then 6.7 (3 A, 60 W), a quarter of an hour each, no fan, a thermal camera on U3100, U3200, U3300 and U3400; then the pair 1 and 4, the farthest from the thermistor; then all that the budget allows. `:MEASure:TEMPerature?` beside it. | Alone at 60 W a chip at about 75 C and nowhere over 105; with all that the budget allows every chip under 115 and the thermistors under 72 (`sim/thermal.py`, a room of 25 C). Write down each chip's and the thermistors' readings. If a chip is over 125 while the thermistors are under `hot_limit` in `firmware/src/outlet.c`, lower that limit. | One thermistor for four converters: TH501 is 12.5 mm from U3200 and U3300 and 37 from U3100 and U3400, which alone it hardly feels. It watches the board; a single converter that has gone wrong shuts itself down at 175 C (its data sheet). |
| **The 3.3 V rail under a step** | A Qwiic board with 100 uF on its 3.3 V, or that capacitor alone, on Qwiic 1, `:QWIic:POWer 1,ON`; then 10 ohm (1 W) onto the same pins by hand, on and off. An oscilloscope on the rail at C265, 50 mV a division, AC. | It dips and settles in one or two swings, by less than 150 mV, and does not ring on. | The TPS62933's loop has 38 to 53 degrees with this board's 108 uF and 30 to 40 with 100 uF more (`sim/spice/loops.py`): stable, with less in hand than the other rails. TI's own examples have 40 uF. |
| **The supplies' switching nodes** | SUP1 at 20 V into 3 A (first at 12 V, then at 20). An oscilloscope of 200 MHz or more, its probe with the short ground spring: from L3100's pad on the snubber's side (R3109) to the ground end of C3122; then from the coil's other pad to the ground end of C3104. The same on SUP2 to SUP4 at 20 V. | On R3109's side no peak over 24 V at 20 V out. On the other side none over 28 V, with SUP1 at 5 V and 5 A. | The TPS55288's SW2 bears 25 V. Its own transistors' speed is not in its sheet, so `sim/spice/ring.py` fits it to published waveforms and finds 22.7 to 23.6 V at 60 W and 23.5 to 24.7 at the coil's limit. Over 24.5 V: put 2.2 nF at C3122 if R3109 stays under 100 C, or lower the supplies' ceiling to 18 V in the firmware. On the other side the AON7544 bears 30 V, and 36 for 100 ns. |
| **Dead shorts, again and again** | One outlet of each kind (USB1, USB5 at 5 V, USB5 from SUP1 at 20 V, OUT1, and SUP2's jack at 20 V): a screwdriver's blade straight across the plug's contacts, twenty times each, with a second between; an oscilloscope on the outlet and on its fuse's input. | After each twenty the outlet works as before: its voltage, its limit within 5 % of what it was, and under 0.1 V with the outlet off. The fuse's input stays under 28 V. | The capacitor on the outlet rings with the short: the fuse's output pin is 1 to 3 V under ground for some microseconds (over 4 V at 20 V), where TI allows 0.8 V for 1 us, and TI's own circuit does no better (`sim/spice/short.py`). A supply's shunt sees 7 V for a moment where its chip is rated 6. Nothing says that it breaks; only this can say that it does not. |
| **An hour of everything** | The groups at their most together, 21 A of fuse and supply behind them: USB1 and USB2 at 1.5 A, USB5 and USB6 at 2.5 (8 A in all); OUT1 and OUT2 at 3 A, OUT3 at 2 (8 A); SUP1 at 12 V and 5 A. A room of 25 C, no fan. Only after the steps above. | No part over 105 C by a thermal camera, no trip, the 5 V rail over 4.9 V, over 4.75 V at the far end of each USB port's socket, the thermistors 10 C under `hot_limit`. Write all of them down. | 215 W of the 228 that the firmware shares out; 1.8 W in the 5 V converter at 8 A; `sim/thermal.py`. |
