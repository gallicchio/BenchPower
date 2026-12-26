#!/usr/bin/env python3
"""run.py: BenchPower's firmware on the owl board's RP2354A, everything in one go. The image is in the flash already and runs.

    python3 run.py --serial F7B22082918FFAEE                    look, chip, waves, usb, suite, faults: each says ok or DIFFERENT
    python3 run.py --serial ... --only look,chip                some of them
    python3 run.py --emulated                                   the same on the emulated chip, before anybody plugs anything in

It loads nothing and needs no rights beyond the serial port's; with the board's USB node writable it also tries the reset interface. It leaves the chip in the
ROM's bootloader (the last stage does that) and writes results.json and log.txt beside itself, or into --out. Exit code 0: nothing differs."""
import argparse
import cmath
import contextlib
import fcntl
import glob
import hashlib
import json
import math
import os
import statistics
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import owlboard                                                         # noqa: E402

STAGES = ["look", "chip", "waves", "usb", "suite", "faults"]
PINS = dict(MCLK=21, LED=18, SDA_A=0, SCL_A=1, SDA_B=2, SCL_B=3, SDA_1=4, SCL_1=5, SDA_2=6, SCL_2=7, CS1=9, SCK=10, MOSI=11, CS2=12, S0=14, SYNC=25, TX=28)


class Log:
    def __init__(self, out):
        os.makedirs(out, exist_ok=True)
        self.path, self.results, self.different = out, {}, []
        self.f = open(os.path.join(out, "log.txt"), "a")

    def say(self, text):
        print(text, file=sys.__stdout__, flush=True)
        self.f.write(text + "\n")
        self.f.flush()

    def is_(self, name, good, seen, want=""):
        """One point: what was seen, and whether it is what the data sheet, the emulator or the firmware's own numbers let expect."""
        self.results[name] = {"good": bool(good), "seen": seen, "want": want}
        self.say("%-10s %s: %s%s" % ("ok" if good else "DIFFERENT", name, seen, "" if good or want == "" else "   (expected: %s)" % (want,)))
        if not good:
            self.different.append(name)
        self.keep()

    def note(self, name, seen):
        self.results[name] = {"seen": seen}
        self.say("%-10s %s: %s" % ("-", name, seen))
        self.keep()

    def keep(self):
        with open(os.path.join(self.path, "results.json"), "w") as f:
            json.dump(self.results, f, indent=1)


def pitch(runs, about, part=0.02):
    """The frequency of a square wave from samples that are not all evenly spaced (the DMA waits now and then, and an edge is missed where only one sample falls
    on a half): the strongest line of its spectrum near `about`, and not the count of its edges."""
    t, xs = 0.0, []
    for _, o, d in runs:
        xs.append((t + d / 2, d, 1 if o else -1))
        t += d
    def line(f):
        w = 2 * math.pi * f
        return abs(sum(s * (cmath.exp(-1j * w * (m + d / 2)) - cmath.exp(-1j * w * (m - d / 2))) for m, d, s in xs)) / w
    at, step = about, about * part
    while step > about * 2e-6:                                          # each round over 21 places, then finer
        at = max((at + step * k / 10 for k in range(-10, 11)), key=line) if step < 1.5 / t else max((at + k * 0.4 / t for k in range(-int(step * t / 0.4) - 1, int(step * t / 0.4) + 2)), key=line)
        step = min(step / 5, 0.5 / t)
    return at, line(at) / t                                             # and its strength: 0.64 for a square wave of just that frequency


def near(x, want, part):
    return abs(x - want) <= part * abs(want)


# ---- what is there

def look(log, b, expected):
    w, at = b.side("who"), b.side("pins")["pins"]
    log.note("chip", "revision %d, boot ROM %d, up %.1f s, image %s with SDK %s" % (w["chip"], w["rom"], w["up_s"], w["build"], w["sdk"]))
    log.note("the pads' registers before this program", " ".join("%03x" % p[3] for p in at))
    g = w["guard"]
    log.is_("the pads' registers are shut and locked", g["pads"] == 0 and g["lock"] & 3 == 3, g)
    log.is_("a restart opens the lock again", g["lock_before"] == 4 and g["pads_before"] == 0xfc, [g["lock_before"], g["pads_before"]], [4, 0xfc])
    log.is_("clocks, kHz", all(abs(w["khz"][k] - v) <= max(1, v * 1e-4) for k, v in expected["khz"].items()), w["khz"], expected["khz"])
    inover = 3 << 16
    log.is_("every pin has the function, and would have the pad, of the board's firmware",
            all((p[0] & ~inover, p[2]) == (e[0] & ~inover, e[1]) for p, e in zip(at, expected["pins"])), [[hex(p[0]), hex(p[2])] for p in at] if any(
                (p[0] & ~inover, p[2]) != (e[0] & ~inover, e[1]) for p, e in zip(at, expected["pins"])) else "all 30")
    log.is_("it names itself by the chip's number", b.ask("*IDN?") == "Gallicchio,BenchPower,%s,%s" % (w["serial"], expected["version"]), b.ask("*IDN?"))
    rom = b"".join(bytes.fromhex(b.side("rom %d" % k)["rom"]) for k in range(32))
    with open(os.path.join(log.path, "bootrom.bin"), "wb") as f:
        f.write(rom)
    seen = hashlib.sha256(rom).hexdigest()
    log.note("the chip's boot ROM", "%s, git %08x: %s" % (seen, rom_git(rom), "the one that the emulated chip runs" if seen == expected["rom"] else "ANOTHER than the emulated chip's"))
    log.is_("the self test finds nothing, and no error waits", b.ask("*TST?") == "0" and b.ask(":SYSTem:ERRor?").startswith("0,"), "0")


def rom_git(d):
    """The revision that the ROM's own table gives: RP2350 data sheet 5.4.1."""
    p = struct.unpack_from("<H", d, 0x14)[0]
    while p < len(d) - 4:
        code, flags = struct.unpack_from("<HH", d, p)
        if not code:
            break
        if code == 0x5247:                                              # 'GR'
            return struct.unpack_from("<I", d, struct.unpack_from("<H", d, p + 4)[0])[0]
        p += 4 + 2 * bin(flags).count("1")
    return 0


# ---- the chip's own parts

def chip(log, b, expected):
    a = b.side("adc")
    v = [x[0] * 3.3 / 4096 for x in a["adc"]]
    t = 27 - (v[4] - 0.706) / 0.001721                                  # RP2350 data sheet 12.4.6
    log.is_("the converter, one conversion after the other: 96 clocks of 48 MHz and the start", near(a["us_each"], 2.5, 0.04), "%.3f us" % a["us_each"], "2.5, as measured on the first chip")
    log.is_("the chip's thermometer", not b.wire.real or 10 < t < 60, "%.1f C (%.4f V, codes %s)" % (t, v[4], a["adc"][4][1:]), "a room, and a chip a little warmer")
    log.note("the owl's pins at the converter, V", ["%.3f" % x for x in v[:4]])
    k = b.side("keep 10")
    log.is_("a page of settings: erase and write", all(5e3 < x < 4e5 for x in k["us"]) and k["same"], "%.1f to %.1f ms" % (min(k["us"]) / 1e3, max(k["us"]) / 1e3), "the model has 45.4")
    b.do(":HOST:WATCH 77")
    b.side("reboot")
    b.wire.again()
    b._drain()
    log.is_("a setting outlives a restart", b.ask(":HOST:WATCH?") == "77", b.ask(":HOST:WATCH?"), 77)
    w = b.side("who")
    log.is_("a restart that was asked for is no hang", w["hangs"] == 0, w["hangs"], 0)
    b.do(":HOST:WATCH 0")
    log.is_("the debug UART, sent and received inside the chip", b.uart_ask("*IDN?") == b.ask("*IDN?"), "same answer as over USB")
    b.side("burst 400")
    time.sleep(0.1)
    e = [x[0] for x in b.errors()]
    log.is_("400 characters that nobody takes out: said so, and no part done", e == [-360], e, [-360])
    b.side("uart damage")
    b.side("skip 1200")
    e = [x[0] for x in b.errors()]
    log.is_("a break on the wire is damage", e == [-360], e, [-360])
    log.is_("and the UART works again after both", b.uart_ask("*OPC?") == "1", "1")
    # the loop: idle, and with everything on
    b.side("loop")
    b.ask("*OPC?")
    time.sleep(3 if b.wire.real else 0)
    b.side("skip 10") if not b.wire.real else None
    idle = b.side("loop")
    for n in range(1, 9):
        b.do(":PORT %d ON" % n)
        b.do(":OUTPut %d ON" % n)
    for _ in range(200 if b.wire.real else 5):
        b.ask(":MEASure:ALL?")
    busy = b.side("loop")
    log.is_("a round of the main loop, idle", idle["most_us"] < 20000, "%.0f us in the mean, %d at the most" % (idle["mean_us"], idle["most_us"]))
    log.is_("a round with 16 outlets on, under questions", busy["most_us"] < 50000 and busy["gap_us"] < 500000, "%.0f us in the mean, %d at the most; the watchdog (2 s) was fed every %.1f ms at the least"
            % (busy["mean_us"], busy["most_us"], busy["gap_us"] / 1e3))
    log.is_("the firmware's stack", busy["stack"] < 3072, "%d of 4096 bytes" % busy["stack"], "under 3072")
    b.do("*RST")
    w = b.side("counts")
    b.side("qwiic on")
    for n in (1, 2):
        b.do(":QWIic:POWer %d,ON" % n)
        b.ask(":QWIic:SCAN? %d" % n)
        for _ in range(8):
            b.ask(":QWIic:READ? 1,0x44,2,0x07")
    b.do("*RST"), b.errors()
    w = b.side("counts")
    log.is_("the second processor plays a chip on the buses", w["partner"] == b.wire.real, w["partner"], "1 on the real chip, 0 on the emulated one, which has no second processor")
    log.note("a turn of it", "%d ns in the mean (0: there is none); in the model of try_partner.c turns up to 470 ns work" % w["turn_ns"])
    log.is_("every I2C transfer ends as its partner has it: an answer, or none", w["i2c_answered"] == 0 and sum(x[0] for x in w["i2c"][:2 if w["partner"] else 4]) > 100, "%d wrong; %s" % (w["i2c_answered"], w["i2c"]), "0 wrong")
    log.is_("and every byte arrives, both ways", w["i2c_data"] == 0 and (w["i2c"][0][1] > 1000 and w["i2c"][1][1] > 1000 or not w["partner"]), "%d wrong; bytes on the four buses: %s" % (w["i2c_data"], [x[1] for x in w["i2c"]]))
    log.is_("one that nobody answers is given up soon", w["i2c_slow"] == 0, "bus A %d to %d us, bus B %d to %d us" % tuple(w["i2c"][0][3:] + w["i2c"][1][3:]))
    if w["partner"]:
        for bus in "ab":
            x = b.side("row %s 200" % bus)
            log.is_("bus %s: 200 transfers with nothing between them" % bus.upper(), x["ok"] == 200 and x["data"] == 0 and x["starts"] == 400 and x["stops"] == 200, x, "all right, 400 STARTs, 200 STOPs")
        for bus in "ab":
            for wire in ("sda", "scl"):
                x = b.side("stray %s %s" % (bus, wire))["then"]
                log.is_("bus %s comes back after %s was held low" % (bus.upper(), wire.upper()), all(ok for ok, _ in x), x, "[answered, us] of the four transfers after it; all")
            x = b.side("stray %s" % bus)["then"]
            log.is_("bus %s comes back after a START that no STOP followed" % bus.upper(), all(ok for ok, _ in x[1:]), x, "[answered, us] of four transfers; all but the first")
            log.note("and the block had taken the bus for busy", "yes, the first gave up after %d us" % x[0][1] if not x[0][0] else "no: the first was answered in %d us" % x[0][1])
    log.is_("SPI reads ones, inputs read what they are told, open drains are never high", not (w["spi_bits"] or w["pin_level"] or w["drain"]), {k: w[k] for k in ("spi_bits", "pin_level", "drain")}, "all 0")


# ---- what the chip gives to its pads, seen from inside

def waves(log, b, expected):
    late = []

    def see(pin, what, n, every=8):
        dt, runs, l8 = owlboard.waves(b.side("scope %d %s %d %d" % (PINS[pin], what, n, every)))
        if l8 * 1e6 > (40 if every == 8 else 90):                       # it is noticed after a round of the main loop
            late.append("%s %s: %.0f us" % (pin, what, l8 * 1e6))
        return dt, runs

    def driven(runs):                                                   # the middle runs of an output, (level, us)
        return [(o, t * 1e6) for _, o, t in runs][1:-1]

    dt, r = see("MCLK", "none", 16000)
    t = sum(x[2] for x in r[1:-1])
    f, strong = pitch(r, 8e6)
    high = sum(x[2] for x in r[1:-1] if x[1]) / t
    log.is_("the converters' clock at GPIO 21", near(f, 8e6, 1e-3) and strong > 0.25 and 0.4 < high < 0.6 and all(x[0] for x in r), "%.4f MHz (strength %.2f of 0.64), high for %.0f %%" % (f / 1e6, strong, 100 * high), "8 MHz")

    dt, r = see("LED", "leds", 3000)
    d = driven(r)
    bits = [t for o, t in d if o]
    word = "".join("1" if t > 0.48 else "0" for t in bits)
    want = "".join(format(x, "024b") for x in (0x123456, 0xffffff, 0))
    zero, one, low0, low1 = [], [], [], []
    for (o, t), (_, l8) in zip(d[0::2], d[1::2]):
        (one if t > 0.48 else zero).append(t), (low1 if t > 0.48 else low0).append(l8)
    log.is_("three lights: the bits", word == want, "72 as sent" if word == want else word, want)
    s = 0.054                                                           # one sample, us
    log.is_("their times against the WS2812B-2020's sheet", bool(zero and one) and min(zero) > 0.22 - s and max(zero) < 0.38 + s and min(one) > 0.58 - s and max(one) < 1.0 + s and min(low0 + low1) > 0.58 - s
            and max(low0 + low1) < 1.0 + s, "0: high %.2f to %.2f us, 1: %.2f to %.2f, low %.2f to %.2f" % (min(zero), max(zero), min(one), max(one), min(low0 + low1), max(low0 + low1)) if zero and one else "nothing")

    for bus, what, n, least_low, least_high, hz in (("A", "i2ca", 800, 1.3, 0.6, 400e3), ("B", "i2cb", 800, 1.3, 0.6, 400e3), ("1", "qw1", 2000, 4.7, 4.0, 100e3), ("2", "qw2", 2000, 4.7, 4.0, 100e3)):
        every, s = (15, 0.1) if hz == 400e3 else (24, 0.16)               # not oftener: the DMA reads by the bridge that the partner needs
        dt, clk = see("SCL_" + bus, what, n, every)
        _, sda = see("SDA_" + bus, what, n, every)
        d = [(1 - oe, t * 1e6) for oe, _, t in clk][1:-1]                # open drain: driven is low
        lows, highs = [t for o, t in d if not o], [t for o, t in d if o]
        never = not any(oe and o for oe, o, _ in clk + sda)
        cycle = statistics.mean(lows) + statistics.mean(highs) if lows and highs else 0
        # the emulated chip's one processor plays the partner in the waits, and they become uneven
        log.is_("bus %s: an address that nobody answers" % bus, never and lows and highs and min(lows) > least_low - s - (0 if b.wire.real else 0.7) and min(highs) > least_high - s and 1e6 / cycle < hz * 1.01,
                "%d clocks, %.0f kHz, low %.2f us, high %.2f us at the least, never driven high" % (len(lows), 1e3 / cycle if cycle else 0, min(lows or [0]), min(highs or [0])),
                "at most %.0f kHz, low %.1f, high %.1f" % (hz / 1e3, least_low, least_high))
        log.note("bus %s: clocks before it gave up" % bus, "%d (9 is a whole address; the emulated chip gives up after %d)" % (len(lows), expected["i2c_clocks"][what]))

    if b.side("counts")["partner"]:                                     # 0x55 and write, a byte; again 0x55 and read, two bytes: 45 clocks, two STARTs, one STOP
        for bus, what in (("A", "reada"), ("B", "readb")):
            for _ in range(2):
                before = b.side("counts")
                _, clk = see("SCL_" + bus, what, 2200, 15)
                after = b.side("counts")
            d = [(1 - oe, t * 1e6) for oe, _, t in clk][1:-1]
            lows, highs = [t for o, t in d if not o], [t for o, t in d if o]
            log.is_("bus %s: a byte there and two back, with no STOP between" % bus, after["i2c_data"] == before["i2c_data"] and after["i2c_answered"] == before["i2c_answered"] and 45 <= len(lows) <= 47 and highs
                    and min(lows) > 1.2 and min(highs) > 0.5, "%d clocks, low %.2f to %.2f us, high %.2f to %.2f" % (len(lows), min(lows or [0]), max(lows or [0]), min(highs or [0]), max(highs or [0])))
    dt, r = see("SCK", "spi1", 1500)
    d = driven(r)
    up = [t for o, t in d if o]
    span = sum(t for _, t in d)
    log.is_("SPI: 240 clocks for a frame of 30 bytes", len(up) == 240, len(up), 240)
    mean = span / (2 * len(up)) * 2 if up else 0
    log.note("SPI's clock, gaps between bytes included", "%.2f MHz" % (len(up) / span if span else 0))
    for cs, what in (("CS1", "spi1"), ("CS2", "spi2")):
        dt, r = see(cs, what, 1500)
        lows = [t * 1e6 for _, o, t in r if not o]
        log.is_("%s covers its frame" % cs, len(lows) == 1 and lows[0] > span + 1, ["%.1f us" % x for x in lows], "one low, longer than the clocks")
    dt, r = see("TX", "uart", 3000)
    d = driven(r)
    log.is_("the debug UART's bits", len(d) == 9 and all(near(t, 1e6 / 115200, 0.02) for _, t in d), ["%.2f" % t for _, t in d], "nine edges, 8.68 us")
    x = b.side("scope %d sync 200 40" % PINS["SYNC"])                   # not oftener: beside the loop that waits for the timer the DMA lost samples at every 8 clocks
    dt, r, _ = owlboard.waves(x)
    s = dt * 1e6
    lows = [t * 1e6 for _, o, t in r if not o]
    log.is_("the converters' SYNC pulse", len(lows) == 1 and 4 - s < lows[0] < 7, ["%.2f us" % y for y in lows], "5 us, or up to one less: the SDK's wait counts whole microseconds")
    log.note("the whole call by the chip's timer", "%d us" % x["did_us"])
    dt, r = see("S0", "mux", 16000, 20)
    highs = [t * 1e6 for _, o, t in r if o]
    log.is_("a multiplexer's select line waits for its input to settle", len(highs) == 1 and 400 < highs[0] < 450, ["%.0f us" % x for x in highs], "400 us")
    if not b.side("counts")["partner"]:                                 # nobody at the I2C: it waits until its patience ends, long after the last sample
        late = [x for x in late if "i2c" not in x]
    log.is_("the samples came at the rate that was asked for", not late, late or "all in time", "all within 40 us, the slower ones 90")


# ---- the PC's side

def node_of(serial):
    """The board in sysfs, and its node for control transfers."""
    for d in glob.glob("/sys/bus/usb/devices/*/serial"):
        try:
            if open(d).read().strip() == serial:
                d = os.path.dirname(d)
                have = {n: open(os.path.join(d, n)).read().strip() for n in ("busnum", "devnum", "idVendor", "idProduct", "manufacturer", "product", "serial", "speed", "bMaxPower")}
                return d, have.get, "/dev/bus/usb/%03d/%03d" % (int(have["busnum"]), int(have["devnum"]))
        except OSError:                                                 # it is going away while this looks
            pass
    return None, None, None


def control(node, kind, request, value, index, length=0, ms=2000):
    """One control transfer through usbfs: USBDEVFS_CONTROL."""
    import ctypes
    buf = ctypes.create_string_buffer(max(length, 1))
    size = struct.calcsize("BBHHHIP")
    fd = os.open(node, os.O_RDWR)
    try:
        n = fcntl.ioctl(fd, 3 << 30 | size << 16 | ord("U") << 8 | 0, bytearray(struct.pack("BBHHHIP", kind, request, value, index, length, ms, ctypes.addressof(buf))), True)     # a bytearray: the count comes back
    finally:
        os.close(fd)
    return buf.raw[:n]


def usb(log, b, expected):
    w = b.wire
    if w.real:
        d, get, node = node_of(w.serial)
        names = [get(n) for n in ("manufacturer", "product", "serial")]
        log.is_("its names on USB", names == expected["names"][:2] + [w.serial], names, expected["names"][:2])
        log.is_("its descriptors are the emulator's, byte for byte", open(os.path.join(d, "descriptors"), "rb").read().hex() == expected["device"] + expected["config"],
                "%d bytes" % (len(expected["device"] + expected["config"]) // 2))
        log.note("speed, power, drivers", [get("speed"), get("bMaxPower"), [os.path.basename(os.path.realpath(i + "/driver")) if os.path.exists(i + "/driver") else "none"
                                                                            for i in sorted(glob.glob(d + "/*:1.*"))]])
        if os.access(node, os.W_OK):
            bos = control(node, 0x80, 6, 0xf00, 0, 255).hex()
            log.is_("its BOS descriptor, by which Windows finds the reset interface's driver", bos == expected["bos"], bos, expected["bos"])
            ms = control(node, 0xc0, 1, 0, 7, 512).hex()
            log.is_("and what Windows asks for next (MS OS 2.0)", ms == expected["ms_os_20"], "%d bytes" % (len(ms) // 2), expected["ms_os_20"])
        else:
            log.note("control transfers", "left out: %s may not be written" % node)
    took = []
    for _ in range(3000 if w.real else 50):
        t = b._now()
        assert b.ask("*OPC?") == "1"
        took.append((b._now() - t) * 1e3)
    took.sort()
    log.is_("a question and its answer", took[-1] < 200, "%.2f ms in the middle, %.2f for 99 of 100, %.2f at the most, %d of them" % (took[len(took) // 2], took[len(took) * 99 // 100], took[-1], len(took)))
    n = 400
    b.wire.write(b"*IDN?\n" * n) if w.real else b.send("\n".join(["*IDN?"] * n))
    if w.real:
        time.sleep(1)
    first = b.line(60)
    log.is_("%d questions in one piece" % n, all(b.line(60) == first for _ in range(n - 1)) and not b.errors(), "%d equal answers, no error" % n)
    if w.real:                                                          # a program that asks and never reads: the unit must not wait for ever
        os.write(w.fd, b"*IDN?\n" * 300)
        time.sleep(9)
        b._drain()
        while w.read(1.0):
            pass
        b._drain()
        log.is_("a PC that stops reading is given up after a while, and the next one is served", b.ask("*OPC?") == "1", "answers again")
        b.errors()
    b.side("replug 500")
    w.again() if w.real else (w.gone(), w.e.until(lambda: w.e.lib.emu_usb_state() == 3, 5), w.e.enumerate())
    log.is_("unplugged from inside and plugged in again", b.ask("*OPC?") == "1", "back after %.2f s" % w.back_after[-1] if w.real else "back")
    if w.real and os.access(node_of(w.serial)[2] or "/", os.W_OK):
        node = node_of(w.serial)[2]
        fd = os.open(node, os.O_RDWR)
        try:
            fcntl.ioctl(fd, ord("U") << 8 | 20)                         # USBDEVFS_RESET
        except OSError as x:
            log.note("the port's reset", str(x))
        os.close(fd)
        time.sleep(1)
        w.close()
        w.open()
        b._drain()
        log.is_("a reset by the PC in the middle", b.ask("*OPC?") == "1", "answers again")
        try:
            control(node_of(w.serial)[2], 0x21, 2, 0, 2)                # what `picotool reboot -f` sends: into the program
        except OSError as x:                                            # it is gone before it has said yes
            log.note("the request to start again ended with", str(x))
        w.again()
        b._drain()
        log.is_("the reset interface: start again", b.ask("*OPC?") == "1" and b.side("who")["hangs"] == 0, "back after %.2f s" % w.back_after[-1])
    b.side("silence 600")


# ---- the tests of firmware/test, one after the other, each on a chip that has just started with an empty settings page

def suite(log, b, expected, pick=None, part="1/1"):
    tools = os.path.join(ROOT, "pytools")
    if os.path.isdir(tools):
        sys.path.insert(0, tools)
    import pytest
    sys.path.insert(0, os.path.join(ROOT, "firmware", "test"))

    class Count:
        done, bad = 0, []

        def pytest_collection_modifyitems(self, items):
            k, n = map(int, part.split("/"))
            items[:] = items[k - 1::n]

        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.failed:
                Count.done += report.when == "call"
                if report.failed and report.nodeid not in Count.bad:
                    Count.bad.append(report.nodeid)
                    log.say("failed: %s\n%s" % (report.nodeid, str(report.longrepr)[-1500:]))
                if Count.done % 25 == 0 and report.when == "call":
                    log.say("   %d done, %d failed" % (Count.done, len(Count.bad)))
    t = time.monotonic()
    tests = [os.path.join(ROOT, "firmware", "test", n) for n in ("test_board.py", "test_docs.py")]
    with open(os.path.join(log.path, "pytest.txt"), "w") as f, contextlib.redirect_stdout(f):
        pytest.main(["-q", "-p", "no:cacheprovider", "--capture=sys", "--tb=short", "--rootdir", ROOT, *(["-k", pick] if pick else []), *tests], plugins=[Count()])
    log.is_("the firmware's own tests on this chip", Count.done > 0 and not Count.bad, "%d run, %d failed, %.0f s" % (Count.done, len(Count.bad), time.monotonic() - t), "none failed")
    if b.wire.real and b.wire.back_after:
        x = sorted(b.wire.back_after)
        log.note("from a restart to an open port", "%.2f s in the middle, %.2f at the most, %d times" % (x[len(x) // 2], x[-1], len(x)))
    c = b.side("who")
    log.is_("no fault on the way", c["fault"]["count"] == 0, c["fault"])
    w = b.side("counts")
    log.is_("and the chip's own blocks behaved", not (w["i2c_answered"] or w["i2c_slow"] or w["spi_bits"] or w["pin_level"] or w["drain"]), w)


# ---- when it goes wrong

def in_rom(log, b, name):
    w = b.wire
    if w.real:
        w.gone(20)
        end = time.monotonic() + 15
        while time.monotonic() < end:
            _, get, _ = node_of(w.serial)
            if get and (get("idVendor"), get("idProduct")) == ("2e8a", "000f"):
                break
            time.sleep(0.05)
        else:
            log.is_(name, False, "no 2e8a:000f with this number", "the ROM's bootloader")
            return
    else:
        w.gone(20)
        w.e.until(lambda: w.e.lib.emu_usb_state() == 3, 6, 0.001)
        w.e.enumerate()
        assert any(i["class"][0] == 8 for i in w.e.interfaces), w.e.interfaces
    log.is_(name, True, "there")


def faults(log, b, expected, picotool=None):
    b.side("trespass")
    t = b._now()
    b.wire.again()
    b._drain()
    w = b.side("who")
    log.is_("a write to a pad's register is stopped by the lock", w["fault"]["count"] == 1 and w["fault"]["bfar"] == "40038050", w["fault"], "one fault, at 40038050")
    log.is_("the watchdog starts it again and counts", w["hangs"] == 1 and w["reason"] == 1, "hang %d, reason %d, back after %.2f s" % (w["hangs"], w["reason"], b._now() - t))
    log.is_("and it works", b.ask("*TST?") == "0", "0")
    b.side("hang")
    b.wire.again()
    b._drain()
    log.is_("a second hang", b.side("who")["hangs"] == 2, 2)
    b.side("hang")
    in_rom(log, b, "after the third the ROM's bootloader takes over")
    if picotool and b.wire.real:
        import subprocess
        for _ in range(5):                                              # the PC gives the new USB device its owner a moment after it is there (fourth run)
            time.sleep(2)
            r = subprocess.run([*picotool.split(), "reboot", "--ser", b.wire.serial], capture_output=True, text=True)
            if r.returncode == 0:
                break
        log.note("picotool reboot", (r.stdout + r.stderr).strip())
        b.wire.close()
        b.wire.open()
        b._drain()
        b.side("silence 10")
        t = time.monotonic()
        in_rom(log, b, "with nobody talking to it, the bootloader as well")
        log.note("after", "%.1f s of silence, 10 were set" % (time.monotonic() - t))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serial")
    ap.add_argument("--emulated", action="store_true")
    ap.add_argument("--elf", help="for the emulated chip: another image than build-owl's")
    ap.add_argument("--only", default=",".join(STAGES))
    ap.add_argument("--pick", help="pytest's -k, for the suite")
    ap.add_argument("--part", default="1/1", help="2/8: the second eighth of the suite")
    ap.add_argument("--picotool", help="its command: then the last stage also tries the silence")
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    a = ap.parse_args()
    if not a.serial and not a.emulated:
        ap.error("--serial or --emulated")
    log = Log(a.out)
    log.say("---- %s, %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), "emulated" if a.emulated else a.serial))
    expected = json.load(open(os.path.join(HERE, "expected.json")))
    Board = owlboard.install(owlboard.Emulated(a.elf) if a.emulated else owlboard.Serial(a.serial))
    t = time.monotonic()
    b = Board(fresh=False)
    b._drain()
    for name in a.only.split(","):
        log.say("---- %s, after %.0f s" % (name, time.monotonic() - t))
        try:
            if name != "look":                                          # a new chip for each; the first sees what the loader left
                b = Board()
            {"look": look, "chip": chip, "waves": waves, "usb": usb, "suite": lambda *x: suite(*x, pick=a.pick, part=a.part), "faults": lambda *x: faults(*x, picotool=a.picotool)}[name](log, b, expected)
        except Exception as x:                                          # the others may still tell something
            import traceback
            log.say(traceback.format_exc())
            log.is_("the stage %s goes to its end" % name, False, "%s: %s" % (type(x).__name__, x))
            if b.wire.real:
                b.wire.close()
    if a.emulated:
        drove = b.wire.e.variable("chip_drove").value
        log.is_("no pad of the chip was ever driven", drove == 0, "pads driven: %08x" % drove, 0)
    log.say("---- %d points, %s, %.0f s" % (sum("good" in r for r in log.results.values()), "none differs" if not log.different else "DIFFERENT: " + "; ".join(log.different), time.monotonic() - t))
    return bool(log.different)


if __name__ == "__main__":
    sys.exit(main())
