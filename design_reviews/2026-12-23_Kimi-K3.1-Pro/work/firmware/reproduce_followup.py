#!/usr/bin/env python3
"""Focused dynamic reproductions for FIR-1 and FIR-2, using the stock host board model."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "project")
sys.dont_write_bytecode = True
sys.path[:0] = [os.path.join(ROOT, "bringup"), os.path.join(ROOT, "firmware", "test")]
from simboard import Board
import run as bringup_run

SIM = os.path.join(ROOT, "firmware", "build-host", "benchpower-sim")


def do(b, line):
    print("HOST > " + line, flush=True)
    b.do(line)


def ask(b, line):
    print("HOST > " + line, flush=True)
    answer = b.ask(line)
    print("SIM  < " + answer, flush=True)
    return answer


def side(b, line):
    print("FAULT> " + line, flush=True)
    return b.side(line)


def show(b, label):
    state = b.state()
    print("STATE  %s: USB5=%s fed=%s unlock=%s attached=%s" % (
        label, state["outlets"]["USB5"], state["fed"]["USB5"],
        ask(b, ":PORT:UNLock? 5"), ask(b, ":PORT:ATTached? 5")), flush=True)
    return state


def fir1():
    print("\n===== FIR-1: failed live CC write, restored before audit, then detach =====", flush=True)
    with Board(sim=SIM) as b:
        do(b, ":SUPPly:CEILing 1,20")
        do(b, ":SUPPly:VOLTage 1,9")
        do(b, ":SUPPly:CURRent 1,1")
        do(b, ":SUPPly 1 ON")
        do(b, ":PORT:SOURce 5,SUPPly")
        side(b, "cc 5 B 5100")
        do(b, ":PORT:UNLock 5,ON")
        do(b, ":PORT 5 ON")
        side(b, "skip 200")
        before = show(b, "attached before fault")
        assert before["fed"]["USB5"] and before["outlets"]["USB5"][0] > 5.9
        assert ask(b, ":PORT:CC? 5") == "0.5"
        levels = ask(b, ":PORT:LEVels? 5")
        print("EVIDENCE actual CC voltage with 0.5 A offer: " + levels, flush=True)

        side(b, "dead A 0x21")
        print("HOST > :PORT:CC 5,3   (expected to fail with no reply)", flush=True)
        b.send(":PORT:CC 5,3")
        error = ask(b, ":SYSTem:ERRor?")
        assert error.startswith("-240,"), error
        side(b, "dead ok")
        print("FAULT> bus restored immediately, before the next expander audit", flush=True)

        assert ask(b, ":PORT:CC? 5") == "3.0"
        diverged = show(b, "same Rd after failed write and bus restore")
        assert diverged["fed"]["USB5"] and diverged["outlets"]["USB5"][0] > 5.9
        levels_after = ask(b, ":PORT:LEVels? 5")
        print("EVIDENCE software says 3 A; actual CC voltage is still the 0.5 A level: " + levels_after, flush=True)

        side(b, "cc 5 B 0")
        side(b, "skip 150")
        after = b.state()
        print("STATE  after Rd removal: USB5=%s fed=%s" % (after["outlets"]["USB5"], after["fed"]["USB5"]), flush=True)
        assert after["fed"]["USB5"] and after["outlets"]["USB5"][0] > 5.9, after
        assert ask(b, ":PORT? 5") == "ON"
        assert ask(b, ":PORT:UNLock? 5") == "ON"
        assert ask(b, ":PORT:CC? 5") == "3.0"
        print("FIR-1 REPRODUCED: high VBUS remains ON after Rd removal; software offer/state diverged from hardware", flush=True)
        assert not b.breaches(), b.breaches()
        do(b, ":OFF")


def fir2():
    print("\n===== FIR-2: full simulated bring-up with an early all_off failure =====", flush=True)
    with Board(sim=SIM) as b:
        side(b, "back OUT6 1.5")
        out = bringup_run.run(b, bringup_run.Simulated(b), sim=True)
        failed = {name for name, result in out.items() if result.bad}
        print("BRINGUP failed steps: " + ",".join(sorted(failed)), flush=True)
        assert "all_off" in failed, failed
        assert "each_alone" in out, list(out)
        print("FIR-2 REPRODUCED: all_off failed, then each_alone and subsequent steps still ran", flush=True)


if __name__ == "__main__":
    which = sys.argv[1:] or ["fir1", "fir2"]
    for name in which:
        {"fir1": fir1, "fir2": fir2}[name]()
