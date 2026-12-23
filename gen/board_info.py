"""The board's identity and paths, in one place."""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAME = "BenchPower"
TITLE = "BenchPower"
TAGLINE = "Isolated USB hub, switched supplies and debug probes for bringing up boards from another room"
REV = "A"
DATE = "2026-12-23"
AUTHORS = "Jason Gallicchio and Claude"
URL = "github.com/gallicchio/BenchPower"
LICENCE = "Hardware CERN-OHL-P-2.0, software MIT"
HW = os.path.join(ROOT, "hardware")
PCB = os.path.join(HW, NAME + ".kicad_pcb")
SCH = os.path.join(HW, NAME + ".kicad_sch")
CHECKS = os.path.join(HW, "checks")
NETLIST = os.path.join(CHECKS, "netlist.net")     # KiCad's netlist of the drawn schematic (gen/draw.py)
RELEASE = os.path.join(ROOT, "mfg", "release")
