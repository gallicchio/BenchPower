"""The life of a board, from the empty chip: what only the real program on the wired chip can show. (Much of it is BenchRF's.)"""
import ctypes as ct
import json
import os
import re
import subprocess

import netlist as NL
import pytest
from emu import ELF, elf_segments
from emuboard import KNOWN, Board, Emu

WATCHDOG_US = 2e6                                                       # hal.h, HAL_WATCHDOG_MS


def new(e):
    return [f for f in e.findings() if len(f) == 4 and not any(re.search(k, f[1]) for k in KNOWN)]


def symbol(name):
    for line in subprocess.run(["arm-none-eabi-nm", ELF], capture_output=True, text=True).stdout.splitlines():
        w = line.split()
        if len(w) == 3 and w[2] == name:
            return int(w[0], 16) & ~1
    raise KeyError(name)


@pytest.fixture
def b():
    with Board() as board:
        yield board
        assert not board.breaches()


def everything_on(b):
    for n in range(1, 9):
        b.send(":PORT %d ON; :OUTPut:LIMit %d,0.5; :OUTPut %d ON; :CONTact %d CLOSE" % (n, n, n, n))
    for n in range(1, 5):
        b.send(":SUPPly:VOLTage %d,5; :SUPPly %d ON" % (n, n))
    assert not b.errors()
    b.side("skip 60")
    s = b.state()
    assert all(s["fed"].values()) and s["contacts"] == [1] * 8
    return s


# ---- the first power-up
def test_an_empty_chip_takes_the_program_over_usb_and_nothing_is_on():
    """Raspberry Pi's own ROM, from reset: a drive appears, the .uf2 is copied, the program starts and is a serial port. Until then, and with 12 V there,
    every output is off by its resistors alone."""
    e = Emu(boot_rom=True, blank=True)
    assert e.names["product"] == "RP2350 Boot"
    e.run(0.3)
    import json
    s = json.loads(e.lib.emu_side(b"state").decode())
    assert not any(s["fed"].values()) and s["converting"] == [0] * 4 and s["data"] == [0] * 8 and s["contacts"] == [0] * 8 and not any(s["unlocked"])
    e.copy_uf2(ELF)
    assert e.until(lambda: e.lib.emu_usb_state() != 3, 3, 0.001)
    flash = ct.string_at(e.lib.emu_memory(1), 1 << 21)
    assert all(flash[at - 0x10000000:][:len(d)] == d for at, d in elf_segments(ELF))
    e.boot()
    assert e.names["product"].startswith("BenchPower") and e.ask("*IDN?").split(",")[1] == "BenchPower"


def test_the_boot_button():
    """Held while RUN is pressed: the ROM's drive in place of the program."""
    e = Emu(boot_rom=True)
    assert e.names["product"].startswith("BenchPower")
    e.lib.emu_push(0, 1)
    e.lib.emu_push(1, 1)
    e.run(0.05)
    e.lib.emu_push(1, 0)
    e.boot()
    assert e.names["product"] == "RP2350 Boot"


@pytest.mark.parametrize("flip", [0, 1])
def test_the_pcs_plug_goes_in_either_way(flip):
    e = Emu(flip=flip)
    assert e.us < 1e6 and e.ask("*IDN?").split(",")[1] == "BenchPower"


# ---- the host
def test_a_host_that_never_raises_dtr():
    """Some terminal programs leave DTR low, which TinyUSB takes for nobody there."""
    e = Emu()
    e.dtr(False)
    e.run(0.05)
    assert e.ask("*IDN?", 1).count(",") == 3 and e.ask(":SYSTem:ERRor?", 1).startswith("0,")


def test_a_bus_reset_changes_no_output(b):
    s = everything_on(b)
    b.lib.emu_usb_bus_reset()
    b.boot()
    b.run(0.1)
    assert b.state()["fed"] == s["fed"] and not b.errors()


# ---- hangs
def test_the_watchdog_ends_a_hang_and_the_outputs_stay(b):
    """The main loop runs into 'b .': 2 s later the controller starts again. The outlets are watched all the while."""
    s = everything_on(b)
    at = b.lib.emu_memory(1) + symbol("outlets_task") - 0x10000000
    was = ct.string_at(at, 2)
    ct.memmove(at, b"\xfe\xe7", 2)
    t = b.us
    gaps = 0
    while b.us - t < 2.5e6 and b.lib.emu_usb_state() == 3:
        b.run(0.002)
        gaps += min(b.lib.emu_part_volts(6, k, 6) for k in range(8)) < 4.5   # the fuses of USB1 to USB8 (netlist.FUSE), OUT
    assert 1.9e6 < b.us - t < 2.1e6 and not gaps
    ct.memmove(at, was, 2)
    b.boot()                                                            # once is forgiven
    b.run(0.2)
    assert 105 in [c for c, _ in b.errors()] and b.state()["fed"] == s["fed"]


def into_the_rom(e, how):
    """The three ways there are: the command, picotool's request to the SDK's reset interface, and three hangs in a row."""
    if how == "the command":
        e.send(":SYSTem:BOOTloader")
    elif how == "picotool":
        e.lib.emu_usb_control(bytes([0x21, 1, 0, 0, 2, 0, 0, 0]), b"")  # RESET_REQUEST_BOOTSEL to interface 2 (reset_interface.c); the chip is gone before it is answered
    else:
        at = e.lib.emu_memory(1) + symbol("outlets_task") - 0x10000000
        was = ct.string_at(at, 2)
        for k in range(3):
            ct.memmove(at, b"\xfe\xe7", 2)
            assert e.until(lambda: e.lib.emu_usb_state() != 3, 3, 0.002)
            ct.memmove(at, was, 2)
            if k < 2:
                e.boot()
                e.run(0.1)
    e.run(0.1)


@pytest.mark.parametrize("how", ["the command", "picotool", "three hangs"])
@pytest.mark.parametrize("drop", [False, True, "a watch"])
def test_the_rom_keeps_the_outputs_unless_they_are_to_drop(how, drop):
    """The ROM cannot see the PC go away, and it does not count the seconds since the last line. From Kimi's review: with :HOST:LOST DROP the outputs stayed on
    in it for ever."""
    with Board() as b:
        b.do(":HOST:LOST " + ("DROP" if drop is True else "HOLD"))
        b.do(":HOST:WATCH %d" % (600 if drop == "a watch" else 0))
        everything_on(b)
        into_the_rom(b, how)
        s = json.loads(b.lib.emu_side(b"state").decode())
        b.boot()
        assert b.names["product"] == "RP2350 Boot"
        assert (not any(s["fed"].values()) and s["contacts"] == [0] * 8) if drop else (all(s["fed"].values()) and s["contacts"] == [1] * 8)


def test_a_restart_asked_for_over_usb_changes_no_output(b):
    """picotool reboot -f: request 2 to the SDK's reset interface. (BenchRF's idea.)"""
    s = everything_on(b)
    b.lib.emu_usb_control(bytes([0x21, 2, 0, 0, 2, 0, 0, 0]), b"")
    assert b.until(lambda: b.lib.emu_usb_state() != 3, 1, 0.002)
    b.boot()
    b.run(0.2)
    assert b.names["product"] == "BenchPower USB hub and power unit"
    assert [c for c, _ in b.errors()] == [105] and b.state()["fed"] == s["fed"]


def test_the_watchdog_is_fed_in_time_whatever_the_board_does(b):
    fed = b.variable("chip_fed_gap", ct.c_uint64)
    worst = {}
    everything_on(b)
    for what in ("*TST?", ":MEASure:INput? 3,200", ":MEASure:ALL?", ":HOST:LOST DROP", ":HOST:LOST HOLD", ":OUTPut:CYCLe 1,500", ":SUPPly 1 OFF", ":PORT:CYCLe 3,300", ":OFF"):
        fed.value = 0
        b.send(what)
        b.ask("*IDN?") if "?" not in what else b.line()
        worst[what] = fed.value / 12e6
    b.errors()
    print({k: "%.2f ms" % v for k, v in worst.items()})
    assert max(worst.values()) * 1000 < WATCHDOG_US / 4, worst


def test_a_pc_that_stops_reading_holds_nothing_up(b):
    """A program that asks 300 times and hangs. Each answer that finds no room waited 2 s for it, one after the other, and the loop with them: ten minutes in which no
    watch ran out (found 2026-12-25, while the firmware was made ready for a real PC)."""
    b.do(":HOST:WATCH 3"), b.do(":OUTPut 1 ON")
    b.lib.emu_usb_refuse(1)
    b.send("\n".join(["*IDN?"] * 300))
    b.run(2)
    assert b.fed("OUT1") and b.lib.emu_usb_got() >= 4096                # what it can hold is full, and the watch has not run out
    b.run(8)
    assert not b.fed("OUT1")
    b.lib.emu_usb_refuse(0)                                             # it goes on reading: what waited comes, then the answers are its own again
    b.run(0.1)
    b.more()
    b.rx = b""
    assert b.ask("*OPC?") == "1" and [c for c, _ in b.errors()] == [102]


@pytest.mark.parametrize("dead", [(), ("I2CA_SDA",), ("I2CA_SCL", "I2CB_SCL")])
def test_a_pc_finds_it_at_its_new_address(dead):
    """After SET_ADDRESS a device has 2 ms until it answers at the new address (USB 2.0, 9.2.6.3), and Linux waits 10 before it asks there. On a real RP2354A it was too late
    nearly every time while the I2C transfers ran into their limit, 2 ms then (firmware/owl, 2026-12-25): a unit with a dead bus must still be found, to say so."""
    nl = NL.Netlist()
    for wire in dead:
        nl.short(wire, "GND", 1)
    with Emu(nl) as e:
        worst = e.variable("usb_address_late", ct.c_uint64)
        if not dead:
            for n in range(1, 9):
                e.ask(":PORT %d ON; :OUTPut %d ON; *OPC?" % (n, n))
        late = []
        for k in range(12):                                             # at any moment of the loop
            e.run(0.0137 * k % 0.05)
            worst.value = 0
            e.lib.emu_usb_bus_reset()
            assert e.until(lambda: e.lib.emu_usb_state() == 3, 1)
            e.enumerate()
            late.append(worst.value / 12e6)
        print(dead, ["%.2f" % x for x in late])
        assert e.ask("*IDN?").startswith("Gallicchio") and max(late) < 2
        assert not [f for f in e.findings() if f[0] == "usb"]


@pytest.mark.parametrize("bus", ["I2CA", "I2CB"])
def test_a_start_without_its_stop(bus):
    """Something pulls at both wires so that the controller's block sees a START and no STOP: it takes the bus for busy, and only a reset of the block ends that. Nothing goes off, and nobody
    has to know. On a real RP2354A our firmware never got the bus back (firmware/owl, third run, 2026-12-25)."""
    nl, wires = NL.Netlist(), [bus + "_SDA", bus + "_SCL"]
    for w in wires:
        nl.short(w, "GND", 1e9)
    res = nl.passive()[0]
    at = [next(k for k, r in enumerate(res) if r[2] == 1e9 and w in r[:2]) for w in wires]
    with Emu(nl) as e:
        for n in range(1, 9):
            assert e.ask(":PORT %d ON; :OUTPut %d ON; *OPC?" % (n, n)) == "1"
        for k in range(8):
            e.run(0.0037 * k % 0.01)
            quiet = 0
            while quiet < 8:                                            # between two transfers
                e.run(2e-6)
                quiet = quiet + 1 if min(e.volts(w) for w in wires) > 3 else 0
            for i, ohm in ((0, 1), (1, 1), (0, 1e9), (1, 1e9)):
                e.lib.emu_res_set(at[i], ohm)
                e.run(1.5e-6)
            e.run(0.05)
            assert [e.ask(":PORT? %d" % n) + e.ask(":OUTPut? %d" % n) for n in range(1, 9)] == ["ONON"] * 8, (k, e.ask(":SYSTem:ERRor?"))
        assert e.ask(":SYSTem:ERRor?").startswith("0")


def test_the_stack_has_room(b):
    """Painted first; then the lowest byte that anything has written, after a run through the commands with interrupts between them."""
    top, size = symbol("__StackTop"), 4096
    ram = b.lib.emu_memory(2) + top - size - 0x20000000
    free = b.lib.emu_reg(13) - (top - size) - 64
    assert 2048 < free < size
    ct.memset(ram, 0xa5, free)
    everything_on(b)
    for c in ("*TST?", ":MEASure:ALL?", ":MEASure:INput?", ":HOST:LOST DROP", ":HOST:LOST HOLD", ":PORT:LEVels? 5", ":BUDGet?", "*LST?", ":OFF"):
        b.send(c)
        b.side("skip 30")
    b.rx = b""
    b.more()
    b.rx = b""
    b.errors()
    used = size - next(i for i, x in enumerate(ct.string_at(ram, size)) if x != 0xa5)
    print("stack: %d of %d bytes used" % (used, size))
    assert used < size * 3 // 4


# ---- the pins' timing
@pytest.mark.parametrize("stall, pull, answer", [(0, 32e3, 50), (0, 113e3, 900), (3, 50e3, 300), (12, 50e3, 900)])
def test_timing_at_the_corners(stall, pull, answer):
    """The processor's fastest and slow (so many clocks more for every instruction from the flash), the pads' pulls from end to end, and the bus's
    chips quick or as slow as their data sheets allow. Every part looks at set-up, hold and widths at its own pins (parts.c)."""
    with Board(options={"pull": pull}) as b:
        b.variable("emu_stall").value = stall
        b.variable("i2c_valid_ns", ct.c_double).value = answer
        everything_on(b)
        assert b.ask("*TST?") == "0"
        b.ask(":MEASure:ALL?"), b.ask(":MEASure:INput?")
        b.do(":OFF")
        assert not b.breaches()


def test_the_lights_bits(b):
    """WS2812B-2020: a 0 is high for 0.22 to 0.38 us, a 1 for 0.58 to 1 us, low for 0.58 us and more, or 0.22 after a 1: its data sheet's table."""
    everything_on(b)
    low, high0, high1, max0, max1 = (b.lib.emu_led_ns(k) for k in (0, 1, 2, 3, 4))
    print(low, high0, high1, max0, max1)
    assert 220 <= high0 and max0 <= 380 and 580 <= high1 and max1 <= 1000 and low >= 220


@pytest.mark.parametrize("part", range(4))
def test_restart_in_the_middle_of_a_write(b, part):
    """The controller restarts while it writes an expander's outputs: the chip waits for the rest of its byte. What clears the bus must not be taken for it.
    Nothing comes on that nobody asked for (looked at right after, before the program has read anything back), and what was on is on afterwards: nine clocks
    whatever SDA says, as the usual advice has it, lost everything in one case of 64."""
    fed = lambda: {n for n, v in json.loads(b.lib.emu_side(b"state").decode())["fed"].items() if v}      # noqa: E731  without waiting
    b.do(":PORT 1 ON"), b.do(":OUTPut 4 ON"), b.side("skip 60")
    b.send(":PORT 2 ON")
    t = 0
    while "USB2" not in fed():
        b.run(5e-6)
        t += 5
        assert t < 20000
    for k in range(part, 64, 4):                                        # the write takes 3 bytes, some 75 us
        b.do(":PORT 2 OFF"), b.side("skip 30")
        b.send(":PORT 2 ON")
        b.run((t - 120 + 2.3 * k) * 1e-6)
        b.lib.emu_side(b"restart")
        for _ in range(12):
            b.run(0.5e-3)
            assert fed() <= {"USB1", "OUT4", "USB2"}, "restarted %.0f us before the enable: %s" % (120 - 2.3 * k, fed())
        b.boot()
        b.lib.emu_findings_clear()
        b.side("skip 60")
        assert [c for c, _ in b.errors()] == [105] and not b.breaches()
        assert b.ask(":PORT? 1") == b.ask(":OUTPut? 4") == "ON", "restarted %.0f us before the enable" % (120 - 2.3 * k)


# ---- the debug UART, at its pins
@pytest.mark.parametrize("pull, baud", [(50e3, 115200), (32e3, 118700), (113e3, 111700)])
def test_the_debug_uart_at_its_pins(pull, baud):
    """115200 baud within the half per cent that the chip's divider allows, heard through 4.7 k by a terminal that is 3 % fast or slow, with the pad's pull-up
    at either end of its range."""
    with Board(options={"pull": pull}) as b:
        b.term = b.terminal(baud=float(baud))
        b.run(0.001)
        assert b.uart_ask("*IDN?") == b.ask("*IDN?")
        assert abs(b.lib.chip_uart_baud(0) / 115200 - 1) < 0.005
        assert abs(1e9 / b.lib.emu_term_bit_ns(b.term.encode()) / 115200 - 1) < 0.02      # its shortest bit, as the terminal sees it
        b.uart_send(":OUTPut 3 ON")
        assert b.uart_ask(":OUTPut? 3") == "ON" and not b.errors()
        assert not b.breaches()


@pytest.mark.parametrize("pull", [32e3, 113e3])
def test_an_empty_debug_socket_says_nothing(pull):
    """Nothing holds the wire but the pad's own pull-up: no character may ever come of that, at the start or later."""
    with Board(options={"pull": pull}) as b:
        b.run(1.5)
        taken = (ct.c_uint64 * 4).in_dll(b.lib, "chip_uart_chars")
        assert taken[1] == 0 and not b.errors() and not b.breaches()
        assert b.volts("DBG_RX") > 3.0
        assert b.uart_ask("*OPC?") == "1" and not b.errors()             # and a terminal that is plugged in while it idles disturbs nothing


def test_more_than_the_board_can_keep(b):
    """360 characters while a pulse of 300 ms runs: the first 255 are kept, and the lines among them done; the line that was cut short is not, and that is said."""
    assert b.uart_ask("*OPC?") == "1"
    b.uart_send(":CONTact:PULSe 1,300")
    b.run(0.02)
    for _ in range(45):
        b.uart_send(":PORTS?")
    b.run(1.6)
    got = b.term_take(b.term).decode().split()
    assert got == ["8"] * 31, got
    assert [c for c, _ in b.errors()] == [-360]
    assert b.uart_ask(":OUTPUTS?") == "8" and not b.errors()
