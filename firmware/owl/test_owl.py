"""The program for the owl's chip, on the emulated one: it does what README.md promises about the pins, the flash and the OTP, run.py finds nothing wrong with
it, and finds it when something is. `python3 firmware/build.py --owl` first; `--owl-test` does both."""
import json
import os
import re
import shutil
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
FW = os.path.dirname(HERE)
OUT = os.path.join(FW, "build-owl")
ELF = os.path.join(OUT, "benchpower_owl.elf")
sys.path[:0] = [HERE, os.path.join(FW, "emu")]


def run(*args, elf=ELF, out):
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "run.py"), "--emulated", "--elf", elf, "--out", str(out), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
    return r.returncode, r.stdout, json.load(open(os.path.join(str(out), "results.json")))


def test_only_its_own_flash():
    """The program goes to the flash's start; the settings into the last sector of the first megabyte; the owl's own calibration, in the last of the second, is not touched."""
    d = open(os.path.join(OUT, "benchpower_owl.uf2"), "rb").read()
    blocks = [struct.unpack_from("<8I", d, i) for i in range(0, len(d), 512)]
    assert all(b[7] == 0xE48BFF59 and b[4] == 256 for b in blocks)
    assert [b[3] for b in blocks] == [0x10000000 + 256 * k for k in range(len(blocks))] and len(blocks) * 256 < 0x40000


def test_no_way_to_the_otp():
    """The OTP can be written through its registers (0x4012xxxx, 0x4013xxxx) or by the ROM's function 'OA'. No code here has either's address."""
    text = subprocess.run(["arm-none-eabi-objdump", "-d", ELF], stdout=subprocess.PIPE, text=True, check=True).stdout
    aligned = [int(x, 16) for x in re.findall(r"\.word\s+0x(401[23][0-9a-f]{4})\b", text)]
    assert not [hex(x) for x in aligned if x % 4 == 0] and not re.search(r"movt\s.*#(16402|16403)\b", text)
    assert "0x414f" not in text and "0x5347" in text                    # the other ROM functions' codes are to be seen this way


def test_nothing_differs(tmp_path):
    code, text, _ = run("--only", "look,chip,waves,usb,faults", out=tmp_path)
    assert code == 0 and "none differs" in text, text


PLANTED = [     # what is broken, the file, what stands there, what stands there instead, what run.py must say
    ("the pads' registers stay open", "guard.c", "        accessctrl_hw->pads_bank0 = KEY;\n", "", "the pads' registers are shut and locked"),
    ("no isolation and no lock: a pin moves", "guard.c", "SAFE | PADS_BANK0_GPIO0_ISO_BITS;  /*", "0x42; accessctrl_hw->pads_bank0 = KEY; break;  /*", "pads driven"),
    ("two pins have each other's function", "guard.c", "    io_bank0_hw->io[pin].ctrl = fn <<", "    io_bank0_hw->io[pin == 18 ? 19 : pin == 19 ? 18 : pin].ctrl = fn <<", "every pin has the function"),
    ("the clock for the converters is half of what it should be", "guard.c", "div << CLOCKS_CLK_GPOUT0_DIV_INT_LSB", "div * 2 << CLOCKS_CLK_GPOUT0_DIV_INT_LSB", "the converters' clock at GPIO 21"),
    ("a bit of what comes over I2C is wrong", "partner_turn.h", "at.mine = at.sh >> (7 - at.bit) & 1;", "at.mine = at.bit == 3 || (at.sh >> (7 - at.bit) & 1);", "every byte arrives"),
    ("a pin of the SPI is given to another block", "guard.c", "    io_bank0_hw->io[pin].ctrl = fn <<", "    io_bank0_hw->io[pin].ctrl = (pin == 10 ? GPIO_FUNC_SIO : fn) <<", "240 clocks"),
]


def test_each_planted_fault_is_seen(tmp_path):
    for d in ("src", "test", "owl"):
        shutil.copytree(os.path.join(FW, d), tmp_path / d, ignore=shutil.ignore_patterns("__pycache__", "results"))
    os.symlink(os.path.join(FW, ".deps"), tmp_path / ".deps")
    out, env = str(tmp_path / "build"), dict(os.environ, PATH="/usr/bin:/bin:" + os.environ.get("PATH", ""))
    r = subprocess.run(["cmake", "-S", str(tmp_path / "owl"), "-B", out, "-DPICO_TOOLCHAIN_PATH=/usr", "-DCMAKE_BUILD_TYPE=Release", "-DOWL_BUILD=planted"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert r.returncode == 0, r.stdout[-3000:]
    unseen = []
    for k, (what, file, old, new, who) in enumerate(PLANTED):
        path = tmp_path / "owl" / file
        text = open(os.path.join(HERE, file)).read()
        assert text.count(old) == 1, "the line of '%s' has to follow" % what
        path.write_text(text.replace(old, new))
        r = subprocess.run(["cmake", "--build", out, "-j", "6"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        assert r.returncode == 0, "%s: %s" % (what, r.stdout[-3000:])
        path.write_text(text)
        code, text, _ = run("--only", "look,chip,waves", elf=os.path.join(out, "benchpower_owl.elf"), out=tmp_path / ("r%d" % k))
        if code == 0 or not re.search("DIFFERENT.*" + re.escape(who), text):
            unseen.append("%s: %s" % (what, text[-1500:]))
    assert not unseen, "\n".join(unseen)
