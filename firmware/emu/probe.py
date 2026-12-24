"""One of the board's two debug probes as the emulated chip: Raspberry Pi's debugprobe at U350's or U400's pins, the controller beside it with nothing in it.

The emulated chip has one processor and debugprobe wants two, so what runs here is a copy with FreeRTOS told of one (`build.probe(one_core=True)`): the same
sources otherwise, and the same pins. What the PC does is CMSIS-DAP version 2 on the probe's bulk end points, as openocd does it; what is in the SWD socket
is parts.c's debug port with a little memory behind it.

    python3 firmware/emu/probe.py           one probe, a board on it, and what was seen
"""
import ctypes as ct
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
sys.dont_write_bytecode = True
import emu                                                              # noqa: E402
import netlist as NL                                                    # noqa: E402

OK, WAIT, FAULT, NONE = 1, 2, 4, 7
# Known, and left: when a debugger disconnects, debugprobe lets every wire go, as CMSIS-DAP asks, and takes the pulls off. SWDIO has the board's 10 k. SWCLK
# has nothing, as on Raspberry Pi's own probe, and with no board in the socket the probe's pad is an input that nobody drives until the next session. Nothing
# reads it. On an RP2350 of revision A2 such a pad settles near 2.2 V and sources some 120 uA (data sheet, RP2350-E9); a board in the socket holds the wire.
KNOWN = "_SWCLK): nothing drives this input"
DP_IDR, DP_ABORT, DP_CTRL, DP_SELECT, DP_RDBUFF = 0x0, 0x0, 0x4, 0x8, 0xc
AP_CSW, AP_TAR, AP_DRW, AP_IDR = 0x00, 0x04, 0x0c, 0xfc


ELFS = {}


def elf(ours=True):
    """The one-core copy, built if it is not there. None: debugprobe was never fetched (python3 firmware/build.py --probe does that).
    ours=False: without boards/benchpower_probe.c, as Raspberry Pi has it."""
    import build
    if not os.path.exists(os.path.join(build.HERE, ".deps", "debugprobe", ".complete")):
        return None
    if ours not in ELFS:
        ELFS[ours] = build.probe(one_core=True, board_file=ours)
    return ELFS[ours]


class Probe(emu.Emu):
    def __init__(self, n=1, target=20.0, **more):
        """target: a board in the SWD socket that answers so many ns after the clock (an estimate); None: nothing in it."""
        nl = more.pop("netlist", None) or NL.Netlist()
        self.ref = nl.of(NL.CHIP)[n]
        super().__init__(netlist=nl, elf=more.pop("elf", None) or elf(), runs=self.ref, **more)
        (self.swd, self.clk), (swd, self.dio) = self.socket_at(self.ref, 12), self.socket_at(self.ref, 14)
        assert swd == self.swd, "SWCLK and SWDIO come to two sockets"
        assert (self.clk, self.dio) == (1, 3), "Raspberry Pi's debug connector has SWCLK on pin 1 and SWDIO on pin 3: here they are on %d and %d" % (self.clk, self.dio)
        self.plug_target(target)

    def plug_target(self, ns=20.0):
        self.lib.emu_swd(self.swd.encode(), self.clk, self.dio, -1.0 if ns is None else ns)

    # ---- CMSIS-DAP
    def dap(self, *data, seconds=2):
        """One command, one answer."""
        out = bytes(data)
        self.lib.emu_usb_send2(out, len(out))
        if not self.until(lambda: self.lib.emu_usb_got2(), seconds, 0.00005):
            raise emu.Stopped("no answer to the CMSIS-DAP command %s in %g s%s" % (out.hex(), seconds, self.where()))
        b = (ct.c_ubyte * 64)()
        r = bytes(b[:self.lib.emu_usb_take2(b, 64)])
        assert r[0] == out[0], "command %s, answer %s" % (out.hex(), r.hex())
        return r[1:]

    def info(self, what):
        r = self.dap(0, what)
        return r[1:1 + r[0]]

    def connect(self, khz=1000):
        """What openocd does first: SWD, the clock, a line reset, JTAG to SWD, a line reset, and the identification."""
        assert self.dap(2, 1) == b"\x01", "the probe does not do SWD"
        assert self.dap(0x11, *(1000 * khz).to_bytes(4, "little")) == b"\0"
        assert self.dap(4, 0, 64, 0, 0, 0) == b"\0" and self.dap(0x13, 0) == b"\0"         # no idle clocks, 64 tries on WAIT; one clock of turn-round
        for bits, data in ((56, b"\xff" * 7), (16, b"\x9e\xe7"), (56, b"\xff" * 7), (8, b"\0")):
            assert self.dap(0x12, bits, *data) == b"\0"
        return self.read(False, DP_IDR)

    def disconnect(self):
        assert self.dap(3) == b"\0"

    def transfer(self, *ops):
        """ops: (ap, read, address[, value]); the acknowledge of the last one that was tried, and what was read."""
        out = [5, 0, len(ops)]
        for ap, read, a, *v in ops:
            out += [int(ap) | int(read) << 1 | (a & 0xc)] + (list(v[0].to_bytes(4, "little")) if not read else [])
        r = self.dap(*out)
        return r[0], r[1], [int.from_bytes(r[2 + 4 * k:6 + 4 * k], "little") for k in range((len(r) - 2) // 4)]

    def read(self, ap, a):
        n, ack, v = self.transfer((ap, True, a))
        if ack != OK:
            raise emu.Stopped("SWD read %s %x: acknowledge %d" % ("AP" if ap else "DP", a, ack))
        return v[0]

    def write(self, ap, a, v):
        n, ack, _ = self.transfer((ap, False, a, v))
        if ack != OK:
            raise emu.Stopped("SWD write %s %x: acknowledge %d" % ("AP" if ap else "DP", a, ack))

    def power_up(self):
        self.write(False, DP_ABORT, 0x1e)
        self.write(False, DP_CTRL, 0x50000000)
        assert self.read(False, DP_CTRL) >> 28 == 0xf, "the debug port does not power up"

    def ap(self, a, value=None):
        """A register of the access port, by its whole address."""
        self.write(False, DP_SELECT, a & 0xf0)
        if value is not None:
            return self.write(True, a, value)
        return self.read(True, a)                                       # the probe itself waits for a posted read's answer

    def memory(self, at, words=None, n=1):
        """Words written to the target's memory, or read from it."""
        self.ap(AP_CSW, 0x23000012)
        self.ap(AP_TAR, at)
        if words is not None:
            for w in words:
                self.write(True, AP_DRW, w)
            return None
        return self.transfer(*[(True, True, AP_DRW)] * n)[2]

    def controller(self, net):
        """The controller's GPIO on this net: a test does there what the controller's program would."""
        pins = self.nl.pins[self.nl.of(NL.CHIP)[0]]
        return emu.GPIO_PIN.index(int(next(p for p, n in pins.items() if n == net)))

    def seen(self, what):
        return self.lib.emu_swd_seen(self.swd.encode(), what)

    def about(self):
        """Findings that are the probe's: with nothing in the controller the rest of the board has some of its own."""
        mine = [self.ref] + [r for r in self.nl.pins if any(str(n).startswith("PRB%d_" % (self.nl.of(NL.CHIP).index(self.ref))) for n in self.nl.pins[r].values())]
        return [f for f in self.findings() if (any(f[1].startswith(r + " ") or f[1].startswith(r + ":") for r in mine) or f[0] in ("usb", "chip", "UART")) and KNOWN not in f[1]]


def main():
    with Probe() as p:
        print("USB: %s, %s, serial %s" % (p.names["vendor"], p.names["product"], p.names["serial"]))
        print("CMSIS-DAP: %s, firmware %s, packets of %d" % (p.info(2).decode(), p.info(4).decode(), int.from_bytes(p.info(0xff), "little")))
        print("the board's identification: %08x" % p.connect())
        p.power_up()
        print("its access port: %08x; its processor: %08x" % (p.ap(AP_IDR), p.memory(0xe000ed00)[0]))
        p.memory(0x20000000, [0x12345678, 0x9abcdef0, 0, 0xffffffff])
        print("memory read back:", " ".join("%08x" % w for w in p.memory(0x20000000, n=4)))
        print("answers %d, not understood %d; SWCLK high %.0f ns, low %.0f ns at the shortest" % (p.seen(0), p.seen(1), p.seen(2), p.seen(3)))
        p.disconnect()
        p.run(0.01)
        for n in ("SWCLK", "SWDIO", "SWDI", "TX", "RX"):
            print("  PRB1_%-6s %.2f V" % (n, p.volts("PRB1_" + n)))
        for f in p.about():
            print("  finding:", f)


if __name__ == "__main__":
    main()
