"""The board's copper layers and what each carries, in one place for the copper, the router and the checks.

Six layers on JLCPCB's JLC06161H-7628 (their layer stack-up dialog, 2026-10-09: 1 oz outer, 0.5 oz inner):

    F.Cu    0.035    parts, power pours, USB pairs
            0.2104   7628 prepreg
    In1.Cu  0.0152   ground, solid: the reference of the pairs on the top
            0.4      core
    In2.Cu  0.0152   signals
            0.2028   prepreg
    In3.Cu  0.0152   the supplies: 12 V, 5 V and 3.3 V, each a region
            0.4      core
    In4.Cu  0.0152   ground, solid
            0.2104   7628 prepreg
    B.Cu    0.035    signals, and the programmable supplies' way to the USB-C ports
"""
NAME = "JLC06161H-7628"
LAYERS = [("F.Cu", "copper", 0.035), ("dielectric 1", "prepreg", 0.2104), ("In1.Cu", "copper", 0.0152), ("dielectric 2", "core", 0.4), ("In2.Cu", "copper", 0.0152),
          ("dielectric 3", "prepreg", 0.2028), ("In3.Cu", "copper", 0.0152), ("dielectric 4", "core", 0.4), ("In4.Cu", "copper", 0.0152), ("dielectric 5", "prepreg", 0.2104), ("B.Cu", "copper", 0.035)]
COPPER = [n for n, k, _ in LAYERS if k == "copper"]
GROUND = ["In1.Cu", "In4.Cu"]
SIGNAL = ["F.Cu", "In2.Cu", "B.Cu"]
VIA, VIA_FINE = (0.45, 0.25), (0.35, 0.2)               # diameter, drill; the fine one in pads under 0.45 mm wide and at the chips' pins
ER = {"prepreg": 4.4, "core": 4.6}                    # JLCPCB's impedance calculator, 7628 and core; measured by nobody here
MASK = 0.01
FINISH = "ENIG"
PAIR = (0.22, 0.15)                                     # leg, gap: 90 ohm between the legs over 0.2104 mm (sim/usb_pair.py)
