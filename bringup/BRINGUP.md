# Bringing up a board

Written by `bringup/run.py --write` from [`steps.py`](steps.py); do not edit. **No board exists yet** (2026-12-23): the steps have run on the simulated board, where planted faults show that they can fail (`test_bringup.py`).

**To have ready:** the bench supply (12 V, 3 A) and, for the last steps, the 12 V, 20 A supply that the unit is for, a meter, a 10 ohm 50 W resistor on a 5.5 x 2.1 mm barrel plug, a 10 ohm 10 W resistor on a USB-A plug and on a USB-C plug, one plug of each kind with its wires joined, two USB 2.0 flash drives, a Pico.

**Start:** `python3 bringup/run.py /dev/serial/by-id/usb-Gallicchio_BenchPower*`. It says one thing to do at a time, and writes what it measured. The first two steps need no USB cable: `python3 bringup/run.py --cold`.

## Steps it carries out

1. **Cold, with a meter** (`cold`, with a meter)
   - *Connect:* Nothing connected at all. A meter on ohms.
   - *Why that number:* A solder bridge on a rail is found here for nothing, and with power for the price of a board.
2. **First power** (`first_power`, with a meter)
   - *Connect:* The bench supply on the XT60: 12.0 V, limited to 1.5 A (it fills the board with 0.2 A for a quarter of a second, then the converters start; a much lower limit makes it start over and over). No USB cable, nothing on any output.
   - *Why that number:* A blank controller, so only resistors hold the outputs off. Everything on 3.3 V takes 1.42 A at the very most with every port busy (docs/DESIGN_NUMBERS.md), 0.45 A of 12 V; with nothing running it must be less.
3. **Who it is, and its own rails** (`itself`)
   - *Connect:* The PC's USB cable; the firmware loaded (picotool, or the BOOT button held while RUN is pressed).
   - *Why that number:* *TST? asks every chip on both I2C buses for its address, both ADCs for their identity and the rails for their voltage.
4. **Everything off is off** (`all_off`)
   - *Connect:* The same.
   - *Why that number:* What the expanders' reset must give, and what a fuse leaks: under 0.1 V into the monitor's own resistance.
5. **Each outlet alone** (`each_alone`)
   - *Connect:* The same: nothing on any outlet.
   - *Why that number:* One outlet on, and only that one: a crossed enable, monitor or address shows as a voltage somewhere else.
6. **Each outlet with a load** (`each_loaded`)
   - *Connect:* The 10 ohm load, moved from outlet to outlet: every light is white where it is wanted next. No key to press.
   - *Why that number:* The current is the voltage over 10 ohm. With the limit set below it, the outlet must go off by itself, by its monitor and not by the firmware.
7. **A short circuit** (`short`)
   - *Connect:* A plug with its two wires joined: on USB1, USB5, OUT1 and OUT8 in turn.
   - *Why that number:* The electronic fuse opens in microseconds (it trips at twice its limit); the rail must not dip enough to disturb the neighbour.
8. **USB-C: which way round, and what is offered** (`usb_c`)
   - *Connect:* A USB-C cable with a board or a 5.1 k plug on USB5 to USB8, each way round.
   - *Why that number:* 5.1 k to ground on one CC wire, against the pull-ups of the offer: 0.41, 0.98 and 1.72 V at the board.
9. **A supply on a USB-C port, and its lock** (`supply_to_port`)
   - *Connect:* Nothing on USB5 to USB8, or on the supplies' jacks.
   - *Why that number:* Above 5.5 V the port refuses; unlocked it follows its supply; and off, it is locked again. In hardware, a comparator at 5.52 to 5.89 V.
10. **The voltage inputs** (`inputs`)
   - *Connect:* Eight jumper wires: SUP1's screw terminal to all sixteen inputs of the header, its ground to the header's ground.
   - *Why that number:* The board measures its own supply, which its monitor also measures: 1 M over 39.2 k and the ADC's 330 k, 4 % before calibration.
11. **The button** (`button`)
   - *Connect:* A finger on the red button.
   - *Why that number:* One wire resets every expander: everything goes off with no firmware in the way, and the firmware says so.

## Steps for a person

| Step | Connect | Must be | Rests on |
|---|---|---|---|
| **Every USB port at 480 Mbit/s** | A USB 2.0 flash drive, moved from port to port, each USB-C port both ways round. `bringup/usb_walk.py` watches Linux and says which port it saw. Then two drives at once, one in USB 1 and one in USB 5, each read whole while the other is. | The drive appears at the hub port it is in, at 480 Mbit/s, and 64 MB read back without an error, alone and beside the other. With `:PORT:SWAP` on it must not appear. | The isolator, two hubs, the data switch and the pairs between them (`tools/check_board.py` says how long). A port that only comes up at 12 Mbit/s is a fault of the pair. |
| **The probes** | `:PROBe:BOOT 1`, load `firmware/build-probe/debugprobe.uf2` (`python3 firmware/build.py --probe`; not the file Raspberry Pi offers, which is for an RP2040), then a Pico on the SWD and UART sockets. | openocd reads the Pico's ID; text goes both ways. | Raspberry Pi's own firmware and pinout. |
| **The 5 V rail under a step** | 2.5 ohm (10 W) on USB1, a scope on the 5 V of USB2, AC coupled. `:PORT:LIMit 1,2`, then `:PORT 1 ON` and `:PORT 1 OFF` ten times. | Less than 0.1 V down and up, and at most one ring after it. | The converter has 550 uF behind its shunt and its data sheet's table ends at 220. If it rings on, take C243 or C244 out. |
| **20 V on every pin a board could put it on** | SUP2 at 20 V, 50 mA, through a lead, onto USB1's 5 V, USB5's CC wires and OUT1, one after another; then USB1's own 5 V onto its D+ and D-, as a bent plug does it. **Not 20 V on D+ or D-:** that is the data switch's absolute maximum. Then steps `itself` and `each_alone` again. | Nothing changes, and the PC's port never drops. | PLAN.md section 4, line by line. The last step: it may cost the board. |
| **The 3.3 V rail** | Nothing on Qwiic 1. `:QWIic:POWer 1,ON`, and a wire from its 3.3 V (the red wire of a Qwiic cable) to voltage input 1, calibrated. `:MEASure:INput? 1`. | 3.23 to 3.43 V. | `*TST?` measures this rail with the controller's ADC, whose reference it is: it would say 3.3 V of any. The voltage inputs' converter has a reference of its own. |
| **The lock itself** | `:SUPPly:VOLTage 1,5; :SUPPly:CURRent 1,1; :SUPPly 1 ON; :PORT:SOURce 5,SUPPly; :PORT 5 ON`, a meter on USB5's 5 V. SUP2 at 5 V, 0.1 A through a lead onto SUP1's screw terminal; raise it to 7 V, then to 20 (its ceiling first). | USB5 goes off between 5.5 and 5.9 V and stays off up to 20. Then steps `supply_to_port` and `each_alone` again. | The firmware refuses before the comparator is ever asked, so only this tries it. At 20 V its pin stands at 4.2 V: under the 6.5 V it survives, over the 1.5 V its table is written for. |
| **A live board on a unit that is off** | The XT60 and the USB cable out. 3.3 V (a Pico's) through 1 k and a meter onto pins 1 and 3 of each debug socket, then onto SDA and SCL of both Qwiic sockets. | Under 0.5 mA at each, and the unit's 3.3 V rail stays under 0.3 V. | The clamps on these sockets have their supply pin open, so that nothing leads from a board's pins to the unit's rail. |
| **The barrier** | The bench supply's 32 V between the PC's shell and the unit's ground, through 1 M and a meter. | Under 1 uA; and USB keeps working with the bench's ground 32 V up. | ADuM3165, 3.75 kV; 5.05 mm of gap. Nobody claims more than was measured. |
| **The supplies' heat** | SUP2 at 20 V into 20 ohm, then 10, then 6.7 (3 A, 60 W), a quarter of an hour each, no fan, a thermal camera on U3200; the same with SUP3 as well. `:MEASure:TEMPerature?` beside it. | The chip under 110 C at every step. Write down the chip's and the second thermistor's readings, and set the 65 of `hot_limit` in `firmware/src/outlet.c` to what the thermistor reads with the chip at 110. | The thermistor TH501 is 12.5 mm from both chips. A reviewer's model of the board has it at a fifth to two fifths of the chip's rise at 22 mm; the chip shuts itself down at 175 C, which is no way to run it. |
| **An hour of everything** | OUT1 and OUT2 at 3 A, SUP1 and SUP2 at 12 V and 4 A, USB1 to USB4 at 1.5 A, a fan off. | No part over 95 C by a thermal camera, no trip, the 5 V rail over 4.9 V. | 4.5 W in a supply at 60 W and 1.8 W in the 5 V converter at 8 A, estimates. |
