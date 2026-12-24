"""The two debug probes' program, Raspberry Pi's debugprobe, on the emulated chip at U350's and U400's pins (../probe.py): from a new board's empty probe to a
debugger's session with a board in the SWD socket, and the UART beside it. The controller has nothing in it here; what its program does to a probe's RUN
and boot pins is done by the test, with the program's own times.

One processor here, two in the chip: ../probe.py says what that changes. Nothing here has been measured."""
import subprocess

import pytest

import netlist as NL
import probe

WORDS = [0x12345678, 0x9abcdef0, 0, 0xffffffff]
CORNERS = [36e3, 113e3]             # a pad's pull-down and pull-up at 3.3 V: RP2350 data sheet, the pads' table


@pytest.fixture(scope="module", autouse=True)
def built():
    if not probe.elf():
        pytest.skip("debugprobe is not here: python3 firmware/build.py --probe fetches it")


def session(p, khz=1000):
    """What a debugger does first, and four words into the board's memory and back."""
    assert p.connect(khz) == 0x2ba01477
    p.power_up()
    assert p.ap(probe.AP_IDR) == 0x24770011 and p.memory(0xe000ed00) == [0x410fc241]
    p.memory(0x20000000, WORDS)
    assert [p.lib.emu_swd_word(p.swd.encode(), k) for k in range(4)] == WORDS           # they are in the board, not only in the answer
    assert p.memory(0x20000000, n=4) == WORDS
    p.disconnect()
    p.run(0.002)


def clean(p, rom=False):
    """Nothing found at the probe's parts; and the program has touched nothing of the chip that is not modelled. rom: not asked where the ROM has
    written the flash, which it does by hand."""
    assert not p.about(), p.about()
    assert rom or not [u for u in p.unmodelled() if u[1] not in ("00000000", "d0000184", "d000018c")], p.unmodelled()   # the SDK's own at its start


# ---- a new board
def test_an_empty_probe_takes_its_program_and_debugs():
    """Nothing in the controller and nothing in the probe: Raspberry Pi's ROM makes the probe a drive, behind both hubs; the program is copied and starts."""
    with probe.Probe(boot_rom=True, blank=True) as p:
        assert p.names["product"] == "RP2350 Boot"
        p.copy_uf2(probe.elf())
        assert p.until(lambda: p.lib.emu_usb_state() != 3, 3, 0.001)
        p.boot()
        assert p.names["product"] == "Debug Probe (CMSIS-DAP)" and p.names["vendor"] == "Raspberry Pi"
        assert p.device[8:12] == bytes([0x8a, 0x2e, 0x0c, 0x00])                        # 2e8a:000c, which openocd looks for
        assert p.info(4).decode().strip("\0 ").startswith("2.") and int.from_bytes(p.info(0xff), "little") == 64
        session(p)
        clean(p, rom=True)


@pytest.mark.parametrize("n", [1, 2])
@pytest.mark.parametrize("pull", CORNERS)
def test_a_session_on_each_probe(n, pull):
    with probe.Probe(n, pull=pull) as p:
        session(p)
        session(p, 5000)                                                                # and again: what a debugger leaves behind must not be in the next one's way
        clean(p)


@pytest.mark.parametrize("khz, ns", [(100, 20), (1000, 0), (1000, 100), (5000, 40), (10000, 20)])
def test_the_clock_and_a_slow_board(khz, ns):
    """A board that answers late, and the clocks that openocd is asked for. The buffer on the way back takes 8 ns (its data sheet); the board's own time is
    an estimate, and so is the fastest clock: 20 MHz went, 37.5 did not."""
    with probe.Probe(target=float(ns)) as p:
        session(p, khz)
        assert abs(p.seen(2) + p.seen(3) - 1e6 / khz) < 0.12e6 / khz, (p.seen(2), p.seen(3))            # debugprobe rounds the clock down, never up
        clean(p)


def test_nothing_in_the_socket():
    """No board: every answer is 'none', not something made of noise; and the wires stand still."""
    with probe.Probe(target=None) as p:
        assert p.dap(2, 1) == b"\x01"
        for bits, data in ((56, b"\xff" * 7), (16, b"\x9e\xe7"), (56, b"\xff" * 7), (8, b"\0")):
            assert p.dap(0x12, bits, *data) == b"\0"
        assert p.transfer((False, True, probe.DP_IDR))[:2] == (0, probe.NONE)
        p.disconnect()
        p.run(0.002)
        clean(p)


@pytest.mark.parametrize("pull", CORNERS)
def test_the_wires_with_no_debugger(pull):
    """Before a debugger has ever connected debugprobe leaves its pads as the reset left them, pulled down; afterwards with no pull at all. The buffer's
    input must be high or low all the same."""
    with probe.Probe(target=None, pull=pull) as p:
        k = p.nl.of(NL.CHIP).index(p.ref)
        p.run(0.05)
        assert p.volts("PRB%d_J_SWDIO" % k) > 2.0 and p.volts("PRB%d_SWDI" % k) > 3.0, p.volts("PRB%d_J_SWDIO" % k)
        assert p.volts("PRB%d_J_TX" % k) > 3.0 and p.volts("PRB%d_RX" % k) > 3.0        # a UART's wires rest high
        assert p.dap(2, 1) == b"\x01"
        p.disconnect()
        p.run(0.01)
        assert p.volts("PRB%d_J_SWDIO" % k) > 3.0 and p.volts("PRB%d_SWDI" % k) > 3.0
        clean(p)


# ---- the UART beside it
@pytest.mark.parametrize("n, baud", [(1, 115200), (2, 115200), (1, 9600), (1, 1000000)])
def test_the_uart_through_a_probe(n, baud):
    with probe.Probe(n, target=None) as p:
        p.control(0x21, 0x20, 0, p.cdc, baud.to_bytes(4, "little") + bytes([0, 0, 8]))
        p.run(0.005)
        t = p.terminal(float(baud), chip=p.ref, tx=4, rx=5)
        p.run(0.002)
        p.send("to the board, 0123456789", end="\r\n")
        p.run(0.005 + 400 / baud)
        assert p.term_take(t) == b"to the board, 0123456789\r\n"
        p.term_send(t, b"and back: \x00\x55\xaa\xff\r\n")
        p.run(0.005 + 400 / baud)
        p.more()
        assert p.rx == b"and back: \x00\x55\xaa\xff\r\n", p.rx
        assert abs(p.lib.chip_uart_baud(1) / baud - 1) < 0.005 and abs(1e9 / p.lib.emu_term_bit_ns(t.encode()) / baud - 1) < 0.03
        clean(p)


# ---- what the controller's program does to a probe: firmware/src/board.c, probe_restart()
def restart(p, to_bootloader, held_ms=20.0):
    run, boot = p.controller("PRB%d_RUN" % p.nl.of(NL.CHIP).index(p.ref)), p.controller("PRB_BOOT_N")
    if to_bootloader:
        p.lib.emu_blank_pin(boot, 1)
    p.lib.emu_blank_pin(run, 1)
    p.run(0.002)
    p.lib.emu_blank_pin(run, 0)
    if to_bootloader:
        p.run(held_ms / 1000)
        p.lib.emu_blank_pin(boot, 0)
    p.until(lambda: p.lib.emu_usb_state() != 3, 0.5, 0.001)
    p.boot()
    return p.names["product"]


@pytest.mark.parametrize("n", [1, 2])
@pytest.mark.parametrize("pull", CORNERS)
def test_the_controller_sends_a_probe_to_its_bootloader_and_back(n, pull):
    """:PROBe:BOOT and :PROBe:RESet, with the real ROM in the probe. The ROM looks at the boot pin between 1 and 3 ms after RUN has risen (here, where the
    chip is taken to start in half a millisecond: its data sheet names no time); the controller holds it for 20."""
    with probe.Probe(n, boot_rom=True, pull=pull, target=None) as p:
        assert p.names["product"] == "Debug Probe (CMSIS-DAP)"
        assert restart(p, True) == "RP2350 Boot"
        assert restart(p, False) == "Debug Probe (CMSIS-DAP)"
        assert restart(p, True, 0.3) == "Debug Probe (CMSIS-DAP)"          # so short a hold is not seen: this test can tell
        assert restart(p, True, 5) == "RP2350 Boot"                         # a quarter of the time is enough
        clean(p, rom=True)


# ---- faults: each has to be noticed
def no_session(p):
    try:
        session(p)
    except (AssertionError, probe.emu.Stopped, TimeoutError):
        return True
    return bool(p.about())


FAULTS = {
    "SWCLK and SWDIO": lambda n: n.swap("U350.16", "U350.18"),
    "the buffer's output on the pin that drives": lambda n: n.swap("U350.17", "U350.18"),
    "the SWDIO socket's two wires": lambda n: n.swap("J350.1", "J350.3"),
    "no buffer on the way back": lambda n: n.remove("U351"),
    "SWDIO behind 100 k": lambda n: n.change("R356", "100k"),
    "SWDIO held up by 100 k only": lambda n: n.change("R359", "100k"),
    "the probe's data wires crossed": lambda n: n.swap("U350.51", "U350.52"),
}


@pytest.mark.parametrize("what", FAULTS)
def test_a_wire_planted_wrong_is_noticed(what):
    nl = NL.Netlist()
    FAULTS[what](nl)
    try:
        p = probe.Probe(netlist=nl, pull=CORNERS[0])
    except (probe.emu.Stopped, AssertionError):
        return                                      # it does not even appear on USB, or its wires come to the wrong pins of the socket
    with p:
        assert no_session(p)


def test_the_uart_s_wires_planted_wrong_are_noticed():
    nl = NL.Netlist()
    nl.swap("U350.7", "U350.8")
    with probe.Probe(netlist=nl, target=None) as p:
        try:
            t = p.terminal(115200.0, chip=p.ref, tx=4, rx=5)
        except AssertionError:
            return
        p.send("x" * 8)
        p.run(0.01)
        assert p.term_take(t) != b"x" * 8 + b"\n" or p.about()


def test_debugprobe_as_raspberry_pi_has_it_reads_nothing():
    """Without boards/benchpower_probe.c: the pin behind the buffer has its input off, as every pad of an RP2350 has after a reset, and no board answers.
    This is what the probes' program was until 2026-12-24, and what this file is there to notice."""
    with probe.Probe(elf=probe.elf(ours=False)) as p:
        assert "benchpower_probe_pins" not in subprocess.run(["arm-none-eabi-nm", probe.elf(ours=False)], capture_output=True, text=True, check=True).stdout
        with pytest.raises(probe.emu.Stopped, match="acknowledge"):
            p.connect()
        assert p.seen(0) >= 1                       # the board did answer: it is the probe that does not hear
