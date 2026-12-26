# firmware/emu: the compiled program on an emulated board

`benchpower.elf`, the same bytes that go into the RP2354A, runs here on a model of the chip whose pins are wired by **KiCad's netlist**
(`hardware/checks/netlist.net`) to models of the board's parts at their pins. The simulator in `firmware/test/` replaces everything under `hal.h`, so it
cannot see a swapped pin, a missing pull-up, a wrong start of the chip or a pulse that is too short. This one can. The chip, the USB host and the nets are
[BenchRF](https://github.com/gallicchio/BenchRF)'s; `parts.c`, `rules.py`, `walk.py` and `cuts.py` are this board's. All of it is computed: **nothing here has been measured.**

    python3 firmware/build.py --emu                     the whole suite in 8 processes, about six minutes
    python3 firmware/emu/rules.py                       only what the data sheets ask around each part: a second
    python3 firmware/emu/cuts.py --jobs 8               every wire cut and every part left out, one at a time: seven minutes
    python3 firmware/emu/emu.py                         one board, some questions, and what the emulator found
    python3 firmware/emu/probe.py                       a debug probe as the emulated chip, with Raspberry Pi's debugprobe in it, and a board on it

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
| `test/test_wiring.py` | 25 faults in the netlist (swapped, joined, missing, wrong value): each has to be noticed |
| `test/test_target_mutants.py` | `hal_rp2350.c` and `main.c` broken in ten places, built again and run here: each has to be noticed |
| `probe.py`, `test/test_probe.py` | a probe (U350 or U400) as the emulated chip, the controller empty beside it; a CMSIS-DAP host; nine planted faults |
| `test/test_*_as_simulated.py` | the tests of `firmware/test`, the examples of `docs/COMMANDS.md` and the bench's steps, on this board |

## What it has found (2026-12-23)

In the firmware, all mended and each with a test: ADC readings from before a switch taken for new ones; expanders and a supply blamed because the all-off wire
came down, or was still rising, while they were looked at; a bus set free after a restart with nine clocks, which a chip in the middle of a write took for data
(of 64 restarts spread over one write, one dropped every outlet). And what Kimi's review pointed at: in the USB bootloader nothing watches for a PC that goes away.

In the circuit: 24 expander inputs on the USB-C ports' CC lines with nothing to hold them (now 100 k to ground).

**Of 1576 cuts all are noticed but four, which do no harm:** `rules.py` sees most of them, the walk the others. `HARMLESS` in `cuts.py` gives each one's reason.

In the emulator itself, on the way into the real boot ROM: a watchdog reset must leave `PSM_WDSEL` as it is and clear the boot RAM's `WRITE_ONCE` registers, or the ROM starts over for ever.

## What it has found (2026-12-24)

**The probes' program reads nothing over SWD.** SWDIO comes back on a pin of its own, behind a buffer, as in Raspberry Pi's Debug Probe. debugprobe never
makes that pin an input: on the RP2040 it was written for, a pad's input is on after a reset. On an RP2350 it is off (`PADS_BANK0`, `IE` resets to 0), so the
pin reads 0 and every board's answer is lost. `firmware/boards/benchpower_probe.c` switches it on; `test_debugprobe_as_raspberry_pi_has_it_reads_nothing`
builds the program without that file and asks that the session fails.

**SWDIO stood between low and high whenever no debugger was connected.** The probe's pad pulls it down (36 to 113 k) in reset, in the boot ROM, and under
debugprobe until a debugger first connects; the board's pull-up was 100 k. That left 0.9 to 1.75 V at the buffer's input, which is low under 0.8 V and high
above 1.37. R359 and R409 are 10 k now: 2.5 V at the least. The probes' pads were not modelled before, so no test could see it; they are now, in every test.

What else ran, and was right: an empty probe appears as the ROM's drive behind both hubs, takes the program, and starts as a Debug Probe; a session reads
and writes a board's memory at 100 kHz to 10 MHz (20 MHz with the delays estimated here, not 37.5); the UART goes both ways at 9600 to 1000000 baud; the
controller's way into a probe's bootloader works, and the ROM looks at the boot pin 1 to 3 ms after RUN, of the 20 ms it is held.

Seen and left: after a debugger has gone, with no board in the socket, SWCLK is held by nothing (`KNOWN` in `probe.py`): debugprobe lets every wire go, as on
Raspberry Pi's own probe, and nothing reads that pin.

In the firmware, while the debug UART was written: a plug going into its socket is a start bit, and what follows it is not a line of anybody's. Such
characters are forgotten after a second, with error -360.

## What it has found (2026-12-25)

While the firmware was made ready for a real chip ([`../owl`](../owl/README.md)): a PC program that asks many questions and stops reading held the main loop up for 2 s with each answer, ten minutes for
300 of them, and `:HOST:WATCH` with it (`test_a_pc_that_stops_reading_holds_nothing_up`); and the product's name on USB was cut after 31 characters. Both are mended.

**The first run on a real RP2354A** ([`../owl`](../owl/README.md)) found what this emulator could not: with a dead I2C bus the unit answered at its new USB address after 6 ms instead of 2, because the emulated PC waited as
long as it took. It measures that now (`test_a_pc_finds_it_at_its_new_address`), and its I2C block and converter are corrected by what the chip did.
The third run found the second: a block that has seen a START without its STOP takes the bus for busy until it is reset, and the firmware did not reset it (`test_a_start_without_its_stop`).
The fourth found why the reset did not help: an input that no pin feeds is low, and taking the pins from the running block is such a START.

And in the emulator: it isolated the pads again at every restart. The data sheet says that only a reset of the whole chip does (RP2350, 9.7): after the watchdog they stay as they were. It has the
access control of the pads' registers now (10.6), bus faults, the DMA's plain transfers, the frequency counter, and what a peripheral gives to a pad that is shut.

## The boot ROM

Raspberry Pi's own, from [pico-bootrom-rp2350](https://github.com/raspberrypi/pico-bootrom-rp2350) (BSD-3-Clause), 32 KB, not kept in this repository. Put the
combined image at `firmware/.deps/bootrom.bin`; the one used here has the SHA-256 `c5f9c48c...59c84bc` (`BOOT_ROM` in `firmware/build.py`). It came by way of the emulator
picoem's repository; it is the `bootrom-combined.bin` of Raspberry Pi's release A4, and a chip of that revision has the same but for the four bytes of the revision's number (read out on 2026-12-25). The program calls functions in it, and every test starts in it.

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

Raspberry Pi's debugprobe on two processors (the emulated chip has one: `probe.py`), its guessing of a baud rate, and a real debugger: openocd's part is played by 150 lines of Python; a real USB host; the hubs, beyond their straps, resets and supplies; the chip's true serial number, since the
OTP here is empty.
