"""emuboard.py: the emulated board with the interface of ../test/simboard.py, so that the tests written for the quick simulator run on the program that
was compiled for the chip, at the parts' pins. Time here is the board's own: seconds are seconds of the board. (The idea and much of it are BenchRF's.)

    install()           # from now on `from simboard import Board` gives this one"""
import ctypes as ct
import json
import os
import re
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from emu import Emu, Stopped                                            # noqa: E402

# Seen, looked into, and no reason for a test to fail. README.md says why each is no harm.
KNOWN = [r"U50\d pin \d+ \(CONT\d\)",
         r"U50[14] pin \d+ \(CC[5-8][AB]_3\) stands at 1\.(10|[2-5]\d) V"]  # a port that offers 1.5 A to a board: its third line lets go and follows the CC wire. 1.10: the offer is being taken back, line 2 is the last one


class Board(Emu):
    netlist = None                                                      # a test sets this to run on a wiring with a fault
    options = {}

    def __init__(self, *_, sim=None, options=None):
        self.away, self.gone, self.term, self.ubuf = False, None, None, b""
        self.excused = set()
        super().__init__(self.netlist() if self.netlist else None, start=False, boot_rom=True, **(options or self.options))
        self.boot()
        self.run(0.02)
        self.at_start = self.findings()                                 # what the supplies' rise shows: test_start.py looks at it
        self.lib.emu_findings_clear()

    # ---- as simboard.py has them
    def send(self, line, end="\n"):
        self.lib.emu_in_command(1)
        super().send(line, end)

    def line(self, seconds=20):
        out = super().line(seconds)
        self.lib.emu_in_command(0)
        return out

    def block(self, line):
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
        self.errors()
        self.do(":STOP:CLEar " + self.ask(":STOP?").split(",")[0])

    def fails(self, line):
        self.send(line)
        n = self.ask(":SYSTem:ERRor:COUNt?")
        assert n == "1", "%s: %s, %s" % (line, n, self.errors())
        return self.errors()[0][0]

    # ---- the debug UART: a terminal in its socket, at the pins
    def uart_send(self, line, end="\n"):
        if not self.term:
            self.term = self.terminal()
            self.run(0.001)
        self.lib.emu_in_command(1)
        self.term_send(self.term, (line + end).encode())

    def uart_line(self, seconds=20):
        end = self.us + seconds * 1e6
        while b"\n" not in self.ubuf:
            got = self.term_take(self.term)
            self.ubuf += got
            if not got:
                if self.us > end:
                    raise TimeoutError("no answer on the debug UART in %g s; the board has sent %r%s" % (seconds, self.ubuf, self.where()))
                self.run(0.0005)
        self.lib.emu_in_command(0)
        out, self.ubuf = self.ubuf.split(b"\n", 1)
        return out.decode()

    def uart_ask(self, line):
        self.uart_send(line)
        return self.uart_line()

    def volts(self, outlet):
        return self.state()["outlets"][outlet][0] if re.match(r"(USB|OUT|SUP)\d", outlet) else super().volts(outlet)

    def fed(self, outlet):
        return bool(self.state()["fed"][outlet])

    def new_findings(self):
        return [f for f in self.findings() if len(f) == 4 and not any(re.search(k, f[1]) for k in KNOWN) and f[1].split(" stands")[0] not in self.excused]

    def breaches(self):
        s = self.state()
        new = self.new_findings()
        return "; ".join(([s["what"]] if s["breaches"] else []) + ["%s: %s (%d times, first at %.4f s)" % f for f in new])

    # ---- the side channel
    def side(self, line):
        self.run(0.001)                                                 # what was sent is on its way: a person's hand comes later
        if line == "uart damage":                                       # the terminal's wire low for two characters' time: a break, or a plug on its way in
            if not self.term:
                self.term = self.terminal()
                self.run(0.001)
            self.lib.emu_term_low(self.term.encode(), 200.0)
            self.run(0.001)
            return {}
        if re.match(r"host off \d", line):
            self.gone = self.us + float(line.split()[2]) * 1e3          # the next one waits for it
            return {}
        if self.gone:
            self.run(max(0, self.gone - self.us) * 1e-6)
            self.gone = None
            self.side("host off")
        before = self.new_findings() if line.split()[0] == "restart" else []
        assert not before, before
        got = self.lib.emu_side(line.encode()).decode().strip()
        if ct.c_char.in_dll(self.lib, "stop_why").value != b"\0":
            self.run(0)
        out = json.loads(got) if got else {}
        assert "error" not in out, (line, out)
        w = line.split()
        if line == "dead ok":                                           # while a test kept the bus silent an offer on CC may have stood half made; a port in that state goes off within milliseconds
            self.excused |= {f[1].split(" stands")[0] for f in self.new_findings() if f[0] == "undefined level" and re.match(r"U50[14] pin \d+ \(CC", f[1])}
        if w[0] == "host":
            on = w[1] == "on"
            if on != (not self.away):
                self.away = not on
                self.lib.emu_plug(int(on), 0)
                if on:
                    self.boot()
                else:
                    self.run(0.01)
        elif w[0] == "restart":                                         # in the middle of whatever it did: both wires of a bus go up together
            self.run(0.4) if self.away else self.boot()
            self.lib.emu_findings_clear()
        return out

    def state(self):
        self.quiet()
        return self.side("state")

    def quiet(self):
        """Until what was sent has been taken and worked on: the quick simulator answers its side channel only between two commands."""
        if not self.away:
            self.until(lambda: not self.lib.emu_usb_unsent(), 3, 0.0005)
            self.run(0.003)


def install():
    m = types.ModuleType("simboard")
    m.Board, m.SIM = Board, "firmware/emu"
    sys.modules["simboard"] = m
