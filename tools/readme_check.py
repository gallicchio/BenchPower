#!/usr/bin/env python3
"""Are the numbers of README.md those of the files they come from?

    python3 tools/readme_check.py              exit 1 if one is not, or if its sentence is no longer there
    python3 tools/readme_check.py --planted    every number changed by one in turn: each must be noticed

README.md is written by hand, and what it says of the tests, the steps, the board and the simulations can fall behind them.
Each row below is a sentence of it and where its number is made.
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "gen"), os.path.join(ROOT, "bringup")]
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def one(pattern, *p):
    m = re.search(pattern, read(*p))
    assert m, "%s: no %r" % (os.path.join(*p), pattern)
    return float(m.group(1))


def tests(folder):
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", "."], cwd=os.path.join(ROOT, folder), capture_output=True, text=True).stdout
    return float(re.search(r"(\d+) tests collected", out).group(1))


def board():
    t = read("hardware", "BenchPower.kicad_pcb")
    names = re.findall(r'\n\t\(footprint "([^"]+)"', t)
    holes = sum("MountingHole" in n for n in names)
    return len(names) - holes, holes, len(re.findall(r'"[^"]+\.Cu" (?:signal|power|mixed)', t))


def firmware_watts():
    """What the firmware counts for supplies 1 to 3 at 60 W and the 5 V rail at 8 A, and what it allows."""
    c = read("firmware", "src", "outlet.c")
    v = {k: float(x) for k, x in re.findall(r"#define (\w+) ([\d.]+)f", c + read("firmware", "src", "board_tables.h"))}
    return 3 * v["SUPPLY_WATTS"] / v["EFF_SUPPLY"] + v["RAIL_AMPS"] * v["RAIL_VOLTS"] / v["EFF_RAIL"] + v["OWN_WATTS"], v["BUDGET_WATTS"], v["RAIL_AMPS"], v["RAIL_VOLTS"], v["OUT12_AMPS"]


def rows():
    import design, steps
    parts, holes, layers = board()
    heat, allowed, rail_a, rail_v, out_a = firmware_watts()
    most = design.V["MOST_A"]
    pages = len([f for f in os.listdir(os.path.join(ROOT, "hardware")) if f.endswith(".kicad_sch")])
    words = dict(zip("one two three four five six seven eight".split(), range(1, 9)))
    return [
        (r"(\d+) tests use a model", tests("firmware/test"), "firmware/test"),
        (r"Another (\d+) run the compiled", tests("firmware/emu"), "firmware/emu"),
        (r"one at a time, (\d+) in all", one(r"in turn, (\d+) of them", "firmware", "README.md"), "firmware/README.md"),
        (r"Of the \[(\d+) steps for the first board\]", len(steps.STEPS), "bringup/steps.py"),
        (r"the (\d+) that need no hand-held meter", sum(not s["meter"] for s in steps.STEPS), "bringup/steps.py"),
        (r"(\d+) parts, all on top", parts, "the board file"),
        (r"(\w+) M3 holes", holes, "the board file"),
        (r"(\w+) layers, \d+ parts", layers, "the board file"),
        (r"\[a PDF of (\d+) pages\]", pages, "hardware/*.kicad_sch"),
        (r"\| ([\d.]+) V, 8 A in all; 1", rail_v, "gen/design.py"),
        (r"V, ([\d.]+) A in all; 1\.5 A", rail_a, "firmware/src/outlet.c"),
        (r"a command can allow (\d+) A", most["USBA"], "gen/design.py"),
        (r"3 A each, (\d+) A in all \|", out_a, "firmware/src/outlet.c"),
        (r"(\d+) mV lost in the copper with five", one(r"USB 1 to 5 at 2 A \| (\d+) mV", "docs", "COPPER.md"), "docs/COPPER.md"),
        (r"(\d+) mV lost along the 12 V bus", one(r"12 V bus, 20 A: [^|]*\| (\d+) mV", "docs", "COPPER.md"), "docs/COPPER.md"),
        (r"phase margin (\d+)°", one(r"supplies (\d+) degrees or more alone", "sim", "README.md"), "sim/README.md"),
        (r"(\d+)° with 2200", one(r"alone, (\d+) with 2200 uF", "sim", "README.md"), "sim/README.md"),
        (r"(\d+)° with 10 mF", one(r"2200 uF, (\d+) with 10 mF", "sim", "README.md"), "sim/README.md"),
        (r"\| (\d+) °C at the hottest", one(r"hottest chip (\d+) C in a room of 25", "sim", "README.md"), "sim/README.md"),
        (r"room of 40 °C (\d+) °C", one(r"room of 25, (\d+) C at 40", "sim", "README.md"), "sim/README.md"),
        (r"firmware counts it as (\d+) W", round(heat), "firmware/src/outlet.c"),
        (r"W and allows (\d+)\.", allowed, "firmware/src/outlet.c"),
        (r"live, ([\d.]+) V at the worst", one(r"inside its limits; ([\d.]+) V of 40", "sim", "README.md"), "sim/README.md"),
        (r"inputs stay under (\d+) V", one(r"inputs stay under (\d+) V", "sim", "README.md"), "sim/README.md"),
        (r"\| ([\d.]+) ms just over", one(r"just over it after ([\d.]+) \(", "docs", "COMMANDS.md"), "docs/COMMANDS.md"),
        (r"the limit, ([\d.]+) ms at four", one(r"is off after ([\d.]+) ms", "docs", "COMMANDS.md"), "docs/COMMANDS.md"),
    ], words


def faults(text, table, words):
    out = []
    for pattern, true, source in table:
        m = re.search(pattern, text)
        said = None if not m else words.get(m.group(1)) if m.group(1).isalpha() else float(m.group(1))
        if said is None or abs(said - true) > 1e-6:
            out.append((pattern, "README.md says %s, %s says %g" % (m.group(1) if m else "nothing", source, true)))
    return out


def main():
    table, words = rows()
    text = read("README.md")
    bad = faults(text, table, words)
    if "--planted" in sys.argv:
        blind = []
        for row in table:
            m = re.search(row[0], text)
            other = "ten" if m.group(1).isalpha() else "%g" % (float(m.group(1)) + 1)
            blind += [] if faults(text[:m.start(1)] + other + text[m.end(1):], [row], words) else [row[0]]
        print("readme_check: planted faults seen: %d of %d%s" % (len(table) - len(blind), len(table), " BLIND TO " + "; ".join(blind) if blind else ""))
        return bool(blind or bad)
    for pattern, why in bad:
        print("  %-40s %s" % (pattern, why))
    print("readme_check: %d numbers of README.md held against their files, %d wrong" % (len(table), len(bad)))
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
