# BenchPower: the commands

Over USB, as a serial port (any baud rate), and on the debug UART ("The same commands without USB", below). A line ends with a newline and is at most 511 characters. **Every example here is run by a test** (`firmware/test/test_docs.py`) on the simulated board: `→` is the reply, `✗` the error that is queued, `...` something that varies, `#` a remark. Each section starts from `*RST`.

- **Only queries (`?`) answer.** A command that fails, and a query that fails, says nothing: ask `:SYSTem:ERRor?`. A command that is refused changes nothing. One that a silent chip breaks off half way (-240, 101) leaves off what it was about, or everything.
- Capitals are the short form: `:SUPP:VOLT`, `:SUPPly:VOLTage` and `supply:volt` are the same. The first colon may be left out.
- Parameters are separated by commas, blanks or both. Units may be written: `3.3V`, `500mA`.
- Several commands in one line are separated by `;`, each written in full. Their answers come in one line. What follows one that fails is not done.
- **A `CYCLe` or `PULSe` waits,** up to a minute, and so does what is sent after it, an `:OFF` too. The red button waits for nothing.
- **When everything goes off unasked** (the button, the PC gone, heat, a chip that fails), **nothing is switched on again until you name that stop:** see "Everything off". Lines sent before it fail with 102.
- **Names:** `USB1` to `USB8` (1 to 4 are USB-A, 5 to 8 USB-C), `OUT1` to `OUT8` (12 V), `SUP1` to `SUP4`; to measure only, `RAIL5` and `INPUT`.

The line's form, the error queue and `*IDN?` are the same on BenchRF.

## USB ports: plugging and unplugging

```
:PORT 3 ON                      # 5 V, and 20 ms later D+ and D-: as a plug does it
:PORT? 3                        → ON
:PORT 3 OFF                     # data first, then 5 V
:PORT 3 ON; :PORT:CYCLe 3,800   # out for 800 ms, and in again (with nothing else to empty it, a port takes about 200 ms to fall under 0.8 V)
:PORT?                          → OFF,OFF,ON,OFF,OFF,OFF,OFF,OFF
:PORT:LIMit 3,0.9               # A, 0.02 to 2 (USB5 to USB8: 3.3). 0.5 after *RST
:PORT:LIMit? 3                  → 0.900
```

**A USB-C port gives 5 V, or what its supply gives, up to 20 V:** it is locked to 5 V until you name the supply and unlock it (`:PORT:SOURce`, `:PORT:UNLock`, below). The front of the unit prints "5V 3A / SUP1 20V" there.

**The limit is hardware.** Each outlet's monitor compares every reading with it and pulls the outlet's own enable low, whether the firmware runs or not. The outlet stays off until it is switched on again.

- **How long an overload lasts:** a reading of a port or a 12 V output is the mean of 2.1 ms. Four times the limit is off after 2.8 ms at the most, a current just over it after 4.4 (a tenth more with the slowest monitor its data sheet allows). In a short the outlet's electronic fuse has the current down to its own limit within a microsecond (about 2.3 A at USB-A, 3.9 at USB-C, 4.0 at a 12 V output), and that is all that flows until the monitor switches off.
- **How high a limit goes:** 2 A at a USB-A port, 3.3 at USB-C, 3.5 at a 12 V output, 5 at a supply: a little over what each is made for, so that its full current passes. The USB-A socket is made for 1.5 A by its data sheet, though the board prints 2 A beside it: for hours stay at 1.5.
- **A board may charge its capacitors when it starts.** Above its limit an outlet lets a charge pass: the limit times 2.1 ms, less what the board draws beside it. At 3 A that is 6.3 mC, or 1200 uF at 5 V and 520 uF at 12 V; at the 0.5 A after `*RST` 1 mC, or 200 uF at 5 V. The current itself may stay over 3.4 A at a USB-C port, 2 A at USB-A or 3.5 A at a 12 V output for 1 ms, and twice that not at all, or the fuse opens. A board that needs more gets a higher limit, or a slower start.
- **Bare capacitors** (no switch or resistor before them) are not pushed onto an outlet that is on: plug in, then switch on, and they fill at 0.43 V/ms.
Two more monitors do the same for the whole board (input over 21 A, 5 V rail over 10 A: everything off). The firmware looks round all 22 of them, whether each still holds its limit: an outlet whose monitor has lost it goes off, and nothing is switched on while a shared one does not answer.

Power without data, or data exchanged (a board whose D+ and D- are swapped):

```
:PORT:DATA 2,OFF
:PORT 2 ON                      # charges, but does not appear at the PC
:PORT:DATA 2,ON                 # now it does
:PORT:SWAP 2,ON                 # disconnected, exchanged, connected
:PORT:SWAP? 2                   → ON
:PORT:LEVels? 2                 → ...,...       # volts on D+ and D-, up to 3.3; on USB5 to USB8 also on CC A and CC B
```

## USB-C ports: what they offer, and other voltages

```
:PORT:CC 5,1.5                  # what the port says it can give: OFF, 0.5, 1.5 or 3 A. 0.5 after *RST
:PORT 5 ON
:PORT:ATTached? 5               → NONE          # A, B: a board is there, and which way round its plug is. BOTH. A cable's own marker is no board
:PORT:CC 5,3,A                  # on one wire only
:PORT:CC? 5                     → 3.0,A
:PORT 5 OFF
```

**The offer is only what the port says.** What it lets through is its limit, 0.5 A after `*RST`: a board that is to take 3 A needs `:PORT:LIMit 5,3` as well as `:PORT:CC 5,3`.

A USB-C port can take its power from a programmable supply: 5 from 1, 6 from 2, 7 from 3, 8 from 4. A port gives its 5 V when it is told to, whether a board is attached or not: this is a bench, not a charger. **Above 5.25 V it is locked**, by a comparator in its fuse (5.5 to 5.9 V) and not only here. `UNLock` opens that, until the port goes off or its board is pulled out (`UNPLUGGED`; only a board whose CC resistor was seen can be missed):

```
:SUPPly:VOLTage 1,5.0; :SUPPly:CURRent 1,2; :SUPPly 1 ON
:PORT:SOURce 5,SUPPly
:PORT 5 ON
:PORT 5 OFF
:SUPPly 1 OFF; :SUPPly:CEILing 1,9; :SUPPly:VOLTage 1,9; :SUPPly 1 ON
:PORT 5 ON                      ✗ 104
:PORT:UNLock 5,ON
:PORT 5 ON
:MEASure:VOLTage? USB5          → ...           # rising: 9 V after 20 ms
:SUPPly 1 OFF                   # takes the port off first
:PORT? 5                        → OFF
```

**`OFF` answers when the jack is safe:** under 5.5 V on a USB-C port, under 1 V on a supply. If something else holds it up, that is error -221, and the outlet's light is yellow. A locked port does not switch on over such a voltage.

The lock's comparator tests itself, with nothing plugged in: the port's own supply rises from 5.25 V until the jack no longer follows.

```
:PORT:LOCK:TEST? 5              → 5...          # V where it opened: 5.5 to 5.9. An error if it did not by 6.4
```

## 12 V outputs

```
:OUTPut 1 ON
:OUTPut:LIMit 1,2.5             # A, 0.02 to 3.5. 1 after *RST
:OUTPut? 1                      → ON
:OUTPut:CYCLe 1,300             # ms
:OUTPut 1 OFF
```

## Programmable supplies

```
:SUPPly 2 ON                    ✗ -221          # a voltage first
:SUPPly:VOLTage 2,3.3           # 0.8 to 20 V
:SUPPly:CURRent 2,0.25          # A, 0.05 to 5, in steps of 0.05, rounded down: it holds the current there and lets the voltage fall
:SUPPly 2 ON
:SUPPly:MODE? 2                 → VOLTAGE       # CURRENT: at its limit. RAMP, OFF
:SUPPly:VOLTage 2,12            ✗ -222          # above its ceiling
:SUPPly 2 OFF
:SUPPly:CEILing 2,12            # the most this supply may ever be told, 5.3 after *RST. Only while it is off
:SUPPly:VOLTage 2,12
:SUPPly:RAMP 2,10               # V a second. 0: at once
:SUPPly:CURRent 2,1
:SUPPly 2 ON
:SUPPly:VOLTage? 2              → 12.000
:SUPPly:CYCLe 2,300             # ms off, and on again
```

**The ceiling is there so that a wrong number cannot reach a 3.3 V board.** It also chooses the step: 5 mV up to 5.3 V, 10 mV to 10.6, 15 mV to 15.9, 20 mV to 20. If the converter fails to hold the current, its monitor switches it off at 1.2 times the limit and 50 mA.

- **The current limit is coarse when it is small.** The converter's own comparison is good to 2 mV on its 10 mohm shunt at 3 A and at 5 A, which is 0.2 A, and its data sheet promises nothing below that or under 2 V at the output. A supply set to 0.25 A may hold 0.1 A or 0.4 A, or be switched off by its monitor (below), which measures to a milliampere. Nothing is measured yet (rev A).
- **5 A from 1.1 V up.** At 0.8 V the converter's own limit is 5.0 A by its data sheet's equation, 4.0 A at the least (estimate from its table).
- **The voltage is held before a 10 mohm shunt:** at 5 A the jack is 50 mV lower. `:MEASure:VOLTage?` reads the jack.
- **`OFF` empties it:** the converter pulls its 250 uF under 1 V in 50 ms (at most 125) before the command answers. After the button, or if the chip has died, a resistor does it: 3.5 s from 20 V. Lowering the voltage of a supply that is on waits for the load and that resistor.
- **Not onto a live wire:** if 0.5 V more than its own voltage already stands on the jack, `ON` fails with -221.
- **Every setting is read back** from the converter, and all of them again at every round. One that cannot be confirmed switches the supply off (`LOST`): it might stand at either value.
- **A port or an output is switched on before its load, not onto it.** A fuse lets its output rise at 0.43 V/ms and bears the difference meanwhile. Capacitors are fine (1000 uF at 12 V); amperes of plain resistance or an electronic load set beforehand are not: by the fuse's data sheet, 20 V onto 6.7 ohm overheats it within the 47 ms of the rise, and it goes off (`FUSE`); 12 V onto 4 ohm is at the edge. So a port that is to carry more than about 9 V at amperes is switched on with its supply low, and the supply is raised afterwards.
- **While it feeds a port:** 2.8 V or more (the port's fuse needs that), and 5.25 V at the most unless the port is unlocked. The lock's comparator opens between 5.5 and 5.9 V and closes again only under 5.0 to 5.4 V: a locked port that it has opened (`FUSE`) comes back when its supply has been under 5.0 V. Whether it remembers a higher voltage while the port is off, its data sheet does not say: if a port trips at once (`FUSE`, 0 V) on 5.1 to 5.25 V after its supply stood higher, take the supply under 5.0 V, switch the port on, and go up again.

## Measuring

```
:MEASure? INPUT                 → 12...,...,...    # V, A, W
:MEASure:VOLTage? USB1          → ...
:MEASure:CURRent? OUT3          → ...
:MEASure:POWer? SUP2            → ...
:MEASure:PEAK? USB1             → ...           # the largest reading since this was last asked, or since it was switched on: a mean of 2.1 ms at ports and outputs, 0.3 at supplies
:MEASure:ALL?                   → USB1,...      # name, V, A of all twenty-two
:MEASure:INput? 3               → ...           # a voltage input: V, the mean of 10 readings (10 ms)
:MEASure:INput? 3,200           → ...           # of 200
:MEASure:INput?                 → ...           # all sixteen, taken together
:MEASure:TEMPerature?           → 35.0,35.0,35.0,25.0    # C: the 5 V converter, the supplies, the input, the air
```

**Each monitor also measures its own outlet's bleeder,** 4.7 k to ground behind the shunt: 1.1 mA at 5 V, 2.6 mA at 12 V, 4.3 mA at 20 V, with nothing plugged in. Take V / 4700 off a small current.

**Calibrate the voltage inputs once** (their divider's resistors and the ADC's own 330 k are off by up to 4 %): a wire to ground, then a known voltage of 1 V or more, for each input; then keep it.

```
:CALibrate:CLEar
:CALibrate:INput 3,0
:CALibrate:SAVE
```

## What the input can promise

```
:BUDGet?                        → 7.0,228.0     # W: what is promised, and the most
:OUTPut:LIMit 1,3; :OUTPut 1 ON; :OUTPut:LIMit 2,3; :OUTPut 2 ON
:OUTPut:LIMit 3,3
:OUTPut 3 ON                    ✗ 103           # 9 A of 8
:OUTPut:LIMit 3,2; :OUTPut 3 ON
:BUDGet?                        → 103.0,228.0
:BUDGet:LIMit 120               # for a smaller 12 V supply than 20 A
:SUPPly:VOLTage 1,5; :SUPPly:CURRent 1,5
:SUPPly 1 ON                    ✗ 103
```

Every outlet that is on counts with its *limit*, not with what it draws: no board can then take another's power. The 5 V limits may add up to 8 A, the 12 V limits to 8 A, a supply to 60 W. A supply on its way down counts with the voltage it still has.

## Contacts, probes, Qwiic

```
:CONTact 4 CLOSE                # a floating contact, 60 V and 0.8 A at the most (0.45 A where the board is at 85 C)
:CONTact? 4                     → CLOSED
:CONTact 4 OPEN
:CONTact:PULSe 4,150            # presses a button for 150 ms
:QWIic:POWer 1,ON               # 3.3 V on its red wire: only if the board there does not power it
:QWIic:SCAN? 1                  → 0x44
:QWIic:WRITe 1,0x44,0x10,0x2c   # address, then the bytes
:QWIic:READ? 1,0x44,2           → 0x2c,0x2d
:QWIic:READ? 1,0x44,1,0x07      → 0x07          # writes 0x07, then reads 1 byte
:PROBe:RESet 1                  # a debug probe starts again
:PROBe:BOOT 2                   # and into its USB bootloader, to be given its firmware
:HUB:RESet A                    # the hub of USB1 to USB4; C: of USB5 to USB8
:LIGHt:FIND USB6                # blinks white until the next one, or NONE
```

**The light with no name,** between RESET and VOLTS IN, is the unit's own: green, the PC is there; blue, it is not; yellow, errors wait to be read; red, everything went off and that stop still holds.

**A probe's three wires stay at 3.3 V,** behind 100 ohm, when the board they go to is switched off here: as with any debug probe, some 20 mA flow into that board's pins unless they bear it. Unplug the probe's cable from a board that will be off for long.

**`:HUB:RESet` takes the hub's four ports off the data lines for 2 ms,** because the hub reads them as it wakes.

## Everything off, and what goes off by itself

```
:PORT 1 ON; :OUTPut 1 ON
:OFF                            # as the red button: one wire to every switch
:PORT?                          → OFF,OFF,OFF,OFF,OFF,OFF,OFF,OFF
```

An `:OFF` that you sent holds nothing. A stop that you did not send holds, through `*RST` too, until you name it by its number. No line that was sent before it can know that number:

```
:STOP?                          → 0,NONE        # how many since power-up, and why the last one still holds: 3,BUTTON
:STOP:CLEar 0                   # with the number that :STOP? gave
```

When something goes off by itself, `:PORT?`, `:OUTPut?` and `:SUPPly?` say `TRIPPED` and why, and an error is queued (101, or 102 for all):

| | |
|---|---|
| `LIMIT` | over its limit |
| `FUSE` | its electronic fuse opened: a short circuit faster than the monitor, or no supply behind it |
| `BUTTON` | the all-off button |
| `INPUT`, `RAIL5` | the whole unit over 21 A, or the 5 V rail over 10 A: everything goes off, in hardware |
| `HOT` | the 5 V converter's thermistor over 90 C, the supplies' over 85 or the input's over 95: everything, contacts and Qwiic too, and nothing goes on until it is 10 C cooler. A thermistor that is broken counts as hot for what it watches. With all that the budget allows, in a room of 40 C, a model of the board stays under all three ([`sim/thermal.py`](../sim/thermal.py)); a fan can run from `OUT8` |
| `HOST` | the PC went away, with `:HOST:LOST DROP`; or nobody sent a line for as long as `:HOST:WATCH` allows |
| `UNPLUGGED` | a USB-C port was unlocked and its board was pulled out |
| `LOST` | a chip stopped answering, or an outlet could not be read back whole after a restart. If it is one that holds an output, or an "off" that does not reach it, everything goes off by the hardware wire |

```
:HOST:LOST DROP                 # when the PC's 5 V is gone for 5 s: everything off. Kept without power
:HOST:LOST?                     → DROP
:HOST:LOST HOLD                 # as delivered: the outputs stay as they are
:HOST:WATCH 30                  # 30 s without a line from anybody, and something on: everything off. 1 to 3600 s; kept without power
:HOST:WATCH?                    → 30
:HOST:WATCH 0                   # as delivered: no watch
```

**A PC that hangs or sleeps keeps its 5 V on the cable,** so `:HOST:LOST DROP` never acts on it. The watch does. A program that sends any line (`*OPC?`) more often than the watch's time keeps
the outputs; when it stops, they go off (`HOST`, error 102, and the stop holds).
- It counts from the end of the last line, from the PC or the debug UART. A `CYCLe` of a minute does not run it out.
- With nothing on (no outlet, no contact, no Qwiic power) it does nothing: a unit left alone has no stop to clear in the morning.
- It goes on after a restart of the controller, and counts from there.

**A restart of the controller changes no output.** The expanders keep them, and the firmware reads back what is on, with its limits, and says so (105). What it cannot read back goes off (`LOST`). It reads each converter twice and holds it against the voltage at the jack. The ceiling of a supply that is on is then the voltage it has, a USB-C port that was unlocked but off is locked, and the budget is the default. `*RST` switches everything off and sets the defaults.

## The same commands without USB

The three-pin socket marked `UART` beside the controller (J301: pin 1 into the board, pin 2 ground, pin 3 out of it, as Raspberry Pi's debug connector has them; 3.3 V, behind 4.7 k) takes the same lines
at **115200 baud, 8 bits, no parity, 1 stop bit**, and answers there. It is for a board whose USB does not come up (the isolator, the first hub), and for a second program beside the PC's.
The cable of a Raspberry Pi Debug Probe's `U` socket fits as it is. So does a cable from one of this board's own probes' `UART` sockets, and that way the PC stays isolated from the bench;
a USB adapter in J301 joins the PC's ground to the bench's.

```
*IDN?                           → Gallicchio,BenchPower,...,...
:SYSTem:ERRor?                  → 0,"No error"
```

- **Each side gets the answers to its own lines.** Everything else is one: the outlets, the stop, and the error queue, where `:SYSTem:ERRor?` from either side takes the oldest error away.
- **Nothing holds the sender back** as USB does. The board does a line at a time and keeps 255 characters meanwhile: while a `CYCLe` or a `PULSe` runs, wait for its line's answer (end the line with `*OPC?`)
  before sending more than that. Characters that are lost or damaged spoil their line: it is not done, and -360 says so.
- **A plug that goes in may look like a character.** A second later that is forgotten, with a -360; a line sent after that is taken whole.
- Nothing is echoed. An answer takes 87 us a character, and the other side waits meanwhile.

## The rest

```
*IDN?                           → Gallicchio,BenchPower,...,...
*TST?                           → 0             # how many things are wrong; which, in the error (-330). Switches nothing
:SYSTem:ERRor?                  → 0,"No error"
:SYSTem:ERRor:COUNt?            → 0
:SYSTem:VERSion?                → ...
*CLS                            # forgets the errors
*OPC?                           → 1
:LST?                           → ...           # every command
:PORTS?                         → 8
:OUTPUTS?; :SUPPLIES?           → 8;4
```

`:SYSTem:BOOTloader` restarts into the USB bootloader, for new firmware; so does `picotool reboot -f -u`, and so does the unit itself after three hangs in a row. The outputs hold,
and nothing watches the PC meanwhile; so with `:HOST:LOST DROP`, or with a watch, everything goes off before the bootloader starts.

| Error | |
|---|---|
| 101 | an outlet went off by itself |
| 102 | everything did, or a stop still holds |
| 103 | more than the input, a rail or a supply can promise |
| 104 | the interlock of a USB-C port |
| 105 | the controller started again under outputs that were on |
| -102 to -363 | SCPI's own: `-113` no such command, `-222` out of range, `-221` not now, `-240` a chip does not answer, `-360` characters lost on the debug UART |
