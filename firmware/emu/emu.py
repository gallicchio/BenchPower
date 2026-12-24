"""emu.py (BenchRF's, for this board): the board as a whole: the program that was compiled for the RP2354A, on the wiring of KiCad's netlist.

    with Emu() as e:                    # powered up, started, enumerated, its serial port open
        e.ask("*IDN?")
        e.findings()

`python3 firmware/emu/emu.py` starts one, asks a few things and prints what it has found."""
import ctypes as ct
import glob
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import netlist as NL                                                    # noqa: E402

ROOT = NL.ROOT
DEPS = os.path.join(ROOT, "firmware", ".deps")
TEST, FSRC = os.path.join(ROOT, "firmware", "test"), os.path.join(ROOT, "firmware", "src")
SRC = ["cpu.c", "chip.c", "usb.c", "board.c", "parts.c", "core.c", os.path.join(TEST, "board_model.c"), os.path.join(FSRC, "board_tables.c")]
ELF = os.environ.get("BENCHPOWER_ELF", os.path.join(ROOT, "firmware", "build", "benchpower.elf"))
TICKS = 12_000_000_000
GPIO_PIN = [2, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 15, 16, 17, 18, 19, 27, 28, 29, 31, 32, 33, 34, 35, 36, 37, 40, 41, 42, 43]     # RP2354A in QFN-60, data sheet 1.2.1.1


class Stopped(Exception):
    """The emulation cannot go on: what a debugger on the real board would find it stuck at."""


def build():
    if os.environ.get("BENCHPOWER_EMU_SO"):                                # a library that stays as it is while the sources are worked on
        return os.environ["BENCHPOWER_EMU_SO"]
    so = os.path.join(DEPS, "emu.so")
    dep = [os.path.join(HERE, f) for f in SRC] + glob.glob(os.path.join(HERE, "*.h")) + glob.glob(os.path.join(TEST, "*.h")) + glob.glob(os.path.join(FSRC, "*.h"))
    if not os.path.exists(so) or any(os.path.getmtime(d) > os.path.getmtime(so) for d in dep):
        subprocess.run(["gcc", "-O2", "-g", "-fPIC", "-shared", "-Wall", "-Wextra", "-Wno-unused-function", "-fwrapv", "-fno-strict-aliasing", "-I.", "-I" + TEST, "-I" + FSRC, *SRC, "-lm", "-o",
                        so + ".new"], cwd=HERE, check=True)
        os.replace(so + ".new", so)
    return so


def frozen():
    """A copy of the library as it is now, for a run of many processes: none of them builds it again, or meets it half built, when a source changes. Give
    its name to them as BENCHPOWER_EMU_SO."""
    import atexit
    import shutil
    import tempfile
    f = tempfile.NamedTemporaryFile(suffix=".so", delete=False)
    f.close()
    shutil.copyfile(build(), f.name)
    atexit.register(lambda: os.path.exists(f.name) and os.unlink(f.name))
    return f.name


def load():
    """A library of its own for every board: its state is in its variables."""
    import shutil
    import tempfile
    f = tempfile.NamedTemporaryFile(suffix=".so", delete=False)
    shutil.copyfile(build(), f.name)
    lib = ct.CDLL(f.name)
    os.unlink(f.name)
    d, i, s, p, u64 = ct.c_double, ct.c_int, ct.c_char_p, ct.c_void_p, ct.c_uint64
    for name, res, args in [
            ("emu_memory", p, [i]), ("emu_net", i, [s, d]), ("emu_res_set", None, [i, d]), ("emu_res", None, [i, i, d]), ("emu_cap", None, [i, i, d]), ("emu_device", None, [i, i, i, d, d]), ("emu_part", None, [i, s, p, i]), ("emu_tag", None, [i, i]),
            ("emu_stiff", None, [i]), ("emu_run", i, [u64]), ("emu_now", u64, []), ("emu_volts", d, [i]), ("emu_find_net", i, [s]), ("emu_reg", ct.c_uint32, [i]), ("emu_instructions", u64, []),
            ("emu_finding", i, [i, s, s, p, p]), ("emu_usb_control", None, [s, s]), ("emu_usb_control_data", i, [p]), ("emu_usb_send", None, [s, i]), ("emu_usb_take", i, [p, i]), ("emu_usb_way", s, []),
            ("emu_part_level", i, [i, i, i]), ("emu_part_volts", d, [i, i, i]), ("emu_led_ns", d, [i]), ("chip_unmodelled", i, [i, p, p]), ("chip_hz", ct.c_uint32, [i]), ("chip_spi_hz", ct.c_uint32, [i]), ("chip_clock_out", d, []),
            ("emu_push", None, [i, i]), ("emu_plug", None, [i, i]), ("emu_term", i, [s, i, i, d]), ("emu_term_send", None, [s, s, i]), ("emu_term_take", i, [s, p, i]), ("emu_term_bit_ns", d, [s]), ("emu_term_low", None, [s, d]), ("chip_uart_baud", d, [i]), ("emu_usb_second", None, [i, i]), ("emu_usb_send2", None, [s, i]), ("emu_usb_got2", i, []), ("emu_usb_take2", i, [p, i]),
            ("emu_swd", i, [s, i, i, d]), ("emu_swd_seen", d, [s, i]), ("emu_swd_word", ct.c_uint32, [s, i]), ("emu_blank_pin", None, [i, i]), ("emu_side", s, [s]), ("emu_bus_time", u64, [i, i]), ("emu_rd32", ct.c_uint32, [ct.c_uint32]), ("emu_wr32", None, [ct.c_uint32, ct.c_uint32])]:
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    return lib


def elf_segments(path):
    """(load address, bytes) of a 32-bit little-endian ELF."""
    b = open(path, "rb").read()
    phoff, phn = int.from_bytes(b[28:32], "little"), int.from_bytes(b[44:46], "little")
    for k in range(phn):
        w = [int.from_bytes(b[phoff + 32 * k + 4 * j:phoff + 32 * k + 4 * j + 4], "little") for j in range(8)]
        if w[0] == 1 and w[4]:
            yield w[3], b[w[1]:w[1] + w[4]]


class Emu:
    def __init__(self, netlist=None, elf=ELF, boot_rom=False, blank=False, flip=0, start=True, pull=None, runs=None):
        """runs: the RP2354A whose program this is, if not the controller's: a probe. The controller is then a chip with nothing in it."""
        self.nl = netlist or NL.Netlist()
        self.runs, self.elf = runs, elf
        self.lib = load()
        self.lib.emu_init()
        ct.c_int.in_dll(self.lib, "chip_boot_rom").value = int(boot_rom)
        if pull:                                                        # the chip's pull-ups and pull-downs, ohms
            ct.c_double.in_dll(self.lib, "corner_pull").value = pull
        self.notes = []                                                 # what the wiring itself shows, before anything runs
        self.rx = b""
        self.wire()
        rom = os.path.join(DEPS, "bootrom.bin")
        if os.path.exists(rom):
            self.poke_rom(open(rom, "rb").read())
        elif not blank:
            self.notes.append(("setup", "no boot ROM image: see README.md"))
        if not blank:
            for at, data in elf_segments(elf):
                ct.memmove(self.lib.emu_memory(1) + at - 0x10000000, data, len(data))
        self.lib.emu_plug(1, flip)
        if start:
            self.boot()

    def poke_rom(self, data):
        ct.memmove(self.lib.emu_memory(0), data, len(data))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self.lib:
            handle, self.lib = self.lib._handle, None
            import _ctypes
            _ctypes.dlclose(handle)

    # ---- the wiring
    def wire(self):
        nl, lib = self.nl, self.lib
        nl.index()
        res, cap, unknown = nl.passive()
        for r in unknown:
            self.notes.append(("no model", "%s (%s) has no model" % (r, nl.value[r])))
        length = track_lengths()
        nets = sorted(set(nl.at) | {n for t in nl.extra for n in t[:2]})
        self.net = {n: lib.emu_net(n[:39].encode(), 5.0 * len(nl.at.get(n, ())) + 0.12 * length.get(n, 10.0)) for n in nets}       # pF: 5 a pin, 1.2 a cm (estimates)
        for a, b, x in res:
            lib.emu_res(self.net[a], self.net[b], x)
        for a, b, x in cap:
            lib.emu_cap(self.net[a], self.net[b], x)
        for a, b, g, at, ohm in nl.devices():
            lib.emu_device(self.net[a], self.net[b], self.net[g] if g else -1, at, ohm)
        for kind, pins in NL.SUPPLY_OUT.items():
            for r in nl.of(kind):
                for p in pins:
                    self.stiff(nl.pins[r].get(str(p)), res, set())
        self.stiff(nl.pins[nl.of(NL.USBC)[0]].get("A4"), res, set())
        self.parts, n_parts = {}, 0
        chips = nl.of(NL.CHIP)
        me = self.runs or chips[0]
        order = [(k, r) for k in range(1, 29) if k not in (NL.PROBE,) for r in ([me] if k == NL.CHIP else self.leds() if k == NL.LED else nl.of(k))]
        order += [(NL.PROBE, r) for r in chips[1:] if r != me] + [(NL.BLANK, r) for r in chips[:1] if r != me]
        for kind, r in order:
            n = nl.kind(r)[1]
            names = n if isinstance(n, list) else [str(k) for k in range(n + 1)]
            arr = (ct.c_int * len(names))(*[self.net.get(nl.pins[r].get(p), -1) if p else -1 for p in names])
            for p in nl.pins[r]:
                if p not in names and kind not in (NL.USBC, NL.USBA, NL.QWIIC):
                    self.notes.append(("no model", "%s has a pin %s that its data sheet does not have" % (r, p)))
            lib.emu_part(kind, r.encode(), arr, len(names))
            tag = self.tag_of(kind, r)
            if tag is None:
                self.notes.append(("wiring", "%s: which outlet or port it belongs to is not to be told from its nets" % r))
            lib.emu_tag(n_parts, tag or 0)
            self.parts[r] = n_parts
            n_parts += 1
        lib.emu_build()
        lib.parts_ready()

    def tag_of(self, kind, r):
        """Which outlet, monitor or port a part serves, by the jack that its wires come to: the names of the jacks' nets are the only names looked at."""
        nl, p = self.nl, self.nl.pins[r]
        outlets = ["VBUS%d" % n for n in range(1, 9)] + ["OUT%d" % n for n in range(1, 9)] + ["SUP%d" % n for n in range(1, 5)] + ["5V", "12V"]
        at = lambda net: outlets.index(net) if net in outlets else None
        if kind == NL.FUSE:
            o = at(nl.past_shunt(p["6"]))
            return o if o is None or p["5"] in ("5V", "12V") else o + 16
        if kind == NL.MON:
            sense = {p["9"], p["10"]}
            if nl.past_shunt(p["10"]) != p["9"]:
                self.notes.append(("wiring", "%s: there is no shunt between IN+ and IN-" % r))
            return at(p["8"]) if p["8"] in sense else None
        if kind == NL.CONV:
            o = at(p["13"])
            return None if o is None else o - 16
        if kind in (NL.EXP, NL.EXP9539):
            return sorted(nl.of(NL.EXP) + nl.of(NL.EXP9539), key=lambda x: (len(x), x)).index(r)
        if kind == NL.DATA:
            m = re.fullmatch(r"J(\d)_DP", p["A2"])
            return int(m[1]) - 1 if m else None
        if kind in (NL.USBC, NL.USBA):
            v = p.get("A4", p.get("1"))
            return at(v) if v in outlets else 0 if v == "PC_VBUS" else None
        return 0

    def leds(self):
        """The lights in the order of their data line."""
        nl = self.nl
        by_in = {nl.pins[r].get("3"): r for r in nl.of(NL.LED)}
        outs = {nl.pins[r].get("1") for r in nl.of(NL.LED)}
        order = [r for n, r in by_in.items() if n not in outs][:1]
        while order and nl.pins[order[-1]].get("1") in by_in and by_in[nl.pins[order[-1]]["1"]] not in order:
            order.append(by_in[nl.pins[order[-1]]["1"]])
        return order + [r for r in nl.of(NL.LED) if r not in order]

    def stiff(self, net, res, seen):
        if net is None or net in ("GND", "PC_GND") or net in seen:
            return
        seen.add(net)
        self.lib.emu_stiff(self.net[net])
        for a, b, x in res:
            if x < 2 and net in (a, b):
                self.stiff(b if a == net else a, res, seen)

    # ---- time
    @property
    def us(self):
        return self.lib.emu_now() / 12000

    def run(self, seconds):
        if not self.lib.emu_run(int(seconds * TICKS)):
            why = ct.string_at(ct.addressof(ct.c_char.in_dll(self.lib, "stop_why"))).decode()
            raise Stopped(why + self.where())

    def where(self):
        pcs = [self.lib.emu_reg(15), self.lib.emu_reg(14)]
        r = subprocess.run(["/usr/bin/arm-none-eabi-addr2line", "-f", "-s", "-p", "-e", self.elf, *("%x" % p for p in pcs)], capture_output=True, text=True)
        return " [%s]" % "; called from ".join(r.stdout.split("\n")[:2])

    def until(self, what, seconds, step=0.0002):
        end = self.us + seconds * 1e6
        while not what():
            if self.us >= end:
                return False
            self.run(step)
        return True

    # ---- the host's side of USB
    def boot(self):
        if not self.until(lambda: self.lib.emu_usb_state() == 3, 6, 0.001):
            raise Stopped("no USB device appears within 6 s (12V %.2f V, 3V3 %.2f V, state %d; %s)%s" % (self.volts("12V"), self.volts("3V3"), self.lib.emu_usb_state(), self.lib.emu_usb_way().decode(), self.where()))
        self.enumerate()

    def control(self, kind, request, value=0, index=0, data=b"", length=0, may_fail=False):
        n = length if kind & 0x80 else len(data)
        setup = bytes([kind, request, value & 255, value >> 8, index & 255, index >> 8, n & 255, n >> 8])
        self.lib.emu_usb_control(setup, data)
        if not self.until(lambda: self.lib.emu_usb_control_done(), 6):
            raise Stopped("a USB control transfer does not end")
        r = self.lib.emu_usb_control_done()
        if r != 1:
            if may_fail:
                return None
            raise Stopped("USB request %02x %02x %04x: %s" % (kind, request, value, {2: "stalled", 3: "no answer in 5 s"}[r]))
        buf = (ct.c_ubyte * 1024)()
        got = self.lib.emu_usb_control_data(buf)
        return bytes(buf[:got])

    def string(self, k):
        d = self.control(0x80, 6, 0x300 | k, 0x409, length=255)
        return d[2:d[0]].decode("utf-16-le")

    def enumerate(self):
        """As Linux and Windows do it: 64 bytes of the device descriptor, reset, address, all descriptors, the configuration, the line."""
        self.control(0x80, 6, 0x100, length=64)
        self.lib.emu_usb_bus_reset()
        self.until(lambda: self.lib.emu_usb_state() == 3, 1)
        self.run(0.02)
        self.control(0, 5, 7)
        self.run(0.003)
        self.device = self.control(0x80, 6, 0x100, length=18)
        total = self.control(0x80, 6, 0x200, length=9)
        self.config = self.control(0x80, 6, 0x200, length=total[2] | total[3] << 8)
        self.names = {k: self.string(self.device[j]) for k, j in (("vendor", 14), ("product", 15), ("serial", 16)) if self.device[j]}
        self.interfaces, ep, k, cur = [], {}, 0, None
        while k < len(self.config):
            d = self.config[k:k + self.config[k]]
            if d[1] == 4:
                cur = {"number": d[2], "class": tuple(d[5:8]), "in": [], "out": []}
                self.interfaces.append(cur)
            elif d[1] == 5:
                cur["in" if d[2] & 0x80 else "out"].append((d[2] & 15, d[3] & 3))
            k += self.config[k]
        self.control(0, 9, self.config[5])
        if not any(i["class"][0] == 10 for i in self.interfaces):       # the boot ROM's drive
            disk = next(i for i in self.interfaces if i["class"][0] == 8)
            self.lib.emu_usb_endpoints(disk["in"][0][0], disk["out"][0][0], 0)
            self.tag = 0
            return
        cdc = next(i for i in self.interfaces if i["class"][0] == 10)
        for dap in (i for i in self.interfaces if i["class"][0] == 255 and i["in"] and i["out"]):      # a probe's CMSIS-DAP, version 2
            self.lib.emu_usb_second(dap["in"][0][0], dap["out"][0][0])
        ctl = next(i for i in self.interfaces if i["class"][:2] == (2, 2))
        self.cdc = ctl["number"]
        self.lib.emu_usb_endpoints(cdc["in"][0][0], cdc["out"][0][0], ctl["in"][0][0])
        self.control(0x21, 0x20, 0, self.cdc, bytes([0x00, 0xc2, 1, 0, 0, 0, 8]))
        self.dtr(True)

    def dtr(self, on):
        self.control(0x21, 0x22, 3 if on else 0, self.cdc)

    # ---- the drive of the boot ROM: SCSI over bulk-only transport
    def scsi(self, cdb, out=b"", want=0, seconds=5):
        self.tag += 1
        cbw = b"USBC" + self.tag.to_bytes(4, "little") + (len(out) or want).to_bytes(4, "little") + bytes([0 if out else 0x80, 0, len(cdb)]) + bytes(cdb).ljust(16, b"\0")
        self.lib.emu_usb_send(cbw, 31)
        if out:
            self.until(lambda: not self.lib.emu_usb_unsent(), seconds)      # a transfer of its own: its packets do not join the first one's
            self.lib.emu_usb_send(out, len(out))
        data = self.bytes(want, seconds) if want else b""
        csw = self.bytes(13, seconds)
        assert csw[:4] == b"USBS" and csw[4:8] == self.tag.to_bytes(4, "little") and csw[12] == 0, csw
        return data

    def sectors(self, lba, n=1):
        return self.scsi([0x28, 0, *lba.to_bytes(4, "big"), 0, *n.to_bytes(2, "big")], want=512 * n)

    def write_sectors(self, lba, data):
        self.scsi([0x2a, 0, *lba.to_bytes(4, "big"), 0, *(len(data) // 512).to_bytes(2, "big")], out=data)

    def copy_uf2(self, elf, family=0xe48bff59):
        """What copying a .uf2 onto the drive does: its blocks are written somewhere among the drive's sectors."""
        pages = {}
        for at, data in elf_segments(elf):
            for k, x in enumerate(data):
                pages.setdefault((at + k) & ~255, bytearray(b"\xff" * 256))[(at + k) & 255] = x
        w, blocks = (lambda *v: b"".join(x.to_bytes(4, "little") for x in v)), []
        for k, (at, d) in enumerate(sorted(pages.items())):
            blocks.append(w(0x0a324655, 0x9e5d5157, 0x2000, at, 256, k, len(pages), family) + bytes(d).ljust(476, b"\0") + w(0x0ab16f30))
        for k in range(0, len(blocks), 32):
            try:
                self.write_sectors(1000 + k, b"".join(blocks[k:k + 32]))
            except TimeoutError:
                if k + 32 < len(blocks):
                    raise                                               # after the last block the ROM may be gone before it says so
        return len(blocks)

    def unplug(self):
        self.lib.emu_plug(0, 0)

    def plug(self, flip=0):
        self.lib.emu_plug(1, flip)

    # ---- the serial port
    def send(self, line, end="\n"):
        data = (line + end).encode()
        self.lib.emu_usb_send(data, len(data))

    def more(self):
        n = self.lib.emu_usb_got()
        if n:
            b = (ct.c_ubyte * n)()
            self.lib.emu_usb_take(b, n)
            self.rx += bytes(b)
        return n

    def line(self, seconds=20):
        end = self.us + seconds * 1e6
        while b"\n" not in self.rx:
            if not self.more():
                if self.us > end:
                    raise TimeoutError("no answer in %g s; the board has sent %r%s" % (seconds, self.rx, self.where()))
                self.run(0.0002)
        out, self.rx = self.rx.split(b"\n", 1)
        return out.decode()

    def bytes(self, n, seconds=20):
        end = self.us + seconds * 1e6
        while len(self.rx) < n:
            if not self.more():
                if self.us > end:
                    raise TimeoutError("%d of %d bytes in %g s" % (len(self.rx), n, seconds))
                self.run(0.0002)
        out, self.rx = self.rx[:n], self.rx[n:]
        return out

    def ask(self, line, seconds=20):
        self.send(line)
        return self.line(seconds)

    # ---- what is plugged into a three-pin socket
    def socket_at(self, chip, gpio):
        """The socket, and its pin, that a GPIO of a chip comes to: on the same net, or through one resistor or one buffer."""
        nl, net = self.nl, self.nl.pins[chip][str(GPIO_PIN[gpio])]
        nets = {net}
        for r, p in nl.at.get(net, ()):
            if re.match(r"R\d", r):
                nets.add(nl.pins[r]["2" if p == "1" else "1"])
            elif nl.kind(r)[0] == NL.LVBUF and p == "4":
                nets.add(nl.pins[r]["2"])
        for n in nets:
            for r, p in nl.at.get(n, ()):
                if nl.kind(r)[0] == NL.SOCKET3 and p in "123":
                    return r, int(p)
        raise AssertionError("GPIO %d of %s comes to no socket" % (gpio, chip))

    def terminal(self, baud=115200.0, chip=None, tx=28, rx=29):
        """A serial terminal in the socket of a chip's UART (the controller's debug UART, if nothing else is said). Returns the socket."""
        chip = chip or self.nl.of(NL.CHIP)[0]
        (a, hears), (b, sends) = self.socket_at(chip, tx), self.socket_at(chip, rx)
        assert a == b, "the UART's two wires come to two sockets, %s and %s" % (a, b)
        assert self.lib.emu_term(a.encode(), sends, hears, baud)
        return a

    def term_send(self, ref, data):
        self.lib.emu_term_send(ref.encode(), data, len(data))

    def term_take(self, ref):
        b = (ct.c_ubyte * 65536)()
        return bytes(b[:self.lib.emu_term_take(ref.encode(), b, 65536)])

    # ---- looking
    def volts(self, net):
        return self.lib.emu_volts(self.net[net])

    def watch(self, *nets):
        for n in nets:
            self.lib.emu_watch(self.net[n], 1)

    def wave(self):
        """What the watched nets did since the last call: (us, net, volts), at the moment when the last input on the net saw it."""
        class Move(ct.Structure):
            _fields_ = [("t", ct.c_uint64), ("net", ct.c_int), ("v", ct.c_float)]
        buf, names = (Move * 65536)(), {k: n for n, k in self.net.items()}
        return [(m.t / 12000, names[m.net], m.v) for m in buf[:self.lib.emu_moves(buf, 65536)]]

    def findings(self):
        out, k = list(self.notes) + [], 0
        kind, text, n, first = ct.create_string_buffer(24), ct.create_string_buffer(200), ct.c_uint32(), ct.c_double()
        while self.lib.emu_finding(k, kind, text, ct.byref(n), ct.byref(first)):
            out.append((kind.value.decode(), text.value.decode(), n.value, first.value))
            k += 1
        return out

    def variable(self, name, kind=ct.c_int):
        return kind.in_dll(self.lib, name)

    def unmodelled(self):
        out, a, n, k = [], ct.c_uint32(), ct.c_uint32(), 0
        while rw := self.lib.chip_unmodelled(k, ct.byref(a), ct.byref(n)):
            out.append((chr(rw), "%08x" % a.value, n.value))
            k += 1
        return out


_lengths = None


def track_lengths():
    """Millimetres of track in each net, from the board file, for the nets' capacitance."""
    global _lengths
    if _lengths is None:
        path, cache = os.path.join(ROOT, "hardware", "BenchPower.kicad_pcb"), os.path.join(DEPS, "emu_lengths.json")
        if not os.path.exists(cache) or os.path.getmtime(cache) < os.path.getmtime(path):
            import math
            import re
            out, text = {}, open(path).read()
            for m in re.finditer(r'\(segment\s+\(start ([-\d.]+) ([-\d.]+)\)\s+\(end ([-\d.]+) ([-\d.]+)\).*?\(net (?:\d+ )?"?([^")]*)"?\)', text, re.S):
                n = m[5].lstrip("/")
                out[n] = out.get(n, 0) + math.hypot(float(m[3]) - float(m[1]), float(m[4]) - float(m[2]))
            with open("%s.%d" % (cache, os.getpid()), "w") as g:             # whole or not at all: eight processes ask for it at one time
                json.dump(out, g)
            os.replace(g.name, cache)
        _lengths = json.load(open(cache))
    return _lengths


if __name__ == "__main__":
    import time
    t = time.time()
    e = Emu(start=False)
    try:
        e.boot()
        print("up after %.3f s, %.0f MIPS" % (e.us / 1e6, e.lib.emu_instructions() / 1e6 / (time.time() - t)))
        print(e.names, [i["class"] for i in e.interfaces])
        for q in sys.argv[1:] or ["*IDN?", "*TST?", ":SYSTem:ERRor?", ":PORT? 1", ":MEASure:INput? 3", ":SYSTem:TEMPerature?"]:
            e.send(q)
            print(q, "->", e.line() if "?" in q else e.ask(":SYSTem:ERRor?"))
    except (Stopped, TimeoutError) as x:
        print("STOPPED at %.3f s: %s" % (e.us / 1e6, x))
    for f in e.findings():
        print(f)
    print("unmodelled:", e.unmodelled())
    print("%.1f s of the board in %.1f s" % (e.us / 1e6, time.time() - t))
