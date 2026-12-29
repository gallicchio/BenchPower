#!/usr/bin/env python3
"""Make everything: values, footprints, circuit, schematic, board, checks, firmware, release. A step whose check fails stops the build.

    python3 build.py                everything
    python3 build.py board          one stage and all after it (values, library, model, schematic, board, firmware, release)
    python3 build.py --only board   just that stage
    python3 build.py -j 1           one step at a time, in the order below

Steps that do not need each other run side by side, at most JOBS at once; each one's output is printed whole when it ends.

Needs KiCad 10 (tools/kienv.py finds it), numpy and scipy, for tools/plotted.py a python with shapely, and for the firmware cmake and arm-none-eabi-gcc 12 or later (firmware/build.py
gets the Pico SDK). No router and no network: the routes (gen/routes.json), the tiles (gen/place/tiles.json) and the order codes
(gen/passives.json) are kept, and tools/route.py, gen/place/solve.py and tools/pick_passives.py make them again when the design asks.
"""
import os, subprocess, sys, time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
ROOT = os.path.dirname(os.path.abspath(__file__))
PCB = "hardware/BenchPower.kicad_pcb"
JOBS = 6
# stage, what to run, and the scripts whose files it reads (named by their first word; a stage's name means all of it)
STEPS = [
    ("values", "gen/design.py", []),
    ("library", "gen/library.py", ["values"]),
    ("library", "gen/project.py", ["values"]),
    ("model", "gen/build_model.py", ["library"]),
    ("model", "gen/jacks.py", ["gen/build_model.py"]),
    ("model", "tools/check_pins.py", ["gen/build_model.py"]),
    ("model", "tools/fp_dump.py", ["gen/build_model.py"]),
    ("model", "tools/check_lands.py", ["tools/fp_dump.py"]),
    ("model", "mfg/check_lands.py --self-test", []),
    ("schematic", "gen/draw.py", ["model"]),
    ("schematic", "gen/draw.py --planted", ["model"]),
    ("schematic", "tools/readme_figures.py pdf", ["gen/draw.py"]),
    ("schematic", "tools/sch_text_check.py", ["tools/readme_figures.py pdf"]),
    ("schematic", "tools/sch_text_check.py --planted", ["tools/readme_figures.py pdf"]),
    ("schematic", "gen/firmware_tables.py", ["model"]),
    ("board", "gen/board.py", ["schematic"]),
    ("board", "tools/check_board.py", ["gen/board.py"]),
    ("board", "tools/check_board.py --planted", ["gen/board.py"]),
    ("board", "tools/silk_marks.py", ["gen/board.py"]),
    ("board", "tools/silk_marks.py --planted", ["gen/board.py"]),
    ("board", "tools/drc.py %s --parity --strict" % PCB, ["gen/board.py"]),
    ("board", "sim/pi/dc.py", ["gen/board.py"]),
    ("board", "sim/spice/i2c.py", ["gen/board.py"]),
    ("board", "sim/spice/digital.py", ["gen/board.py"]),
    ("board", "sim/spice/crosstalk.py", ["gen/board.py"]),
    ("board", "sim/spice/loops.py", ["values"]),
    ("board", "sim/spice/ring.py", ["values"]),
    ("firmware", "firmware/build.py --test", ["schematic"]),
    ("firmware", "firmware/build.py --emu", ["firmware/build.py --test"]),
    ("firmware", "bringup/run.py --write", ["firmware/build.py --test"]),
    ("firmware", "bringup/run.py --sim", ["bringup/run.py --write"]),
    ("firmware", "tools/readme_check.py", ["schematic", "board"]),
    ("firmware", "tools/readme_check.py --planted", ["schematic", "board"]),
    ("release", "mfg/make_release.py", ["board", "firmware"]),
    ("release", "mfg/check_lands.py %s mfg/lands.json --report mfg/release/FOOTPRINT_CHECK.txt" % PCB, ["mfg/make_release.py"]),
    ("release", "tools/plotted.py", ["mfg/make_release.py"]),
    ("release", "tools/plotted.py --planted", ["mfg/make_release.py"]),
]


def needs(step, steps):
    """The steps of this run that must end before it."""
    return {s for s in steps for n in step[2] if s is not step and (s[0] == n or s[1] == n or s[1].split()[0] == n)}


def run(step):
    t, s = time.time(), step[1].split()
    r = subprocess.run([sys.executable, os.path.join(ROOT, s[0])] + s[1:], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return step, r.returncode, r.stdout, time.time() - t


def main():
    a, jobs = sys.argv[1:], JOBS
    if "-j" in a:
        k = a.index("-j"); jobs = int(a[k + 1]); del a[k:k + 2]
    names = list(dict.fromkeys(s[0] for s in STEPS))
    only, first = "--only" in a, next((x for x in a if not x.startswith("-")), names[0])
    if first not in names or [x for x in a if x.startswith("-") and x != "--only"]:
        sys.exit(__doc__)
    keep = [first] if only else names[names.index(first):]
    steps = [(g, c, tuple(n)) for g, c, n in STEPS if g in keep]
    t0, left, done, live, bad = time.time(), list(steps), set(), set(), []
    with ThreadPoolExecutor(jobs) as pool:
        while live or (left and not bad):
            for s in [s for s in left if needs(s, steps) <= done and not bad][:jobs - len(live)]:
                left.remove(s); live.add(pool.submit(run, s))
            ready, live = wait(live, return_when=FIRST_COMPLETED)
            for f in ready:
                step, code, out, dt = f.result()
                print("== %s: %s, %.0f s%s\n%s" % (step[0], step[1], dt, "" if code == 0 else ", FAILED (%d)" % code, out.rstrip()), flush=True)
                done.add(step)
                if code:
                    bad.append(step[1])
    if bad:
        sys.exit("FAILED: " + ", ".join(bad))
    assert len(done) == len(steps)
    print("all made and checked: %d steps, %.0f s" % (len(done), time.time() - t0))


if __name__ == "__main__":
    main()
