"""The program that compares a real INA226 with our model of it (real_ina226/) is itself tried on a made-up chip: a right one passes, and each planted fault is found."""
import os
import subprocess

import pytest

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "real_ina226")


@pytest.fixture(scope="module")
def program(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("ina226") / "fake")
    subprocess.run([os.path.join(HERE, "build.sh"), out, "-DFAKE", "-Werror"], check=True)
    return lambda fault: subprocess.run([out, "made-up", "0x40", "pin", "made-up", "0x21", "6"], env=dict(os.environ, FAULT=fault), capture_output=True, text=True, timeout=60)


def test_a_chip_as_modelled(program):
    r = program("")
    assert r.returncode == 0 and "DIFFERENT" not in r.stdout and "24 of 24 as modelled" in r.stdout, r.stdout
    assert "read again 4127 0000 0000" in r.stdout                      # what it found is put back


@pytest.mark.parametrize("fault, where", [
    ("slow", "a round at ports and outputs"), ("averaged", "told to average 16"), ("nolatch", "an alarm stays"), ("confclears", "writing the configuration leaves it"), ("deadpin", "the ALERT pin does"),
    ("maskclears", "writing the mask leaves it"), ("equal", "a reading equal to the limit"), ("torn", "6000 readings in a row")])
def test_planted_faults(program, fault, where):
    r = program(fault)
    assert r.returncode == 1 and any(line.startswith("DIFFERENT") and where in line for line in r.stdout.splitlines()), r.stdout
