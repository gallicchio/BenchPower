"""Where every tile stands on the board, and so every part: the only place that knows both.

Board coordinates are millimetres from the top left corner, x right, y down. USB on the front (bottom) edge, the 12 V
outputs and the input on the back (top), the supplies on the right, the PC's socket, the debug and the Qwiic sockets on
the left.
"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "place")]
W, H, RADIUS = 200.0, 150.0, 3.0
HOLES = [(4.5, 4.5), (195.5, 4.5), (4.5, 145.5), (195.5, 145.5), (62.0, 80.0)]                    # M3
# Dots for the placing machine's camera: 1 mm of copper in a 2 mm opening of the mask, 5 mm from the edge (JLCPCB's page asks that). Three in an L for the whole board, and
# one at each end of the two rows of 0.4 mm ball grids (U1102 to U1402, U1503 to U1803), where they push no part's name away.
FIDUCIALS = [(5.5, 11.0), (189.5, 5.5), (10.0, 144.0), (25.9, 122.75), (81.4, 122.75), (104.6, 130.35), (160.35, 130.6)]
# tile, its instance (added to the references' numbers), its top left corner on the board, its turn (counter-clockwise)
PLACED = []
for n in range(8):
    PLACED.append(("out12", 100 * n, (10.0 + 13.5 * n, 0.0), 180))
    PLACED.append(("usba" if n < 4 else "usbc", 100 * (n % 4), (14.0 + 18.5 * n, 108.0), 0))
for n in range(4):
    PLACED.append(("supply", 100 * n, (139.0, 8.0 + 25.0 * n), 90))
PLACED += [("intake", 0, (118.5, 0.0), 180), ("buck3", 0, (119.0, 65.0), 0), ("buck5", 0, (163.0, 110.5), 0),
           ("pc", 0, (0.0, 37.0), 270), ("probe", 0, (0.0, 60.0), 270), ("probe", 50, (0.0, 83.5), 270), ("strip", 0, (0.0, 107.0), 270),
           ("h0", 0, (31.0, 37.0), 0), ("hs", 0, (34.5, 59.0), 0), ("ha", 0, (46.0, 84.5), 0), ("hc", 0, (119.2, 84.5), 0),
           ("controller", 0, (52.5, 37.0), 90), ("analog", 0, (79.5, 37.0), 0), ("contacts", 0, (89.3, 64.5), 0), ("expander12", 0, (76.5, 67.0), 0), ("io_a", 0, (66.6, 87.0), 0), ("io_c", 0, (88.2, 87.0), 0)]
EXTRA = {"TH501": (161.75, 56.5, 90)}                                                           # between supplies 2 and 3, 12.5 mm from the chip of each
EXTRA.update({"C%d" % (1514 + 100 * n): (94.075 + 18.5 * n, 108.9 if n == 2 else 107.25, 0) for n in range(4)})      # 22 uF where a supply's lane comes up to a USB-C port's second fuse: above the tile; USB7's data pair passes there


def rename(ref, add):
    return re.sub(r"\d+", lambda m: str(int(m.group()) + add), ref)


def out(p, size, at, turn):
    """A tile's point on the board."""
    (x, y), (w, h), (x0, y0) = p, size, at
    return [(x0 + x, y0 + y), (x0 + y, y0 + w - x), (x0 + w - x, y0 + h - y), (x0 + h - y, y0 + x)][turn // 90 % 4]


def back(p, size, at, turn):
    """A board's point in a tile."""
    (w, h), x, y = size, p[0] - at[0], p[1] - at[1]
    return [(x, y), (w - y, x), (w - x, h - y), (y, h - x)][turn // 90 % 4]


def positions(tiles, answers):
    """{reference: (x, y, rotation)} on the board, from the solved tiles; a tile not solved yet stands at its middle."""
    P = dict(EXTRA)
    for name, add, at, turn in PLACED:
        t = tiles[name]
        for r in t["parts"]:
            x, y, rot = answers.get(name, {}).get("at", {}).get(r, (t["size"][0] / 2, t["size"][1] / 2, 0))
            X, Y = out((x, y), t["size"], at, turn)
            assert rename(r, add) not in P, rename(r, add)
            P[rename(r, add)] = (round(X, 3), round(Y, 3), (rot + turn) % 360)
    return P


def answers():
    return json.load(open(os.path.join(HERE, "place", "tiles.json")))
