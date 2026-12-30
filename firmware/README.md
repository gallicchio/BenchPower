# BenchPower's firmware

    python3 firmware/build.py --test

builds `build/benchpower.uf2` for the board and `build-host/benchpower-sim` for this computer, and runs every test. The commands are in
[`docs/COMMANDS.md`](../docs/COMMANDS.md). The code is under the MIT licence. The build script, the parser, the error queue, the number handling and the test
runner are BenchRF's.

| Where | What |
|---|---|
| `../gen/firmware_tables.py` | writes `src/board_pins.h`, `src/board_tables.h/.c` from `gen/pins.py`, and `test/sim_wiring.h` from the schematic's netlist. **No pin, address or expander line is written anywhere else in C** |
| `src/hal.h` | all that the firmware asks of the hardware |
| `src/lines.c` | the five expanders' 80 lines |
| `src/monitor.c` | the 22 INA226. **Reading an alarm clears it and lets the outlet on again:** only `outlet.c`'s `release()` may, with the outlet's line low |
| `src/supply.c` | the four TPS55288 |
| `src/outlet.c` | on, off, limits, the interlock, the budget, ramps, trips, all-off, and taking over what is on after a restart |
| `src/inputs.c`, `analog.c` | the voltage inputs; levels on D+, D- and CC, temperatures |
| `src/board.c`, `panel.c`, `settings.c`, `commands.c` | start and loop, contacts, probes; the lights; what is kept in flash; the commands |
| `src/hal_rp2350.c`, `main.c`, `usb_descriptors.c` | the board's own three files |

## The simulated board

    firmware/build-host/benchpower-sim       its first line names two pseudo-terminals: `pty` is the board's USB serial port, `uart` its debug UART

It models each chip from its data sheet at the ends of the controller's buses, wired as the schematic's netlist says: the expanders with their reset, the
monitors with alarms that latch and pull an enable low, fuses that rise, limit and latch, converters that forget their registers when disabled. `help` on its
standard input lists what can be connected and broken. It counts what must never happen (a CC pull-up driven low, an alarm cleared under a live
enable, a locked port above 5.9 V, ...), and every test ends by asking for the count. `test/test_mutants.py` breaks the firmware in 119 places and checks that a test notices each.

## The emulated board

    python3 firmware/build.py --emu

runs the compiled `benchpower.elf` on a model of the RP2354A, wired pin by pin as KiCad's netlist says ([`emu/README.md`](emu/README.md)): the board's own three files
as well, the buses' timing, USB, the watchdog and the flash. `--cuts` cuts or leaves out each of the board's wires and parts in turn, 1576 of them, and asks whether it is noticed.

## On a real chip, before the board exists

    python3 firmware/build.py --owl

builds the same firmware for the RP2354A of another board, with every pin shut and BenchPower itself as a model on the same chip: [`owl/README.md`](owl/README.md). It is no firmware for this board.

## The two debug probes

    python3 firmware/build.py --probe        writes build-probe/debugprobe.uf2

They run Raspberry Pi's own [debugprobe](https://github.com/raspberrypi/debugprobe), its files unchanged and pinned to one commit, with two files of this
board's beside them: `boards/benchpower_probe.h` describes the RP2354A as a Debug Probe (the build stops if its pins differ from `gen/pins.py`), and
`boards/benchpower_probe.c` switches on the input of the pin that reads SWDIO back. **Without that file no board ever answers:** debugprobe was written for
an RP2040, whose pads have their inputs on after a reset; an RP2350's are off, and debugprobe never asks for that one. So the files that Raspberry Pi offers
are of no use here: they are for an RP2040, or for a Pico 2 with other pins.

`:PROBe:BOOT 1` makes a probe a drive to copy the file to; a new board's probes are that already. It keeps Raspberry Pi's USB IDs, which is what openocd
looks for.

**It has run on the emulated chip, not on a board** (`emu/probe.py`, `emu/test/test_probe.py`): from an empty probe behind both hubs to a debugger's
session with a board in the SWD socket, and the UART both ways. The emulated chip has one processor and debugprobe uses two, so what ran is a copy with
FreeRTOS told of one; the file for the board is the one above, for two.

## What no test has run

- **The firmware at real pins.** It has run on a real RP2354A, another board's, on 2026-12-25 ([`owl/README.md`](owl/README.md)): 63 points and all 138 tests of that day, but with every pin shut and BenchPower itself a model.
  Of the chips round it one has been tried for real, an INA226 ([`test/real_ina226/`](test/real_ina226/README.md)).
- **Times:** a whole round of the 22 monitors is computed at about 12 ms, so a trip is *reported* within 25 ms. The trip itself is the hardware's: within 5 ms at a port or a 12 V output, about 1 ms at a supply, the 5 V rail and the input.
- **The fuses' and converters' real behaviour** in an overload is modelled from typical values. `bringup/` has the list.
- **An INA237 in place of an INA226** (same pins, other registers) is not supported: it counts as missing, and its outlet stays off.
