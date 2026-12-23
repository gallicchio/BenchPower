#!/usr/bin/env python3
"""A picture of the board's layers:  python3 tools/plot_board.py BOARD OUT.png LAYER[,LAYER...] [--dpi N] [--crop x0 y0 x1 y1 (board mm)]"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kienv                                                                                               # noqa: E402
a = sys.argv[1:]
dpi = int(a[a.index("--dpi") + 1]) if "--dpi" in a else 200
tmp = os.path.join(os.path.dirname(HERE), "build", "plot_%d.pdf" % os.getpid())                 # of its own: several run at once
kienv.run_cli(["pcb", "export", "pdf", "--mode-single", "--layers", a[2], "--output", tmp, a[0]])
args = ["pdftoppm", "-r", str(dpi), "-png", "-singlefile"]
x0, y0, x1, y1 = map(float, a[a.index("--crop") + 1:a.index("--crop") + 5]) if "--crop" in a else (-3, -3, 203, 153)
k = dpi / 25.4
args += ["-x", str(int((50 + x0) * k)), "-y", str(int((30 + y0) * k)), "-W", str(int((x1 - x0) * k)), "-H", str(int((y1 - y0) * k))]
subprocess.run(args + [tmp, os.path.splitext(a[1])[0]], check=True)
print(a[1])
os.remove(tmp)
