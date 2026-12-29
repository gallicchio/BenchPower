# BenchPower

**An isolated USB hub and power unit for bringing up circuit boards with nobody in the room.** One USB cable goes to the PC, one 12 V supply feeds
the bench side, and software does what a hand does today: it plugs and unplugs each board, limits its current, raises its supply gently, presses its buttons,
and measures all of it.

![BenchPower seen from its USB side: eight USB ports in front, four supplies on the right, eight 12 V jacks and the yellow 12 V input behind, debug sockets on the left](docs/images/render_hero.webp)

> **Rev A is designed, simulated and submitted to JLCPCB (2026-12-28), but not paid for: it waits for a financial approval. No board exists yet, and nothing here has been measured.** The pictures are renders of
> the real design files.

## Why

A new board needs a person beside it. Somebody pulls the USB cable to restart it, turns up a supply while watching the current, and holds a button at the
right moment. The hub on our bench can "switch off" a port, but its 5 V stays on. So work that a script or a coding agent could do at night waits for a hand in
the morning.

BenchPower is that hand. A program can power-cycle a hung board, try a new one at 3.3 V and 250 mA before trusting it with more, and read what it draws
while its firmware boots. When the program makes a mistake, a limit in hardware switches the output off within milliseconds.

It is one of two boards of a bench that runs itself. The other is [BenchRF](https://github.com/gallicchio/BenchRF), an RF switch matrix.

## What it has

![The top of the board with every group of connectors named](docs/images/connectors.webp)

- **8 USB ports, 4 USB-A and 4 USB-C.** Each is switched, limited and measured by itself. Its data can be cut while the power stays on, or have D+ and D−
  exchanged for a board that has them the wrong way round. A USB-C port's CC wires are set and read.
- **4 programmable supplies,** each with a voltage, a current limit and a ramp, on a barrel jack (5.5 × 2.1 mm, centre positive) and a pluggable screw terminal. A supply can feed a USB-C port instead
  of the 5 V. **Unlocked by a command, such a port gives up to 20 V;** the print beside it says "5V 3A / SUP1 20V".
- **8 switched 12 V outputs,** each with its own limit and meter, on the same kind of jack. They pass on the 12 V supply's own voltage; nothing regulates it.
- **16 voltage inputs and 8 floating contacts,** to read a board's rails and press its buttons.
- **2 debug probes** (SWD and UART, on Raspberry Pi's 3-pin debug sockets) **and 2 Qwiic buses,** all at 3.3 V.
- **A light beside each of the 20 outputs:** green for on, red for "it switched itself off", yellow for off but still live, blue for a supply that holds its current, blinking white when you ask which
  one is USB 6.
- **An ALL OFF button,** which works without the firmware.

## How it works

![Block diagram: the PC's USB cable passes an isolator to four hubs, which serve eight ports, two debug probes and the controller; a 12 V supply feeds a 5 V converter, four programmable supplies and eight outputs](docs/images/blocks.svg)

- **The limits are hardware.** Each output has a power monitor that compares every reading with the limit and pulls the output's enable low, whether the firmware
  runs or not. Behind it stands a second limit: an electronic fuse at the USB ports and 12 V outputs, the converter's own at the supplies.
- **Everything is off until software says otherwise,** also with a blank controller: every enable has a resistor to ground.
- **Outputs hold when the PC goes away or the controller restarts,** so a crash does not power-cycle an experiment. A command chooses "drop" instead.
- **No output is promised twice.** Each one that is on counts with its limit against what the 12 V supply can give, and one too many is refused.
- **The PC's ground is not joined to the bench's.** Only the isolator chip bridges the gap.

It appears as a serial port and speaks like an instrument. These lines run as a test in every build:

```
:SUPPly:VOLTage 1,3.3           # a new board first gets 3.3 V ...
:SUPPly:CURRent 1,0.25          # ... and never more than 250 mA
:SUPPly 1 ON
:MEASure? SUP1                  → ...,...,...    # volts, amperes, watts
:PORT:LIMit 3,0.9               # USB 3 switches itself off above 0.9 A
:PORT 3 ON
:PORT:CYCLe 3,800               # pulled out for 800 ms, and in again
:CONTact:PULSe 4,150            # presses the board's button for 150 ms
:OFF                            # everything
```

All commands are in [`docs/COMMANDS.md`](docs/COMMANDS.md).

## The numbers

"Simulated" is computed from the board as laid out, by the script named. "Measured" is empty until the first board is on the bench.

| | designed for | simulated | measured |
|---|---|---|---|
| **USB data** | 480 Mbit/s on all ports | eyes clear the standard's template by 33 mV or more at the eight ports and 7 mV at the PC's plug; with every capacitance at its limit, three ports come up to 4 mV inside it ([`sim/field/`](sim/field/)) | |
| **USB power** | 5.1 V, 8 A in all; 1.5 A a USB-A port (a command can allow 2 A, as printed there), 3 A a USB-C port | 60 mV lost in the copper with five ports at 2 A, which is 10 A, more than the firmware allows ([`docs/COPPER.md`](docs/COPPER.md)) | |
| **Programmable supplies** | 0.8 to 20 V; 5 A from 1.1 V up; 60 W each | phase margin 62° or more alone, 51° with 2200 µF on the output, 28° with 10 mF ([`sim/spice/loops.py`](sim/spice/loops.py)) | |
| **12 V outputs** | 3 A each, 8 A in all | 56 mV lost along the 12 V bus at 20 A ([`docs/COPPER.md`](docs/COPPER.md)) | |
| **An overload is off within** | 4.4 ms just over the limit, 2.8 ms at four times it (a tenth more with the slowest chip) | a dead short: the fuses' inputs stay under 26 V of the 28 they bear ([`sim/spice/short.py`](sim/spice/short.py)) | |
| **Heat,** no fan, room at 25 °C | chips under 150 °C | 110 °C at the hottest, with three supplies at 60 W and 5 V at 8 A, more than the firmware allows at once; in a room of 40 °C 123 °C, and the thermistors come within 2 °C of switching everything off ([`sim/thermal.py`](sim/thermal.py)) | |
| **Voltage inputs** | ±35 V into 1 MΩ; survive −44 to +60 V | | |
| **Contacts** | 60 V, 0.8 A, floating (0.45 A at 85 °C) | | |
| **Isolation** | a 5 mm gap; **60 V is all we claim until it is tested** | | |
| **Input** | 12 V, 20 A, XT60 | plugged in live, 35.6 V at the worst across a switch that bears 40 ([`sim/spice/input.py`](sim/spice/input.py)) | |
| **Board** | 200 × 150 mm, six layers, 1080 parts, all on top; five M3 holes, no enclosure yet | | |
| **Cost** | about $980 delivered for 5 boards, 2 of them assembled by JLCPCB ($607 on its quote of 2026-12-28; duty and tax as charged, shipping estimated) | | |

Where each value on the board comes from: [`docs/DESIGN_NUMBERS.md`](docs/DESIGN_NUMBERS.md).

## A closer look

![The front edge: USB-A ports with white tongues, then USB-C ports, each with the same small circuit behind it](docs/images/render_usb.webp)

**The USB edge.** Behind every connector sits the same block: fuse, monitor, data switch, light. A repeated block is laid out once and copied.

<a href="docs/BenchPower_schematic.pdf"><img src="docs/images/schematic_port.png" alt="The circuit of USB port 5: two electronic fuses, a power monitor, a data switch and the USB-C socket"></a>

**The circuit of USB port 5.** Two electronic fuses choose between 5 V and a programmable supply. The second one's over-voltage lock-out is the interlock
that keeps 20 V from a 5 V board until a command unlocks it. The whole schematic is [a PDF of 10 pages](docs/BenchPower_schematic.pdf).

![Temperatures on the board: the right half is warm, the 5 V converter hottest at 110 degrees, three supplies near 100](docs/images/heat.webp)

**Where the heat goes.** Three supplies at 60 W and the 5 V converter at 8 A, still air, room at 25 °C. That is a bound: the firmware counts it as 248 W and allows 228. The model solves all six copper layers in cells of 0.5 mm, and gives
Texas Instruments' own figure for the converter's evaluation board (29 K/W against 30). Labels are the chips' insides, colour is the board's surface.

![Three eye diagrams of the USB signal around the standard's keep-out area](docs/images/usb_eyes.png)

**The USB signal, 480 Mbit/s.** Each link's copper was solved as a field problem in three dimensions, then driven with the chips' capacitances. The right-hand picture is the
worst port with every part at its limit at once: it comes 4 mV inside the template. A board's own receiver asks for half that height.

| the power side: 12 V in, eight 12 V outputs, four supplies | the underside: a short manual, printed on it |
|---|---|
| ![The power side: the XT60 input, eight barrel jacks, and the supplies' terminals and jacks](docs/images/render_power.webp) | ![The underside, with the unit's instructions in white print and a QR code](docs/images/render_bottom.webp) |

The pictures are drawn in Blender from the KiCad files: the real copper, mask and print, and KiCad's models of the parts. The XT60, the green terminals, the barrel
jacks, the lights and some chips had no model, so their bodies are built after their data sheets' drawings. `python3 tools/readme_figures.py` draws every figure here again.

## How it was checked before the first order

- **The firmware runs on two simulated boards.** 272 tests use a model of every chip on the buses, wired by the schematic's netlist. Another 280 run the compiled binary
  on an emulated RP2354A. Then wires are cut and parts left out one at a time, 1576 in all: each is noticed, or is listed with the reason why it does no harm.
- **The chip behind every limit was tried for real,** an INA226 on an AMD ZCU102 board, with this firmware's own driver: [24 points](firmware/test/real_ina226/README.md). It corrected our model once,
  where the data sheet contradicts itself. The firmware did not have to change.
- **The bring-up is rehearsed.** Of the [15 steps for the first board](bringup/BRINGUP.md), the 12 that need no hand-held meter run on the simulated one at every build.
- **Every check has a planted fault** that shows it can fail.
- **Four AI models reviewed it:** Claude Opus 5.6, GPT-6.3 Astra, Kimi K3.1 Pro and Claude Fable 5.2. Each finding and what was done about it is in
  [`design_reviews/`](design_reviews/README.md). No person has reviewed it yet; you would be welcome.

## Where things are

| | |
|---|---|
| [`docs/`](docs/) | The commands, the numbers, what each data sheet settled |
| `gen/`, `hardware/` | The Python that writes the KiCad files, and the files. `python3 build.py` makes and checks everything, the order files too |
| [`firmware/`](firmware/README.md) | The controller's firmware and its simulated boards |
| [`sim/`](sim/README.md) | Copper, heat, USB, converters, shorts: what was computed, and how |
| [`bringup/`](bringup/BRINGUP.md) | The first tests on the bench |
| [`design_reviews/`](design_reviews/README.md) | The brief for a reviewer, the reviews, the answers |
| [`PLAN.md`](PLAN.md), [`HANDOFF.md`](HANDOFF.md), [`AGENTS.md`](AGENTS.md) | What was decided and why; where the work stands; notes for coding agents |

The lessons that Jason's boards share are in [ai-pcb-design](https://github.com/gallicchio/ai-pcb-design).

## Credit and licence

Designed by Jason Gallicchio and Claude (Anthropic). Every prompt and response is in [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md).
Hardware under CERN-OHL-P-2.0, software under MIT: see [`LICENSE`](LICENSE).

Questions, ideas or collaboration: Jason Gallicchio, jason@hmc.edu
