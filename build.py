#!/usr/bin/env python3
"""Make everything: values, footprints, circuit, schematic, board, checks, firmware, release. A step whose check fails stops the build.

    python3 build.py                everything, in order
    python3 build.py board          from one step on (values, library, model, schematic, board, firmware, release)
    python3 build.py --only board   just that step

Needs KiCad 10 (tools/kienv.py finds it), numpy and scipy, and for the firmware cmake and arm-none-eabi-gcc 12 or later (firmware/build.py
gets the Pico SDK). No router and no network: the routes (gen/routes.json), the tiles (gen/place/tiles.json) and the order codes
(gen/passives.json) are kept, and tools/route.py, gen/place/solve.py and tools/pick_passives.py make them again when the design asks.
"""
import os, subprocess, sys, time
ROOT = os.path.dirname(os.path.abspath(__file__))
STEPS = [
    ("values", ["gen/design.py"]),
    ("library", ["gen/library.py", "gen/project.py"]),
    ("model", ["gen/build_model.py", "tools/check_pins.py", "tools/fp_dump.py", "tools/check_lands.py"]),
    ("schematic", ["gen/draw.py", "gen/firmware_tables.py"]),
    ("board", ["gen/board.py", "tools/check_board.py", "tools/check_board.py --planted", "tools/drc.py hardware/BenchPower.kicad_pcb --parity --strict", "sim/pi/dc.py hardware/BenchPower.kicad_pcb"]),
    ("firmware", ["firmware/build.py --test", "bringup/run.py --write", "bringup/run.py --sim"]),
    ("release", ["mfg/make_release.py"]),
]


def main():
    a = sys.argv[1:]
    names = [n for n, _ in STEPS]
    only, first = "--only" in a, next((x for x in a if not x.startswith("-")), names[0])
    if first not in names or [x for x in a if x.startswith("-") and x != "--only"]:
        sys.exit(__doc__)
    t0 = time.time()
    for name, scripts in STEPS[names.index(first):][:1 if only else None]:
        print("== " + name, flush=True)
        for s in scripts:
            s = s.split()
            if not os.path.exists(os.path.join(ROOT, s[0])):
                sys.exit("%s is not written yet" % s[0])
            t = time.time()
            r = subprocess.run([sys.executable, os.path.join(ROOT, s[0])] + s[1:], cwd=ROOT)
            if r.returncode:
                sys.exit("FAILED: %s (%d)" % (" ".join(s), r.returncode))
            print("   %s: %.0f s" % (" ".join(s), time.time() - t), flush=True)
    print("all made and checked, %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
