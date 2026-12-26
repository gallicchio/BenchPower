#!/usr/bin/env python3
"""BenchPower's firmware and its simulator (this script is BenchRF's), built and tested by one command.

    python3 firmware/build.py               build/benchpower.uf2 for the board, build-host/benchpower-sim for a PC
    python3 firmware/build.py --host        the simulator only: needs gcc and nothing else
    python3 firmware/build.py --test        both, and every test
    python3 firmware/build.py --emu         the compiled program on the emulated board (emu/README.md): 8 processes, some two minutes
    python3 firmware/build.py --cuts        the same board with every wire cut, one at a time: six minutes
    python3 firmware/build.py --owl         the same firmware for another board's RP2354A, with every pin shut (owl/README.md); --owl-test tests it
    python3 firmware/build.py --probe       build-probe/debugprobe.uf2, Raspberry Pi's debugprobe for the two debug probes (fetches it, and
                                            a second Pico SDK, from GitHub the first time)

The board's part needs arm-none-eabi-gcc 12 or later and cmake: the system's are taken first (/usr/bin), because other tools bring old ones
along on PATH. The Pico SDK (2.1.1, with TinyUSB) goes into firmware/.deps/, which git ignores: copied from a GPiBridge repository beside
this one if it has it, otherwise fetched from GitHub. No picotool: the .uf2 is packed here.
"""
import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SDK = os.path.join(HERE, ".deps", "pico-sdk")
SDK_VERSION = "2.1.1"
SDK_URL = "https://github.com/raspberrypi/pico-sdk.git"
OUT, HOST = os.path.join(HERE, "build"), os.path.join(HERE, "build-host")
FLASH_START, FLASH_SIZE, RAM_SIZE = 0x10000000, 2 << 20, 520 << 10
WARN = ["-std=gnu11", "-Wall", "-Wextra", "-Wshadow", "-Werror", "-O2", "-g"]
ENV = dict(os.environ, PATH="/usr/bin:/bin:" + os.environ.get("PATH", ""))


def run(cmd, **kw):
    r = subprocess.run(cmd, env=kw.pop("env", ENV), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **kw)
    if r.returncode:
        sys.exit("%s\n%s" % (" ".join(cmd), r.stdout[-6000:]))
    return r.stdout


def rel(p):
    return os.path.relpath(p, ROOT)


def tables():
    """The generated tables must be what gen/ says now: a pin that has moved there must not be built from an old file here."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "gen", "firmware_tables.py")], stdout=subprocess.PIPE, text=True)
    if r.returncode:
        sys.exit("gen/firmware_tables.py failed")
    for line in r.stdout.splitlines():
        if line.startswith("wrote"):
            print(line)


TARGET_ONLY = ("hal_rp2350.c", "main.c", "usb_descriptors.c")


def host(out=None, src=None, quick=False):
    """The same core, compiled for this computer. src: another copy of src/, quick: at -O0 and as it is (test_mutants.py's)."""
    out = out or HOST
    os.makedirs(out, exist_ok=True)
    test, core = os.path.join(HERE, "test"), src or os.path.join(HERE, "src")
    c = [os.path.join(core, f) for f in sorted(os.listdir(core)) if f.endswith(".c") and f not in TARGET_ONLY]
    cc = ["gcc", "-std=gnu11", "-O0", "-w"] if quick else ["gcc", *WARN]
    run([*cc, "-I" + core, "-I" + test, "-o", os.path.join(out, "benchpower-sim"), os.path.join(test, "sim_board.c"), os.path.join(test, "board_model.c"), *c, "-lm", "-lutil"])
    return os.path.join(out, "benchpower-sim")


def sdk():
    if os.path.exists(os.path.join(SDK, "lib", "tinyusb", "src", "tusb.h")):
        return
    os.makedirs(os.path.dirname(SDK), exist_ok=True)
    shutil.rmtree(SDK, ignore_errors=True)
    near = os.path.join(os.path.dirname(ROOT), "GPiBridge", "firmware", "external", "pico-sdk")
    version = os.path.join(near, "pico_sdk_version.cmake")
    want = ["set(PICO_SDK_VERSION_%s %s)" % (k, v) for k, v in zip(("MAJOR", "MINOR", "REVISION"), SDK_VERSION.split("."))]
    if os.path.exists(os.path.join(near, "lib", "tinyusb", "src", "tusb.h")) and all(w in open(version).read() for w in want):
        print("the Pico SDK: copied from the GPiBridge repository beside this one")
        shutil.copytree(near, SDK, symlinks=True, ignore=shutil.ignore_patterns(".git"))
        return
    print("the Pico SDK %s: from GitHub" % SDK_VERSION)
    run(["git", "-c", "http.userAgent=git", "clone", "--quiet", "--depth", "1", "--branch", SDK_VERSION, SDK_URL, SDK])
    run(["git", "-c", "http.userAgent=git", "-C", SDK, "submodule", "--quiet", "update", "--init", "--depth", "1", "lib/tinyusb"])


def uf2(binary, family=0xE48BFF59):
    """An RP2350 (Arm, secure) image as the bootloader's drive takes it: 256 bytes a block, padded with zeros."""
    data = binary + bytes(-len(binary) % 256)
    n = len(data) // 256
    return b"".join(struct.pack("<8I", 0x0A324655, 0x9E5D5157, 0x2000, FLASH_START + 256 * k, 256, k, n, family)
                    + data[256 * k:256 * k + 256] + bytes(220) + struct.pack("<I", 0x0AB16F30) for k in range(n))


def target(src=HERE, out=OUT, name="benchpower", more=()):
    sdk()
    run(["cmake", "-S", src, "-B", out, "-DPICO_TOOLCHAIN_PATH=/usr", "-DCMAKE_BUILD_TYPE=Release", *more])
    log = run(["cmake", "--build", out, "-j", str(os.cpu_count() or 4)])
    warnings = [x for x in log.splitlines() if "warning" in x.lower()]
    if warnings:
        sys.exit("warnings:\n" + "\n".join(warnings))
    elf, image, load = (os.path.join(out, name + x) for x in (".elf", ".bin", ".uf2"))
    run(["arm-none-eabi-objcopy", "-O", "binary", elf, image])
    data = open(image, "rb").read()
    with open(load, "wb") as f:
        f.write(uf2(data))
    size = {}
    for line in run(["arm-none-eabi-size", "-A", elf]).splitlines():
        w = line.split()
        if len(w) == 3 and w[1].isdigit():
            size[w[0]] = (int(w[1]), int(w[2]))
    ram = sum(n for n, at in size.values() if 0x20000000 <= at < 0x20082000 and n)
    stack = sum(n for k, (n, at) in size.items() if k.startswith(".stack"))
    print("%s: flash %d bytes of %d (%.1f %%), RAM %d of %d (%.1f %%), the stack's %d among them" % (
        rel(load), len(data), FLASH_SIZE, 100 * len(data) / FLASH_SIZE, ram, RAM_SIZE, 100 * ram / RAM_SIZE, stack), flush=True)


def owl():
    """The same firmware for the RP2354A of another board, with every pin shut: owl/README.md. Its name says from what it was made."""
    tables()
    git = lambda *a: run(["git", "-C", ROOT, *a]).strip()
    build = git("rev-parse", "--short", "HEAD") + ("+" if git("status", "--porcelain", "--", "firmware") else "")
    out = os.path.join(HERE, "build-owl")
    target(os.path.join(HERE, "owl"), out, "benchpower_owl", ["-DOWL_BUILD=" + build])
    print("made from %s" % build)
    sys.path.insert(0, os.path.join(HERE, "owl"))
    import kit
    kit.make()
    return 0


PROBE = {"debugprobe": ("https://github.com/raspberrypi/debugprobe.git", "262f9625d75a2bad8d76cc228ee5e21ca3a64d3a", ["freertos"]),
         "pico-sdk-2.3.0": ("https://github.com/raspberrypi/pico-sdk.git", "2.3.0", ["lib/tinyusb"])}


def fetch(name):
    """One repository at one commit or tag, with the submodules named, into .deps/."""
    url, at, subs = PROBE[name]
    d, git = os.path.join(HERE, ".deps", name), ["git", "-c", "http.userAgent=git", "-c", "advice.detachedHead=false"]
    if os.path.exists(os.path.join(d, ".complete")):
        return d
    print("%s %s: from GitHub" % (name, at[:12]), flush=True)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    run(["git", "-C", d, "init", "--quiet"])
    run([*git, "-C", d, "fetch", "--quiet", "--depth", "1", url, at])
    run([*git, "-C", d, "checkout", "--quiet", "FETCH_HEAD"])
    run([*git, "-C", d, "remote", "add", "origin", url])
    for sub in subs:
        run([*git, "-C", d, "submodule", "--quiet", "update", "--init", "--depth", "1", sub])
    if name == "debugprobe":
        run([*git, "-C", os.path.join(d, "freertos"), "submodule", "--quiet", "update", "--init", "--depth", "1", "portable/ThirdParty/Community-Supported-Ports"])
    open(os.path.join(d, ".complete"), "w").close()
    return d


def probe(one_core=False, board_file=True):
    """Raspberry Pi's debugprobe for this board's two probes: its own files unchanged, boards/benchpower_probe.h to say that this is their Debug Probe, and
    boards/benchpower_probe.c for what it leaves undone on an RP2350.

    one_core: the same for emu/, whose chip has one processor: a copy with one line of FreeRTOSConfig.h changed, never for a board.
    board_file=False: without benchpower_probe.c, as a planted fault for emu/test/test_probe.py."""
    src, kit, out = fetch("debugprobe"), fetch("pico-sdk-2.3.0"), os.path.join(HERE, "build-probe")
    text = open(os.path.join(src, "include", "board_debug_probe_config.h")).read()
    theirs = {k: eval(v, {"PROBE_PIN_OFFSET": 12}) for k, v in re.findall(r"#define PROBE_(PIN_SW\w+|UART_[TR]X) (.+)", text)}
    sys.path.insert(0, os.path.join(ROOT, "gen"))
    import pins
    ours = {("UART_" if s in ("TX", "RX") else "PIN_") + s: g for g, s in pins.PROBE.items()}
    if theirs != ours:
        sys.exit("debugprobe's pins %s are not this board's %s" % (theirs, ours))
    if one_core:
        out = os.path.join(HERE, "build-probe-emu")
        copy, two, one = os.path.join(out, "debugprobe"), "#define configNUMBER_OF_CORES                   2", "#define configNUMBER_OF_CORES                   1"
        if not os.path.exists(os.path.join(copy, "CMakeLists.txt")):
            shutil.rmtree(copy, ignore_errors=True)
            os.makedirs(copy)
            for name in os.listdir(src):
                if name in ("freertos", "CMSIS_DAP"):
                    os.symlink(os.path.join(src, name), os.path.join(copy, name))
                elif name not in (".git", ".complete", ".gitmodules", ".github"):
                    (shutil.copytree if os.path.isdir(os.path.join(src, name)) else shutil.copy)(os.path.join(src, name), os.path.join(copy, name))
        config = open(os.path.join(src, "src", "FreeRTOSConfig.h")).read()
        if config.count(two) != 1:
            sys.exit("debugprobe's FreeRTOSConfig.h has changed: the line that makes it one core has to follow")
        if open(os.path.join(copy, "src", "FreeRTOSConfig.h")).read() != config.replace(two, one):
            open(os.path.join(copy, "src", "FreeRTOSConfig.h"), "w").write(config.replace(two, one))
        src, out = copy, os.path.join(out, "build" if board_file else "plain")
    run(["cmake", "-S", src, "-B", out, "-DPICO_SDK_PATH=" + kit, "-DPICO_TOOLCHAIN_PATH=/usr", "-DPICO_BOARD=benchpower_probe",
         "-DPICO_BOARD_HEADER_DIRS=" + os.path.join(HERE, "boards"), "-DPICO_NO_PICOTOOL=1", "-DPICO_NO_UF2=1",
         *(["-DCMAKE_PROJECT_debugprobe_INCLUDE=" + os.path.join(HERE, "boards", "benchpower_probe.cmake")] if board_file else [])], env=dict(ENV, PICO_SDK_PATH=kit))
    run(["cmake", "--build", out, "-j", str(min(os.cpu_count() or 4, 8))])
    if one_core:
        return os.path.join(out, "debugprobe_on_benchpower_probe.elf")
    data = open(os.path.join(out, "debugprobe_on_benchpower_probe.bin"), "rb").read()
    with open(os.path.join(out, "debugprobe.uf2"), "wb") as f:
        f.write(uf2(data))
    print("%s: %d bytes, pins as gen/pins.py has them" % (rel(os.path.join(out, "debugprobe.uf2")), len(data)))


def test():
    r = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", os.path.join(HERE, "test")])
    return r.returncode


BOOT_ROM = "c5f9c48c6539f043c423344a53ceaea3774dd1e4c337af49da741a5d259c84bc"
EMU = os.path.join(HERE, "emu")


def emulated(cuts, jobs=8):
    rom = os.path.join(HERE, ".deps", "bootrom.bin")
    if not os.path.exists(rom):
        print("no %s: emu/README.md says where the chip's boot ROM comes from; nothing was emulated" % rel(rom))
        return 0
    if hashlib.sha256(open(rom, "rb").read()).hexdigest() != BOOT_ROM:
        sys.exit("%s is another boot ROM than the one these tests were written with" % rel(rom))
    if subprocess.run([sys.executable, "-B", os.path.join(EMU, "rules.py")]).returncode:
        return 1
    if cuts:
        return subprocess.run([sys.executable, "-B", os.path.join(EMU, "cuts.py"), "--jobs", str(jobs)]).returncode
    sys.path.insert(0, EMU)
    import emu
    os.environ["BENCHPOWER_EMU_SO"] = emu.frozen()                     # built once, and a copy that stays as it is: a source changed meanwhile must not reach half of the tests
    ps = [subprocess.Popen([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", "--part", "%d/%d" % (k + 1, jobs), os.path.join(EMU, "test")],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for k in range(jobs)]
    bad = 0
    for p in ps:
        out = p.communicate()[0]
        print(out.strip().splitlines()[-1] if not p.returncode else out[-6000:], flush=True)
        bad += p.returncode != 0
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", action="store_true", help="the simulator only")
    ap.add_argument("--test", action="store_true", help="and run every test")
    ap.add_argument("--emu", action="store_true", help="only the tests on the emulated board")
    ap.add_argument("--cuts", action="store_true", help="only the emulated board with every wire cut")
    ap.add_argument("--probe", action="store_true", help="the debug probes' firmware, and nothing else")
    ap.add_argument("--owl", action="store_true", help="the firmware for another board's RP2354A, with every pin shut (owl/README.md)")
    ap.add_argument("--owl-test", action="store_true", help="and its tests, on the emulated chip")
    a = ap.parse_args()
    if a.owl or a.owl_test:
        owl()
        if a.owl_test:                                                  # run() stops with the report when one fails
            print(run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", os.path.join(HERE, "owl")]).strip())
        return 0
    if a.probe:
        return probe()
    if a.emu or a.cuts:
        return emulated(a.cuts)
    tables()
    print("%s: the simulated board" % rel(host()), flush=True)
    if not a.host:
        target()
    return test() if a.test else 0


if __name__ == "__main__":
    sys.exit(main())
