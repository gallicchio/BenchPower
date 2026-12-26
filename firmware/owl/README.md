# firmware/owl: the board's firmware on a real RP2354A, before the board exists

BenchPower has not been made yet. Another board on Jason's desk has the same chip, an RP2354A, and nothing to do with BenchPower: an
[OWLternatingCurrent](https://github.com/gallicchio/OWLternatingCurrent) ("the owl"). This program is BenchPower's firmware for that chip, to see what no emulator can prove: USB on a real
PC, the clocks, the flash, the watchdog, the ROM, the chip's I2C, SPI, PIO, ADC and UART.

    python3 firmware/build.py --owl                     build-owl/benchpower_owl.uf2, and build-owl/benchpower-owl-kit(.tar.gz) with all that the other computer needs
    python3 firmware/build.py --owl-test                the same, and everything below on the emulated chip first
    python3 firmware/owl/run.py --serial NUMBER         on the computer with the owl: six stages, some three minutes (an estimate)

**It is no firmware for BenchPower:** its board is a model. And `benchpower.uf2` must never go onto another board: it drives its pins.

## What it does to the board it runs on

| | |
|---|---|
| Pins | None of the 30 is ever driven. Before anything else runs, `guard.c` makes each pad an input with the pull-down of a chip in reset, isolates it (RP2350 data sheet, 9.7), takes the pads' registers away from both processors, the DMA and the debugger, and locks that until the next reset (10.6). A later write to a pad's register is a bus fault, and the watchdog starts the program again |
| Flash | The program from 0x10000000 (170 KB), and the settings' sector at 0x100FF000. Nothing in the second megabyte: the owl keeps its calibration in the last sector |
| OTP | Never. There is no code that could |
| Left alone | after 180 s without a line from the PC it goes into the ROM's bootloader; so it does after three hangs, or six starts in a row that came to nothing |

After it the owl's own firmware needs a real reset (its cable out and in, or RUN): the pads' isolation outlives a restart by the watchdog, and a program that sets up a pad with the
SDK's functions clears it, but one that relies on the state after a reset does not.

## How it works

`src/` is compiled as it is, all of it. Two headers put themselves before `hal_rp2350.c` and `main.c`: the SDK's functions that write to a pad become `guard.c`'s, which set the
pin's function and note what the pad would have been; and the functions of `hal.h` get the name `real_...`. `owl.c` has the ones that the firmware calls: each runs the real one on the
chip's own hardware, counts what that did that it should not have, and then asks `../test/board_model.c`, the simulator's model of the board, for the answer. The model has a stack of its own, and the
firmware's clock stands while it computes.

What a peripheral gives to its pad can be read inside the chip (`IO_BANK0_GPIOn_STATUS`), though the pad is shut. The DMA copies that register every 53 ns: a logic analyser without a wire.

The I2C blocks look at their own wires: without a STOP at its pins a transfer never ends for them. So the chip's second processor, which the firmware leaves alone, plays the bus and a chip on it
(`partner.c`), and the bytes that go there and back are compared. The emulated chip has one processor: there only the two Qwiic buses have a partner.

A line that begins with the byte 1 is for this program and not for the firmware (`side()` in `owl.c`): `who`, `pins`, `scope 10 spi1 1500 8`, `hang`, and all that the simulator understands.

| File | |
|---|---|
| `guard.c`, `guard.h` | the pins, before and during |
| `owl.c`, `model.h` | the layer between the firmware, the chip and the model |
| `partner.c`, `partner_turn.h` | the second processor as a chip on an I2C bus |
| `try_partner.c`, `test_partner.py` | the same against a model of the RP2350's I2C block, on the PC: nothing else tries it on buses A and B before a real chip does |
| `owlboard.py` | the serial port with the interface of `../test/simboard.py`, so that `../test`'s tests run there; or the emulated chip in its place |
| `run.py` | the stages: `look`, `chip`, `waves`, `usb`, `suite` (every test of `../test/test_board.py` and `test_docs.py`), `faults` |
| `kit.py`, `expected.json` | the kit, and what the board's own firmware does on the emulated board, for `run.py` to compare with |
| `test_owl.py` | the promises above, on the emulated chip; six planted faults |

## What it has found

First run, 2026-12-25, chip revision A4: 44 points in 43 s; the board's owner loaded it and put the owl's own program back. Three stages broke off in the PC's script.

- **In the firmware:** a PC that had given the unit its address found nobody there and began again, nearly every time. The new address counts only when TinyUSB's task runs, and the main loop came to it
  every 54 ms, because each I2C transfer ran into its limit of 2 ms. On BenchPower that would be a dead bus, just when the PC is to be told of it: 6 ms on the emulated board, where the standard allows 2. Now the
  task runs before each transfer, and buses A and B are given up after 1.5 ms (`emu/test/test_life.py`, `test_a_pc_finds_it_at_its_new_address`).
- **In the emulator:** its PC waited for the new address as long as it took. Its I2C block took a high wire for a lost arbitration while it pulled low, and saw its STOP without a look at the pins. One conversion after the
  other takes 2.5 us, not 2.0.
- **The boot ROM** is Raspberry Pi's published A4 image but for the four bytes with its revision's number.
- **As assumed:** the clocks, the SPI frames, the lights' times, the UART, SYNC, the converters' clock, the watchdog, the way into the bootloader after three hangs. A page of settings takes 33 to 37 ms, and the tests assume 45.

Second run, the same evening: stopped by a time limit of the PC's after 84 of the 138 firmware tests, none of which had failed (17 s each on the chip).

- **The fault above is gone:** no "error -32" from the PC's kernel in 95 starts. The whole `usb` stage passed, 3000 questions and their answers among it: 2.1 ms in the middle, 9.3 at the most.
- **In this directory:** the partner gave SDA back before SCL, and the I2C block, which moves SDA 0.3 us after SCL falls, saw somebody else's START and gave the bus up after two clocks: no transfer on buses A and B was right.
  The order is turned round, a turn is shorter, and `test_partner.py` holds both against a model that fails as the chip did. The board's firmware had no part in it.

Third run, the same evening: 55 points, the `faults` stage to its end for the first time (hangs, bootloader, silence: as assumed); four transfers on buses A and B went right, and then none began any more.

- **In the firmware:** the I2C block had seen a START and not its STOP. It takes the bus for busy then, waits with both wires high, and switching it off and on before each transfer, as the SDK does, does not help.
  Our `hal_i2c()` reset the block only when a wire was low or the block at work, so it never got the bus back. On BenchPower one such START, from whatever pulls at the wires, would have switched all 16 outputs off, and no
  command had brought them back before a restart. Now every transfer that runs into its time limit is followed by the block's reset (`emu/test/test_life.py`, `test_a_start_without_its_stop`; the emulated block knows a busy bus now).
- **In this directory:** how the START lost its STOP. The SDK's read is back with the last byte, before the STOP, and the partner left the bus at once.

Fourth run, the same evening: 59 points.

- **Shown on the chip:** the firmware's transfers over the real I2C blocks. Some 20000 of them, 52000 bytes there and back, and 200 in a row on each bus with nothing between them: none wrong.
- **In the firmware:** the reset did not bring the bus back. After it the wires were freed by hand, and for that the pins are taken from the block. An input that no pin feeds is low for it (data sheet 9.4), so that this was the next START
  without a STOP. That order was older than the reset after a time limit: no recovery of a bus can have worked on a real chip before. Now the block is held in reset until its pins are back. The emulated chip follows the data
  sheet there now, and failed as the real one did before the order was changed.
- **In this directory:** the scope looked too often beside a loop that asks the timer, and lost samples (SYNC's pulse); `picotool` was called before the PC had given the new USB device its owner.

Fifth run, the same evening: 63 points in 73 s, none differs; then the firmware's own tests, 138 in 17 minutes.

- **Shown on the chip:** the bus comes back, on A and B, after SDA was held low, after SCL was, and after a START without its STOP: that costs one transfer of 1.6 ms, and the next is right.
- **137 of the 138 tests passed.** The other one, a cycle of 6 s under `:HOST:WATCH`, got no answer within the script's 20 s. The firmware's clock stands still while the model works, and the same cycle takes 19.0 s on the emulated chip;
  the script waits 90 s now. With that it passed on the chip too, in a sixth run of four tests.

## What it cannot show

Anything outside the chip: a rise time, a pull-up, a real chip's answer, two USB hubs before the port. That is what the emulated board, `sim/` and the bring-up are for.
