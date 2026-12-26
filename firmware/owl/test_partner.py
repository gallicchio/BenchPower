"""The partner that the second processor plays on the I2C buses (partner_turn.h), against a model of the RP2350's I2C block, on the PC (try_partner.c). With the
order of writes that the second run on the owl had, the model gives a transfer up in the middle of its address, as the chip did."""
import json
import os
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SPEEDS = [(4, 15, 15), (8, 20, 20), (12, 25, 25), (15, 25, 25), (20, 30, 30)]           # clocks of 150 MHz: a register's access, before the first write, the rest of a turn


def built(tmp_path, change=()):
    text = open(os.path.join(HERE, "partner_turn.h")).read()
    for old, new in change:
        assert text.count(old) == 1, "the line has to follow: " + old
        text = text.replace(old, new)
    (tmp_path / "partner_turn.h").write_text(text)
    for f in ("try_partner.c", "owl.h"):
        (tmp_path / f).write_text(open(os.path.join(HERE, f)).read())
    exe = str(tmp_path / "try_partner")
    subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", str(tmp_path / "try_partner.c"), "-o", exe], check=True)
    return lambda speed, *more: json.loads(subprocess.run([exe, *map(str, speed), "800", *more], stdout=subprocess.PIPE, text=True, check=True, timeout=60).stdout)


def test_every_transfer_is_right(tmp_path):
    go = built(tmp_path)
    for speed in SPEEDS:
        r = go(speed)
        assert r["right"] == r["n"] and r["unanswered"] == r["n"] // 8, (speed, r)


SDA_FIRST = [("    if (!scl && at.scl_was)\n        wire(p + 1, false);", "    if (0)\n        wire(p + 1, false);"), ("    if (scl && !at.scl_was)\n        wire(p + 1, true);", "    if (scl != at.scl_was)\n        wire(p + 1, scl);")]
AS_IT_WAS = [("    if (scl == at.scl_was && from_sda == at.from_was)\n        return;\n    if (!scl && at.scl_was)\n        wire(p + 1, false);", ""),
             ("    if (then != at.sda_was)\n        wire(p, then);\n    if (scl && !at.scl_was)\n        wire(p + 1, true);", "    wire(p, then);\n    wire(p + 1, scl);")]   # in the second run: both wires at every turn, SDA first
PLANTED = [
    ("SDA goes back before SCL falls", SDA_FIRST, (15, 25, 25)),
    ("no acknowledge", [("at.sh >> 1 == partner.addr", "at.sh >> 1 == partner.addr + 1")], (8, 20, 20)),
]


@pytest.mark.parametrize("what,change,speed", PLANTED, ids=[p[0] for p in PLANTED])
def test_a_planted_fault_is_seen(tmp_path, what, change, speed):
    r = built(tmp_path, change)(speed)
    assert r["right"] < r["n"] / 2, r


def test_the_model_does_what_the_chip_did(tmp_path):
    """Second run on the owl, 2026-12-25: none of 15448 transfers that should have been answered was, an address was given up after two clocks, and SCL was high for
    1.65 us at the least. A turn of 0.8 to 1.1 us does that in the model."""
    go = built(tmp_path, AS_IT_WAS)
    for speed in ((18, 25, 25), (20, 30, 30), (25, 30, 30)):
        r = go(speed)
        print(r)
        assert r["right"] - r["unanswered"] == 0 and r["clocks"][0] <= 2 and r["low_us"] < 1.3, (speed, r)


def test_who_leaves_before_the_stop_leaves_the_bus_taken(tmp_path):
    """Third run on the owl: the SDK's read is back before the STOP, and the partner left. After four good transfers none began any more. until_stop() in owl.c waits now."""
    r = built(tmp_path)((12, 25, 25), "hasty")
    assert r["never"] > 700, r
