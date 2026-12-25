"""Wires planted wrong in KiCad's netlist: the rules of the data sheets or the walk over the simulated board must show each. cuts.py does the same with every
single wire cut and every resistor, diode, transistor and coil left out (some minutes on ten threads); here are the other kinds of mistake."""
import pytest
import netlist as NL
import rules
import walk

FAULTS = {
    "nothing": lambda n: n,
    "a monitor's SDA and SCL": lambda n: n.swap("U1101.4", "U1101.5"),
    "two monitors with one address": lambda n: n.move("U1201.2", "GND").move("U1201.1", "GND"),
    "a shunt's sense wires crossed": lambda n: n.swap("U2101.9", "U2101.10"),
    "a hub port's D+ and D-": lambda n: n.swap("U180.1", "U180.2"),
    "a hub's bias resistor": lambda n: n.change("R160", "1k2"),
    "two hub ports' switches crossed": lambda n: n.swap("U500.5", "U500.8"),
    "the two ADCs' selects": lambda n: n.swap("U600.17", "U601.17"),
    "two of the multiplexers' address wires": lambda n: n.swap("U505.10", "U505.11"),
    "two voltage inputs": lambda n: n.swap("U600.1", "U600.4"),
    "an outlet's enable on 3.3 V": lambda n: n.short("ENA_P3", "3V3"),
    "a fuse's current limit": lambda n: n.change("R2102", "549R"),
    "a supply's feedback": lambda n: n.swap("U3100.12", "U3100.13"),
    "two supplies' enables": lambda n: n.swap("U3100.4", "U3200.4"),
    "a supply's gates": lambda n: n.swap("U3300.1", "U3300.2"),
    "the 5 V rail's divider": lambda n: n.change("R233", "82k 0.1%"),
    "a contact's two ends with its neighbour's": lambda n: n.swap("U700.3", "U701.3"),
    "SDA to ground through 100 ohm": lambda n: n.short("I2CA_SDA", "GND", 100),
    "a lamp the wrong way round": lambda n: n.swap("D300.1", "D300.3"),
    "the stop button's wire on ground": lambda n: n.short("ALLOFF_N", "GND", 1),
    "a probe's reset with the other's": lambda n: n.swap("U300.34", "U300.35"),
    "a Type-C offer": lambda n: n.change("R1520", "34k"),
    "a crystal's load": lambda n: n.change("C315", "150p"),
    "the debug UART's two wires": lambda n: n.swap("U300.42", "U300.43"),
    "the debug UART behind 47 k": lambda n: n.change("R308", "47k"),
    "a probe's SWDIO held up by 100 k against its pad": lambda n: n.change("R409", "100k"),
}
good = []


@pytest.mark.parametrize("what", FAULTS)
def test_fault_is_seen(what):
    good or good.extend(walk.answers(NL.Netlist()))
    nl = FAULTS[what](NL.Netlist())
    rule = rules.Rules(nl).all()
    seen = rule[0] if rule else walk.differ(good, walk.answers(nl))
    print("%s: %s" % (what, seen))
    assert (seen is None) == (what == "nothing"), seen


def test_an_emulator_that_does_not_build_is_not_a_cut_that_was_noticed(monkeypatch):
    """cuts.py took every error for the board's. On 2026-12-24 a source was changed while it ran, its workers' builds failed, and it said: all noticed."""
    import subprocess
    import cuts
    import emu

    def build():
        raise subprocess.CalledProcessError(1, "gcc")
    monkeypatch.setattr(emu, "build", build)
    monkeypatch.setattr(cuts, "good", ([], []))
    monkeypatch.setattr(cuts, "walk_all", True)
    with pytest.raises(subprocess.CalledProcessError):
        cuts.one(("open", "U300.42", "DBG_TX"))
