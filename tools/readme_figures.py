#!/usr/bin/env python3
"""The pictures of README.md and the schematic's PDF, made from the files as they are.

    python3 tools/readme_figures.py             all of them
    python3 tools/readme_figures.py sch         the schematic's alone: its PDF, and USB port 5 as a picture
    python3 tools/readme_figures.py pdf         the schematic's PDF alone, with nothing but KiCad: a step of build.py
    python3 tools/readme_figures.py render      the board's alone: KiCad's 3D view from a corner, the top, the bottom

Needs poppler's pdftoppm, and Pillow ($BENCHPOWER_EM's Python, or the environment "em"). Writes docs/BenchPower_schematic.pdf and
docs/images/*.png. The pictures are no step of build.py: run it when the board's look has changed. After BenchRF's.
"""
import os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import board_info as BI, kienv                                                                             # noqa: E402
EM = os.environ.get("BENCHPOWER_EM") or os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
OUT, WORK = os.path.join(ROOT, "docs", "images"), os.path.join(ROOT, "build", "figures")
PDF = os.path.join(ROOT, "docs", BI.NAME + "_schematic.pdf")
# name -> the view's options, and the width of the picture in pixels
RENDERS = {"board_iso": (["--side", "top", "--rotate", "-45,0,20", "--perspective", "--zoom", "1.0", "-w", "3000", "-h", "2100"], 1800),
           "board_top": (["--side", "top", "--zoom", "1.3", "-w", "2800", "-h", "2000"], 1800),
           "board_bottom": (["--side", "bottom", "--zoom", "1.3", "-w", "2800", "-h", "2000"], 1800)}
WINDOW = ("usbc", (22, 43, 412, 284))                                                                      # the sheet, and the window on it in mm: USB port 5
SHRINK = """
import sys
from PIL import Image, ImageChops
src, dst, width, crop = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] == "1"
im = Image.open(src).convert("RGBA")
white = Image.new("RGBA", im.size, (255, 255, 255, 255)); white.alpha_composite(im); im = white.convert("RGB")
if crop:
    b = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).point(lambda v: 255 if v > 12 else 0).getbbox()
    im = im.crop((max(0, b[0] - 14), max(0, b[1] - 14), min(im.width, b[2] + 14), min(im.height, b[3] + 14)))
if im.width > width:
    im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
im.quantize(256, dither=Image.Dither.FLOYDSTEINBERG if crop else Image.Dither.NONE).save(dst, optimize=True)
"""


def shrink(name, width, crop=False):
    """The picture cut to what is on it, at the width asked for, with 256 colours: a tenth of the bytes, nothing to see of it."""
    subprocess.check_call([EM, "-c", SHRINK, os.path.join(WORK, name + ".png"), os.path.join(OUT, name + ".png"), str(width), "1" if crop else "0"])


def pdf():
    """The PDF was made by hand with the pictures until 2026-12-23, and then showed the values of the day before."""
    root = os.path.join(BI.HW, BI.NAME + ".kicad_sch")
    kienv.run_cli(["sch", "export", "pdf", "-o", PDF, root])
    raw, stamp = open(PDF, "rb").read(), BI.DATE.replace("-", "").encode()                                 # the revision's day for the hour of plotting: the same sheets give the same file
    open(PDF, "wb").write(re.sub(rb"(/(?:Creation|Mod)Date ?\(D:)[\d:]+", lambda m: m.group(1) + stamp + b"000000", raw))
    return root


def schematic():
    root = pdf()
    pages = dict(re.findall(r'"Sheetfile" "(\w+)\.kicad_sch".*?\(page "(\d+)"\)', open(root).read(), re.S))
    (sheet, box), k = WINDOW, 450 / 25.4
    subprocess.check_call(["pdftoppm", "-r", "450", "-f", pages[sheet], "-l", pages[sheet], "-png", "-singlefile", "-x", str(int(box[0] * k)), "-y", str(int(box[1] * k)),
                           "-W", str(int((box[2] - box[0]) * k)), "-H", str(int((box[3] - box[1]) * k)), PDF, os.path.join(WORK, "schematic_port")])
    shrink("schematic_port", 2200)                                                                         # plotted fine and scaled down: directly, thin and bold lines come out alike
    return "%d pages" % (len(pages) + 1)


def render(name):
    args, width = RENDERS[name]
    kienv.run_cli(["pcb", "render", "--quality", "high", "--background", "transparent", "-o", os.path.join(WORK, name + ".png")] + args + [BI.PCB])
    shrink(name, width, crop=True)
    return name


def main(what):
    os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
    if what == ["pdf"]:
        return pdf()
    what = what or ["sch", "render"]
    with ThreadPoolExecutor(4) as pool:
        jobs = ([pool.submit(schematic)] if "sch" in what else []) + ([pool.submit(render, n) for n in RENDERS] if "render" in what else [])
        print("made: " + ", ".join(j.result() for j in jobs))
    for f in sorted(os.listdir(OUT)):
        print("  docs/images/%-20s %4d kB" % (f, os.path.getsize(os.path.join(OUT, f)) // 1024))


if __name__ == "__main__":
    main(sys.argv[1:])
