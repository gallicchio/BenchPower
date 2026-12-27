#!/usr/bin/env python3
"""The board between two screws as a simple beam: how far it bends and how much the surface stretches when a plug pushes on its middle. An estimate: a strip w of the board helps."""
E, T, F = 22e3, 1.55, 10.0      # N/mm2 (FR4, 18 to 24 thousand), mm, N (a plug pushed in askew; the maker's insertion force is along the board, not across it)
for name, L in (("lower edge, between the screws at x = 4.5 and 195.5", 191), ("right edge, y = 4.5 to 145.5", 141), ("lower edge with three feet", 191 / 4)):
    for w in (50, 80):
        if w > 1.5 * L:
            continue
        print("%-55s strip %2d mm: %.2f mm, %4.0f microstrain" % (name, w, F * L ** 3 / (4 * E * w * T ** 3), 1e6 * 6 * F * L / (4 * w * T ** 2 * E)))
