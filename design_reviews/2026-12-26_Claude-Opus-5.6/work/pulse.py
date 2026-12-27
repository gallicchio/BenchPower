"""What the 0.47 ohm at the PC's plug (R102, 0603, 0.1 W) takes each time a live cable goes in: peak current and power, energy, and the resistor's own heating if none of it
left the film. The same model and corners as pcplug.py, estimates like those. The film: 0.8 x 0.8 mm and 10 um thick (estimate), 3 J/cm3/K."""
import math
from pcplug import CABLES

FILM = 0.8 * 0.8 * 0.010 * 1e-3 * 3.0                             # J/K


def pulse(v0, lc, rc, r, c, esr=5e-3, dt=2e-9):
    i = vc = e = top = 0.0
    for _ in range(12000):
        i += (v0 - (rc + r) * i - vc - esr * i) / (lc + 0.1e-6) * dt; vc += i / c * dt; e += r * i * i * dt; top = max(top, abs(i))
    return top, r * top * top, e


for name, l, r in CABLES:
    a, w, e = max(pulse(5.25, l, r, 0.47, c) for c in (3.0e-6, 4.7e-6))
    print("%-14s %4.1f A, %5.1f W at the peak, %3.0f uJ, film %.1f K warmer" % (name, a, w, e * 1e6, e / FILM))
print("running: 60 mA (the isolator's PC side, its load in pcplug.py): %.0f mV, %.1f mW of 100" % (0.47 * 60, 0.47 * 0.06 ** 2 * 1e3))
