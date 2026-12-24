"""rules.py on a netlist with two nets joined: cuts.py opens wires and leaves parts out, but joins nothing."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import netlist as NL                                                                                       # noqa: E402
import rules                                                                                               # noqa: E402


@pytest.mark.parametrize("a, b", [("S1_SW1", "S1_HG"), ("S2_SW2", "S2_B2"), ("S3_VCC", "S3_CP"), ("S4_HG", "S4_LG")])
def test_two_nets_of_a_supply_joined(a, b):
    n = NL.Netlist()
    for ref, pins in n.pins.items():
        for p, net in list(pins.items()):
            if net == a:
                pins[p] = b
    assert any("on the same net" in x for x in rules.Rules(n).all())


def test_more_than_100_nF_on_the_isolator_s_regulator():
    n = NL.Netlist()
    c = [r for r, p in n.pins.items() if r[0] == "C" and "PC_VDD1" in p.values()]
    assert len(c) == 1
    n.change(c[0], "1u")
    assert any("VDD1" in x for x in rules.Rules(n).all())


def test_the_board_as_it_is():
    assert not rules.Rules(NL.Netlist()).all()
