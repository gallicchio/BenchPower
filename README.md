# BenchPower

An isolated USB hub and power unit for bringing up circuit boards with nobody in the room.
One USB cable goes to the bench PC; a 12 V supply feeds everything else.

**Status: rev A, designed and routed (2026-12-23), not ordered. No board exists yet, so nothing here is measured.** The firmware runs on a simulated board.

What it is:

- **8 USB ports** (4 USB-A, 4 USB-C) on a hub. Each is switched, current-limited and
  measured; its data can be cut, or have D+ and D- swapped; a USB-C port's CC wires are
  set and read.
- **4 programmable supplies,** 0.8 to 20 V with a set current limit, on barrel jacks. Each
  can feed a USB-C port instead, to ramp a board up gently.
- **8 switched 12 V outputs,** each with a limit and a monitor.
- **Galvanic isolation** between the PC and everything else.
- **16 voltage inputs** (30 V either way) **and 8 floating contacts,** for reading a board and pressing its buttons.
- **Debug sockets to published standards:** Raspberry Pi 3-pin debug connectors (SWD and
  UART) and Qwiic.
- **It speaks like an instrument:** text commands over a USB serial port.

It is one of two boards of a "self-driving bench"; the other is BenchRF, an RF switch matrix.

| File | What it is |
|---|---|
| [`docs/COMMANDS.md`](docs/COMMANDS.md) | Every command, with examples that are run as tests |
| [`PLAN.md`](PLAN.md) | The plan: what was asked for, how it is built, where it stands, the risks |
| `build.py` | Makes and checks everything: schematic, board, firmware, release |
| `gen/`, `hardware/` | The scripts that write the KiCad files, and the files |
| [`firmware/`](firmware/README.md) | The controller's firmware and its simulated board |
| [`HANDOFF.md`](HANDOFF.md) | Where the work stands and what comes next |
| [`AGENTS.md`](AGENTS.md) | Notes for coding agents |
| [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md) | Every prompt and response of the design conversation |
| [`docs/EVIDENCE.md`](docs/EVIDENCE.md) | The sources behind the plan's numbers |
| [`docs/DATASHEETS.md`](docs/DATASHEETS.md) | The data sheets, what each settled, and where to get them |

## Licence

Open hardware and open source: CERN-OHL-P-2.0 for the hardware, MIT for the software.
See [`LICENSE`](LICENSE).
