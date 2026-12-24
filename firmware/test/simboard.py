"""The simulated board as a Python object (from BenchRF's): its serial port as a program on a PC would use it, and its side channel.

    with Board() as b:
        b.do(":PORT 3 ON")                  # a command that must succeed
        b.ask(":PORT? 3")                   # 'ON'
        b.fails(":PORT 9 ON")               # -222: the first error's number, after checking that nothing else is queued
        b.side("load USB3 10")              # connect something; b.state() looks at the hardware
"""
import json
import os
import select
import subprocess
import termios
import time
import tty

HERE = os.path.dirname(os.path.abspath(__file__))
SIM = os.environ.get("BENCHPOWER_SIM", os.path.join(os.path.dirname(HERE), "build-host", "benchpower-sim"))


class Board:
    def __init__(self, *options, sim=None):
        self.p = subprocess.Popen([sim or SIM, *options], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
        first = self.p.stdout.readline()
        assert first, "the simulator did not start"
        self.port = json.loads(first)["pty"]
        self.fd = os.open(self.port, os.O_RDWR | os.O_NOCTTY)
        tty.setraw(self.fd, termios.TCSANOW)
        self.buf = b""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.close()
            try:
                self.p.wait(5)
            except subprocess.TimeoutExpired:
                self.p.kill()
                self.p.wait()
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        self.p.stdout.close()

    # ---- the serial port
    def send(self, line):
        os.write(self.fd, line.encode() + b"\n")

    def _more(self, end):
        left = end - time.monotonic()
        if left <= 0 or not select.select([self.fd], [], [], left)[0]:
            raise TimeoutError("no answer; the board has: %r" % self.buf)
        got = os.read(self.fd, 65536)
        if not got:
            raise EOFError
        self.buf += got

    def line(self, timeout=20):
        end = time.monotonic() + timeout
        while b"\n" not in self.buf:
            self._more(end)
        out, self.buf = self.buf.split(b"\n", 1)
        return out.decode()

    def bytes(self, n, timeout=20):
        end = time.monotonic() + timeout
        while len(self.buf) < n:
            self._more(end)
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def ask(self, line):
        self.send(line)
        return self.line()

    def block(self, line):
        """A reply of the form #<digits><length><data>."""
        self.send(line)
        assert self.bytes(1) == b"#"
        n = int(self.bytes(int(self.bytes(1))))
        data = self.bytes(n)
        assert self.line() == ""
        return data.decode()

    def errors(self):
        out = []
        while len(out) < 100:
            e = self.ask(":SYSTem:ERRor?")
            if e.startswith("0,"):
                return out
            out.append((int(e.split(",")[0]), e))
        raise AssertionError("errors without end: %s" % out[-1][1])

    def do(self, line):
        self.send(line)
        e = self.errors()
        assert not e, "%s: %s" % (line, e)

    def clear(self):
        """After a stop: the errors away, and the stop named, as a person who has looked would do it."""
        self.errors()
        self.do(":STOP:CLEar " + self.ask(":STOP?").split(",")[0])

    def fails(self, line):
        """A command or query that must fail, and say nothing but one error."""
        self.send(line)
        n = self.ask(":SYSTem:ERRor:COUNt?")        # a reply here would show up in place of the count
        assert n == "1", "%s: %s, %s" % (line, n, self.errors())
        return self.errors()[0][0]

    # ---- the side channel
    def side(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        got = self.p.stdout.readline().strip()
        out = json.loads(got) if got else {}
        assert "error" not in out, (line, out)
        return out

    def state(self):
        return self.side("state")

    def volts(self, outlet):
        return self.state()["outlets"][outlet][0]

    def fed(self, outlet):
        """Does its fuse, or its converter, give anything? A jack that nothing feeds keeps its capacitors' voltage for a while."""
        return bool(self.state()["fed"][outlet])

    def breaches(self):
        s = self.state()
        return s["what"] if s["breaches"] else ""
