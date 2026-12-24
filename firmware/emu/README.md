# firmware/emu: the compiled program on an emulated board

`benchpower.elf`, the same bytes that go into the RP2354A, runs here on a model of the chip whose pins are wired by **KiCad's netlist**
(`hardware/checks/netlist.net`) to models of the board's parts at their pins. The simulator in `firmware/test/` replaces everything under `hal.h`, so it
cannot see a swapped pin, a missing pull-up, a wrong start of the chip or a pulse that is too short. This one can. The chip, the USB host and the nets are
[BenchRF](https://github.com/gallicchio/BenchRF)'s; `parts.c`, `rules.py`, `walk.py` and `cuts.py` are this board's. All of it is computed: **nothing here has been measured.**

    python3 firmware/build.py --emu                     the whole suite in 8 processes, about two minutes
    python3 firmware/emu/rules.py                       only what the data sheets ask around each part: a second
    python3 firmware/emu/cuts.py --jobs 8               every wire cut and every part left out, one at a time: six minutes
    python3 firmware/emu/emu.py                         one board, some questions, and what the emulator found

It needs gcc, `arm-none-eabi-addr2line`, pytest, a built `firmware/build/benchpower.elf`, and the chip's boot ROM (below).

| File | |
|---|---|
| `cpu.c`, `copro.h`, `chip.c`, `bootdev.h`, `usb.c`, `core.c` | the Cortex-M33 and the RP2350's own parts; a USB host that does what Linux and Windows do |
| `board.c` | nets as circuits: every driver is a voltage behind a resistance, with the netlist's resistors and capacitors |
| `parts.c` | the board's chips by their data sheets' pin numbers; what the outlets carry comes from `firmware/test/board_model.c`, which the simulator uses too |
| `netlist.py`, `emu.py`, `emuboard.py` | reads the netlist and plants faults in it; the emulator for Python; the same with the interface of `firmware/test/simboard.py` |
| `rules.py` | for each kind of chip, what its data sheet asks of the parts around it, looked up in the netlist |
| `walk.py`, `cuts.py` | a walk through everything the board can do, on a board with one wire cut |
| `test/test_life.py` | from an empty chip to a program; the boot button; USB; hangs; a restart in the middle of a write; timing at the corners |
| `test/test_wiring.py` | 22 faults in the netlist (swapped, joined, missing, wrong value): each has to be noticed |
| `test/test_*_as_simulated.py` | the tests of `firmware/test`, the examples of `docs/COMMANDS.md` and the bench's steps, on this board |

## What it has found (2026-12-23)

In the firmware, all mended and each with a test: ADC readings from before a switch taken for new ones; expanders and a supply blamed because the all-off wire
came down, or was still rising, while they were looked at; a bus set free after a restart with nine clocks, which a chip in the middle of a write took for data
(of 64 restarts spread over one write, one dropped every outlet). And what Kimi's review pointed at: in the USB bootloader nothing watches for a PC that goes away.

In the circuit: 24 expander inputs on the USB-C ports' CC lines with nothing to hold them (now 100 k to ground).

**Of 1552 cuts all are noticed but four, which do no harm:** `rules.py` sees most of them, the walk the others. `HARMLESS` in `cuts.py` gives each one's reason.

In the emulator itself, on the way into the real boot ROM: a watchdog reset must leave `PSM_WDSEL` as it is and clear the boot RAM's `WRITE_ONCE` registers, or the ROM starts over for ever.

## The boot ROM

Raspberry Pi's own, from [pico-bootrom-rp2350](https://github.com/raspberrypi/pico-bootrom-rp2350) (BSD-3-Clause), 32 KB, not kept in this repository. Put the
combined image at `firmware/.deps/bootrom.bin`; the one used here has the SHA-256 `c5f9c48c...59c84bc` (`BOOT_ROM` in `firmware/build.py`). It came by way of the emulator
picoem's repository, which says that it is Raspberry Pi's; it was not compared with a chip. The program calls functions in it, and every test starts in it.

## Assumptions

- A pin has 5 pF and a track 1.2 pF/cm; an output's resistance by its drive strength. Estimates.
- Supplies are ideal but for their start and end. No current is added up on the board's rails, and nothing sags: that is `sim/pi` and `sim/spice`.
- The fuses, monitors and converters behave as their data sheets' typical values say; an overload is as `board_model.c` has it.
- After an address that nobody answers, the SDK would take the pins in the middle of the STOP; `hal_rp2350.c` waits for it.
- `KNOWN` in `emuboard.py` are the eight contacts' lines, which float while the expander has them as inputs: each leads only to 200 ohm and a photo-relay's LED, which
  leaks them down to under a volt and stays dark.
  A second one: a USB-C port that offers 1.5 A pulls its CC wire up by two lines and lets the third go, and with a board attached that third line stands with the wire at 1.36 V,
  between the expander's two levels. It costs up to some 80 uA of supply current (TCA6416A data sheet, dI(CCP)), and nothing reads the pin. With no board attached, or no offer, no line may stand there:
  the 100 k to ground on each wire see to that, and the tests still look.
- The multiplexers settle by their resistance and the 1 nF at each input.

## What no test in here runs

The debug probes' own program (Raspberry Pi's debugprobe); a real USB host; the hubs, beyond their straps, resets and supplies; the chip's true serial number, since the
OTP here is empty.
