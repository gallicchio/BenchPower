"""kit.py: everything that the computer with the owl needs, in one directory and one file: the image, run.py, the tests, pytest, and what the emulated chip
says that the real one should say (expected.json, from the board's own firmware, not from the owl's). Called by `python3 firmware/build.py --owl`."""
import hashlib
import json
import os
import re
import shutil
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.dirname(HERE)
ROOT = os.path.dirname(FW)
OUT = os.path.join(FW, "build-owl")
KIT = os.path.join(OUT, "benchpower-owl-kit")
sys.path[:0] = [HERE, os.path.join(FW, "emu")]


def expected():
    import emu
    import owlboard
    with emu.Emu(boot_rom=True) as e:                                   # the board's firmware on the board's wiring
        assert e.ask("*OPC?") == "1"
        rd = e.lib.emu_rd32
        out = {"pins": [[rd(0x40028004 + 8 * p), rd(0x40038004 + 4 * p)] for p in range(30)], "version": re.search(r'FW_VERSION "(.*)"', open(os.path.join(FW, "src", "version.h")).read())[1],
               "rom": hashlib.sha256(open(os.path.join(FW, ".deps", "bootrom.bin"), "rb").read()).hexdigest(), "names": [e.names["vendor"], e.names["product"]], "device": e.device.hex(), "config": e.config.hex(),
               "bos": e.control(0x80, 6, 0xf00, length=255).hex(), "ms_os_20": e.control(0xc0, 1, 0, 7, length=512).hex(),
               "khz": {"pll_sys": 150000, "pll_usb": 48000, "xosc": 12000, "ref": 12000, "sys": 150000, "peri": 150000, "usb": 48000, "adc": 48000}}
    b = owlboard.install(owlboard.Emulated())()
    out["i2c_clocks"] = {}
    for what, pin in (("i2ca", 1), ("i2cb", 3), ("qw1", 5), ("qw2", 7)):
        _, runs, _ = owlboard.waves(b.side("scope %d %s %d 8" % (pin, what, 6000 if what[0] == "q" else 1500)))
        out["i2c_clocks"][what] = sum(oe for oe, _, _ in runs)
    b.wire.close()
    return out


def make():
    import pytest
    json.dump(expected(), open(os.path.join(HERE, "expected.json"), "w"), indent=1)
    shutil.rmtree(KIT, ignore_errors=True)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "results")
    for d in ("firmware/owl", "firmware/test"):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(KIT, d), ignore=skip)
    for f in ("gen/pins.py", "docs/COMMANDS.md", "README.md", "LICENSE", "firmware/src/commands.c", "firmware/src/errors.c", "firmware/src/errors.h"):
        os.makedirs(os.path.dirname(os.path.join(KIT, f)), exist_ok=True)
        shutil.copy(os.path.join(ROOT, f), os.path.join(KIT, f))
    site = os.path.dirname(os.path.dirname(pytest.__file__))
    for m in ("pytest", "_pytest", "pluggy", "iniconfig", "packaging", "pygments"):
        shutil.copytree(os.path.join(site, m), os.path.join(KIT, "pytools", m), ignore=skip)
    shutil.copy(os.path.join(site, "py.py"), os.path.join(KIT, "pytools"))              # Debian's pytest asks for it
    shutil.copy(os.path.join(OUT, "benchpower_owl.uf2"), KIT)
    with tarfile.open(KIT + ".tar.gz", "w:gz") as t:
        t.add(KIT, os.path.basename(KIT))
    for f in (os.path.join(KIT, "benchpower_owl.uf2"), KIT + ".tar.gz"):
        print("%s  %s" % (hashlib.sha256(open(f, "rb").read()).hexdigest(), os.path.relpath(f, ROOT)))
