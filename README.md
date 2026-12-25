# BenchPower

**An isolated USB hub and power unit for bringing up circuit boards with nobody in the room.** One USB cable goes to the bench PC, one 12 V supply
feeds everything, and software does what a hand does today: it plugs and unplugs each board, limits its power, ramps a supply gently, and measures all of it.

<a href="docs/images/board_iso.png"><img src="docs/images/board_iso.png" alt="3D render of BenchPower: eight barrel jacks and the yellow 12 V input along the back, four supplies with barrel jacks and green screw terminals on the right, eight USB ports along the front, debug sockets and the PC's USB-C on the left"></a>

| top | bottom |
|---|---|
| <a href="docs/images/board_top.png"><img src="docs/images/board_top.png" alt="Render of the top"></a> | <a href="docs/images/board_bottom.png"><img src="docs/images/board_bottom.png" alt="Render of the bottom, with the pin tables printed on it"></a> |

**Rev A is designed, routed and checked, and has not been ordered (2026-12-23).** The pictures are KiCad's; no board exists. Every figure below is
computed or from a data sheet, and the firmware has run on a simulated board only. Click a picture for its full size.

## What it does

- **8 USB ports** (4 USB-A, 4 USB-C) on a hub. Each is switched, current-limited and measured; its data can be cut, or have D+ and D- exchanged; a
  USB-C port's CC wires are set and read. **A USB-C port gives 5 V, and up to 20 V when you connect it to a supply and unlock it:** the print beside it says only "3A or SUP1".
- **4 programmable supplies** with a set voltage and current limit, on barrel jacks and screw terminals. Each can feed a USB-C port instead, to ramp a board up gently.
- **8 switched 12 V outputs,** each with a limit and a monitor.
- **16 voltage inputs and 8 floating contacts,** for reading a board and pressing its buttons.
- **2 debug probes and 2 Qwiic buses** on sockets of published standards: Raspberry Pi's 3-pin debug connector (SWD and UART) and Qwiic. All at 3.3 V.
- **Galvanic isolation** between the PC and everything else.
- **Every output is off until software says otherwise,** also with a blank controller, and holds when the PC goes away.
- **It speaks like an instrument:** text commands over a USB serial port ([`docs/COMMANDS.md`](docs/COMMANDS.md)).

| | designed for | measured |
|---|---|---|
| USB ports | 480 Mbit/s; 5.1 V, 1.5 A on USB-A (limits up to 2 A; the socket is rated 1.5) and 3 A on USB-C, 8 A in all | |
| Programmable supplies | 0.8 to 20 V, 5 A from 1.1 V up, 60 W each | |
| 12 V outputs | 3 A each, 8 A in all | |
| Voltage inputs | +-35 V, 1 Mohm; they survive -44 to +60 V | |
| Contacts | 60 V, 0.8 A, floating (0.45 A at 85 C) | |
| Isolation | one ADuM3165 across a gap of 5 mm; **we claim 60 V until it is tested** | |
| Input | 12 V, 20 A, XT60 | |
| Size | 200 x 150 mm, six layers, 1080 parts, all on the top | |
| Cost | about $1,035 for 5 boards with 2 assembled by JLCPCB, landed (estimate) | |

It is one of two boards of a "self-driving bench"; the other is [BenchRF](https://github.com/gallicchio/BenchRF), an RF switch matrix.

## Schematic

**[The whole schematic, a PDF of 10 pages](docs/BenchPower_schematic.pdf).** Page 1 is the block diagram: every box is a page. Below, USB port 5: two
electronic fuses choose 5 V or a programmable supply, a monitor measures and trips them, and a switch cuts or exchanges the data pair.

<a href="docs/BenchPower_schematic.pdf"><img src="docs/images/schematic_port.png" alt="The circuit of USB port 5: two TPS259474L fuses, an INA226 monitor, a TS5USBC402 data switch and the USB-C jack with its CC resistors"></a>

## Where things are

| | |
|---|---|
| [`PLAN.md`](PLAN.md) | What was asked for, how it is built, where it stands, the risks |
| [`docs/COMMANDS.md`](docs/COMMANDS.md) | Every command, with examples that are run as tests |
| [`docs/`](docs/) | The numbers, the data sheets and what each settled, the evidence behind the plan |
| `gen/`, `hardware/` | The scripts that write the KiCad files, and the files. `build.py` makes and checks everything |
| [`firmware/`](firmware/README.md), [`bringup/`](bringup/BRINGUP.md) | The controller's firmware with its simulated board; the first tests on the bench |
| [`design_reviews/`](design_reviews/README.md) | The brief for a reviewer, the reviews, and what was done about each finding |
| [`HANDOFF.md`](HANDOFF.md), [`AGENTS.md`](AGENTS.md) | Where the work stands; notes for coding agents |
| [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md) | Every prompt and response of the design conversation |

## Licence

CERN-OHL-P-2.0 for the hardware, MIT for the software. See [`LICENSE`](LICENSE).
