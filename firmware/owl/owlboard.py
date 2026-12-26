"""owlboard.py: BenchPower's firmware on a real RP2354A that sits on another board (README.md), with the interface of ../test/simboard.py: its chips are the
model of ../test, on the same processor. Or the same program on the emulated chip, to try all of this before anybody plugs anything in.

    wire = Serial("F7B22082918FFAEE")       # the board's USB serial number
    install(wire)                           # from now on `from simboard import Board` gives this one, and every Board() starts the chip again, blank

Needs Python 3 on Linux, and nothing else."""
import glob
import json
import os
import re
import select
import sys
import termios
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))


PATIENCE = 90       # seconds for an answer. The firmware's clock stands still while the model works: a cycle of 6 s takes 19 s on the emulated chip, more on the real one (fifth run)


class Serial:
    """The board's serial port, through every time that it goes away and comes back."""
    real = True

    def __init__(self, serial):
        self.serial, self.fd = serial, None
        self.back_after = []                                            # seconds from the port's going to its answer

    def name(self):
        found = glob.glob("/dev/serial/by-id/usb-*BenchPower*%s-if00" % self.serial)
        return found[0] if found else None

    def open(self, seconds=15):
        end = time.monotonic() + seconds
        while True:
            try:
                n = self.name()
                if n:
                    self.fd = os.open(n, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
                    a = termios.tcgetattr(self.fd)
                    a[0] = a[1] = a[3] = 0
                    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
                    a[6][termios.VMIN], a[6][termios.VTIME] = 1, 0
                    termios.tcsetattr(self.fd, termios.TCSANOW, a)
                    return
            except (OSError, termios.error) as x:                       # udev has not given it to us yet, or it is going
                self.close()
                n = "%s: %s" % (n, x)
            if time.monotonic() > end:
                raise TimeoutError("no serial port of BenchPower's with the number %s in %d s (%s)" % (self.serial, seconds, n))
            time.sleep(0.02)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def write(self, data):
        while data:
            select.select([], [self.fd], [], 5)
            data = data[os.write(self.fd, data):]

    def read(self, seconds):
        """What has come, waiting for it so long; b"" if nothing."""
        if not select.select([self.fd], [], [], max(0, seconds))[0]:
            return b""
        got = os.read(self.fd, 65536)
        if not got:
            raise EOFError("the port has gone")
        return got

    def gone(self, seconds=5):
        """It has been told to start again: until the port is no longer there."""
        t = time.monotonic()
        while time.monotonic() < t + seconds:
            try:
                if select.select([self.fd], [], [], 0.02)[0] and not os.read(self.fd, 65536):
                    break
            except OSError:
                break
        else:
            raise TimeoutError("told to start again, and the port is still there after %g s" % seconds)
        self.close()
        return time.monotonic()

    def again(self):
        t = self.gone()
        self.open()
        self.back_after.append(time.monotonic() - t)


class Emulated:
    """The same program on ../emu's chip, in BenchPower's own wiring: nothing there may see a pin of it move."""
    real = False

    def __init__(self, elf=None, cls=None):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "emu"))
        import emu
        self.e, self.emu, self.elf = None, emu, elf or os.path.join(os.path.dirname(HERE), "build-owl", "benchpower_owl.elf")
        self.back_after = []

    def open(self, seconds=15):
        self.e = self.emu.Emu(elf=self.elf, boot_rom=True)

    def close(self):
        if self.e:
            self.drove = self.e.lib and self.e.variable("chip_drove").value
            self.e.close()
            self.e = None

    def write(self, data):
        self.e.lib.emu_usb_send(data, len(data))

    def read(self, seconds):
        end = self.e.us + max(seconds, 0) * 1e6
        while not self.e.more():
            if self.e.us >= end:
                return b""
            self.e.run(0.0002)
        out, self.e.rx = self.e.rx, b""
        return out

    def gone(self, seconds=5):
        if not self.e.until(lambda: self.e.lib.emu_usb_state() != 3, seconds, 0.0005):
            raise TimeoutError("told to start again, and it is still there")
        self.e.rx = b""

    def again(self):
        self.gone()
        self.e.boot()


class Board:
    wire = None                                                         # install() sets it
    fresh = True

    def __init__(self, *_, sim=None, fresh=None):
        w, self.buf, self.aside, self.ubuf, self.t0 = self.wire, b"", [], b"", time.monotonic()
        if w.real and w.fd is None or not w.real and not w.e:
            w.open()
        if self.fresh if fresh is None else fresh:
            if w.real or getattr(w, "used", False):
                self._drain()
                self.side("blank")
                w.again()
            w.used = True

    def _drain(self):
        while self.wire.read(0.02 if self.wire.real else 0.001):
            pass
        self.buf, self.aside = b"", []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if not self.wire.real:
            drove = self.wire.e.variable("chip_drove").value
            assert not drove, "pads driven: %08x" % drove

    # ---- the serial port
    def send(self, line, end="\n"):
        self.wire.write((line + end).encode())

    def _more(self, end):
        left = end - self._now()
        got = self.wire.read(left) if left > 0 else b""
        if not got:
            raise TimeoutError("no answer; the board has: %r" % self.buf)
        self.buf += got
        while b"\1" in self.buf:                                        # an answer from the side: out of the way of the others
            a = self.buf.index(b"\1")
            n = self.buf.find(b"\n", a)
            if n < 0:
                break
            self.aside.append(self.buf[a + 1:n].decode())
            self.buf = self.buf[:a] + self.buf[n + 1:]

    def _now(self):
        return time.monotonic() if self.wire.real else self.wire.e.us * 1e-6

    def line(self, timeout=PATIENCE):
        end = self._now() + timeout
        while b"\n" not in self.buf.split(b"\1")[0]:
            self._more(end)
        out, self.buf = self.buf.split(b"\n", 1)
        return out.decode()

    def bytes(self, n, timeout=PATIENCE):
        end = self._now() + timeout
        while len(self.buf) < n:
            self._more(end)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def ask(self, line, timeout=PATIENCE):
        self.send(line)
        return self.line(timeout)

    # ---- the debug UART: inside the chip, from its transmitter to its receiver
    def uart_send(self, line, end="\n"):
        self.side("uart " + (line + end).encode().hex())
        while self.side("left")["left"]:
            pass
        for _ in range(3):                                              # and the main loop has come round to it
            self.side("left")

    def uart_line(self, timeout=PATIENCE):
        end = self._now() + timeout
        while b"\n" not in self.ubuf:
            got = bytes.fromhex(self.side("caught")["uart"])
            self.ubuf += got
            if not got and self._now() > end:
                raise TimeoutError("no answer on the debug UART; the board has: %r" % self.ubuf)
        out, self.ubuf = self.ubuf.split(b"\n", 1)
        return out.decode()

    def uart_ask(self, line):
        self.uart_send(line)
        return self.uart_line()

    # ---- the side channel
    def side(self, line, timeout=120):
        self.wire.write(b"\1" + line.encode() + b"\n")
        end = self._now() + timeout
        while not self.aside:
            self._more(end)
        got = self.aside.pop(0)
        out = json.loads(got) if got else {}
        assert "error" not in out, (line, out)
        return out


def _as_simulated():
    """What simboard.Board does with the above is the same here: errors, do, fails, block, clear, state, volts, fed, breaches."""
    import importlib.util
    path = os.path.join(os.path.dirname(HERE), "test", "simboard.py")
    spec = importlib.util.spec_from_file_location("simboard_itself", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for name in ("errors", "do", "fails", "block", "clear", "state", "volts", "fed", "breaches"):
        setattr(Board, name, getattr(m.Board, name))


_as_simulated()


def install(wire):
    m = types.ModuleType("simboard")
    Board.wire = wire
    m.Board, m.SIM = Board, "firmware/owl"
    sys.modules["simboard"] = m
    return Board


def waves(s):
    """A scope's answer as (seconds a sample, [(oe, out, seconds), ...]); the time that the samples took has to be the one that was asked for."""
    dt = s["every"] / s["hz"]
    late = s["took_us"] * 1e-6 - s["n"] * dt
    runs = [(int(a) >> 1, int(a) & 1, int(n) * dt) for a, n in re.findall(r"(\d):(\d+)", s["runs"])]
    return dt, runs, late
