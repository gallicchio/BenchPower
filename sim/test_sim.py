"""What each simulation is there to find, planted: it must say so. And as the board is, each must be content.

    python3 -m pytest -q -p no:cacheprovider sim/test_sim.py          a minute and a half; -n is not needed

The field solver itself (sim/field/window.py) is held against a 2D solver by sim/field/proof.py; its results are kept in sim/field/links.json."""
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "spice"), os.path.join(HERE, "field")]
EM = os.path.expanduser("~/.local/micromamba/envs/em/bin/python")


@pytest.mark.parametrize("name", ["i2c", "digital", "crosstalk", "short", "input", "loops", "ring", "eyes"])
def test_the_board_as_it_is(name):
    assert not __import__(name).main()


def test_a_bus_with_weak_pull_ups():
    import i2c
    assert i2c.main("A", ("SDA",), ohm="4k7")


def test_strong_pads_on_the_adcs_wires():
    import digital
    assert digital.main(4, "SCK") and not digital.main(2, "SCK")


def test_a_track_beside_everything():
    import crosstalk
    assert crosstalk.main(20.0)


def test_a_fuse_at_the_end_of_its_feed_with_nothing_to_hold_it():
    import short
    assert short.run("USB-C at 20 V", "at the jack", held=False)["in"] > 28 > short.run("USB-C at 20 V", "at the jack")["in"]


def test_the_supplies_first_compensation():
    import loops
    assert loops.main(cc=10e-9)


def test_the_5_v_converter_without_its_150_pf():
    import loops
    assert loops.main(cff=None)


def test_a_converter_with_its_capacitors_far_off():
    import ring
    assert ring.main(times=6)


def test_a_supply_without_its_snubber():
    import ring
    assert ring.main(snub=None)


def test_a_supply_without_its_gate_resistor():
    import ring
    assert ring.main(rgate=0)


def test_an_input_without_its_clamp():
    import input as inp
    assert inp.main(vbr=70)


def test_an_input_that_switches_on_fast():
    import input as inp
    assert inp.main(gate=30)


def test_a_link_with_a_big_clamp_on_it():
    import eyes
    assert eyes.main(hubs=(15, 15)) and eyes.main(iso=30)


@pytest.mark.skipif(not os.path.exists(EM), reason="needs pyamg")
def test_heat():
    """In its own Python: a limit that stops what is allowed, and one that lets a chip burn"""
    import subprocess
    code = "import sys; sys.path.insert(0, %r); import thermal as T; c = '1 to 3, and 5 V at 8 A, room 40 C, air'; sys.exit(int(T.main(c) > 0 or not T.main(c, (90., 60., 95.))))" % HERE
    assert subprocess.run([EM, "-B", "-c", code], stdout=subprocess.DEVNULL).returncode == 0
