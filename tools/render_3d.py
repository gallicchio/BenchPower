#!/usr/bin/env python3
"""The README's 3D pictures of the board, from hardware/BenchPower.kicad_pcb.

    python3 tools/render_3d.py                 docs/images/render_*.webp
    python3 tools/render_3d.py --draft [VIEW]  small and quick, into build/render3d/draft/, to look at while working

KiCad plots copper, mask, paste and silkscreen, which become the board's surface, and exports its own models of the parts. The connectors it has none of are
built from their data sheets' drawings (render3d/bodies.py, FreeCAD); render3d/scene.py puts it all together in Blender and renders it. Nothing in hardware/
or mfg/ is changed: KiCad works on a copy in build/render3d/, and what the pictures show is only as true as these models.
Needs Blender (4.2 or later), FreeCAD's freecadcmd, pdftoppm, and the Python of $BENCHPOWER_EM with numpy and Pillow.
"""
import concurrent.futures, json, math, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "gen")]
import kienv

WORK, IMAGES, HW = os.path.join(ROOT, "build", "render3d"), os.path.join(ROOT, "docs", "images"), os.path.join(ROOT, "hardware")
EM = os.environ.get("BENCHPOWER_EM") or os.path.expanduser("~/.local/micromamba/envs/em/bin/python")
PAGE, SIZE, THICK, DPMM = (50.0, 30.0), (200.0, 150.0), 1.6, 32          # the board's corner on KiCad's page, its size, and the plots' dots a millimetre
LAYERS = ["%s.%s" % (s, l) for s in "FB" for l in ("Cu", "Mask", "Paste", "Silkscreen")]
OURS = "${KIPRJMOD}/lib/BenchPower.3dshapes/%s.wrl"
# a KiCad model of the same outline as the plain body the board file names: the same pins and shell, to 0.03 mm in width and depth (the LQFP is 0.3 mm taller than our TQFP;
# the Molex socket's insulator reaches further back than the DS1095's, and render3d/scene.py cuts it: 14.0 - 2.71 - 10.28 = 1.01 mm behind the pins, by Connfly's drawing)
SAME = {"DS1095": "Connector_USB.3dshapes/USB_A_Molex_67643_Horizontal.step", "TYPE-C-31-M-12": "Connector_USB.3dshapes/USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal.step",
        "TQFP-32_5x5": "Package_QFP.3dshapes/LQFP-32_5x5mm_P0.5mm.step"}
# view: (size in pixels, where the camera looks from as (degrees round from the board's right, degrees up), millimetres of the picture's width at the board, what it looks at, lens or 0 for a flat view)
VIEWS = {
    "render_hero": dict(size=(2000, 1400), round=-64, up=40, width=262, target=(101, -80, 0), lens=85),
    "render_top": dict(size=(2000, 1580), round=-90, up=90, width=208, target=(100, -71.4, 0), lens=0),
    "render_bottom": dict(size=(2000, 1580), round=-90, up=-90, width=208, target=(100, -71.4, 0), lens=0),
    "render_power": dict(size=(2000, 1300), round=56, up=36, width=250, target=(101, -70, 0), lens=85),
    "render_usb": dict(size=(2000, 1000), round=-104, up=27, width=128, target=(84, -130, 3), lens=85),
}


def cli(args):
    """kicad-cli with a temporary directory of its own: several at once write one $tempfile$ there and spoil each other's, at times without an error (ECP5-white-rabbit)."""
    with tempfile.TemporaryDirectory(dir=WORK) as t:
        r = subprocess.run(kienv.cli() + args, env=dict(os.environ, TMPDIR=t), capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("kicad-cli %s: %s" % (" ".join(args[:3]), (r.stdout + r.stderr)[-1500:]))


def plain_copy():
    """The board in WORK with KiCad's models where one fits, and without the plain bodies: returns the places of those."""
    shutil.copy(os.path.join(HW, "BenchPower.kicad_pro"), WORK)
    lib = os.path.join(WORK, "lib")
    if not os.path.islink(lib):
        os.symlink(os.path.relpath(os.path.join(HW, "lib"), WORK), lib)
    t = open(os.path.join(HW, "BenchPower.kicad_pcb")).read()
    for k, v in SAME.items():
        assert OURS % k in t, k
        t = t.replace(OURS % k, "${KICAD10_3DMODEL_DIR}/" + v)
    put, out, joints = [], [], []
    for part in re.split(r"(?=\n\t\(footprint )", t):
        m = re.search(r'\n\t\t\(model "%s"[\s\S]*?\n\t\t\)' % re.escape(OURS).replace("%s", r"([^\"/]+)"), part)
        if m:
            x, y, a = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", part).groups()
            assert '\n\t\t(layer "F.Cu")' in part
            put.append(dict(body=m.group(1), at=[float(x) - PAGE[0], PAGE[1] - float(y)], turn=float(a or 0)))
            part = part[:m.start()] + part[m.end():]
        out.append(part)
        at = re.search(r"\n\t\t\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)", part)
        for px, py, pa, w, h, oval, dw, dh in re.findall(r'\(pad "\w+" thru_hole \w+\s+\(at ([-\d.]+) ([-\d.]+)(?: ([-\d.]+))?\)\s+\(size ([\d.]+) ([\d.]+)\)\s+\(drill (oval )?([\d.]+)(?: ([\d.]+))?', part):
            if float(dw) >= 0.6:
                (fx, fy, fa), c = (float(v or 0) for v in at.groups()), None
                c, s = math.cos(math.radians(fa)), math.sin(math.radians(fa)); qx, qy = float(px), float(py)
                joints.append([fx + qx * c + qy * s - PAGE[0], PAGE[1] - (fy - qx * s + qy * c), float(pa or 0), float(w), float(h), float(dw), float(dh or dw)])
    open(os.path.join(WORK, "BenchPower.kicad_pcb"), "w").write("".join(out))
    holes = [[float(x) - PAGE[0], PAGE[1] - float(y)] for x, y in re.findall(r'\n\t\(footprint "MountingHole[\s\S]*?\n\t\t\(at ([-\d.]+) ([-\d.]+)', t)]
    return put, holes, joints


def plot(layer):
    f = os.path.join(WORK, layer.replace(".", "_"))
    cli(["pcb", "export", "pdf", "-o", f + ".pdf", "--layers", layer, "--black-and-white", "--drill-shape-opt", "0", "--mode-single", os.path.join(WORK, "BenchPower.kicad_pcb")])
    subprocess.run(["pdftoppm", "-r", str(25.4 * DPMM), "-gray", "-singlefile", "-x", str(int(PAGE[0] * DPMM)), "-y", str(int(PAGE[1] * DPMM)), "-W", str(int(SIZE[0] * DPMM)),
                    "-H", str(int(SIZE[1] * DPMM)), f + ".pdf", f], check=True)


def models():
    cli(["pcb", "export", "glb", "-f", "-o", os.path.join(WORK, "parts.glb"), "--no-dnp", "--no-board-body", "--user-origin", "%gx%gmm" % PAGE, os.path.join(WORK, "BenchPower.kicad_pcb")])


def bodies():
    r = subprocess.run(["freecadcmd", os.path.join(HERE, "render3d", "bodies.py")], env=dict(os.environ, RENDER_OUT=os.path.join(WORK, "bodies")), capture_output=True, text=True)
    n = r.stdout.count("BODY ")
    if n < 12:
        raise SystemExit("FreeCAD built %d of 12 bodies: %s" % (n, r.stderr[-800:]))


def surface(side):
    """The board's surface as three pictures: colour, (metal, roughness), and height. Runs in the Python with numpy."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    Image.MAX_IMAGE_PIXELS = None
    get = lambda l: 1 - np.asarray(Image.open(os.path.join(WORK, "%s_%s.pgm" % (side, l))), np.float32) / 255
    cu, op, paste, silk = (get(l) for l in ("Cu", "Mask", "Paste", "Silkscreen"))
    rgb = lambda *c: np.array(c, np.float32)
    mix = lambda a, b, k: a * (1 - k[..., None]) + b * k[..., None]
    thru = Image.new("L", (cu.shape[1], cu.shape[0])); pen = ImageDraw.Draw(thru)              # a pin's pad has solder on both sides
    for x, y, a, w, h, *_ in json.load(open(os.path.join(WORK, "put.json")))["joints"]:
        r = 0.56 * max(w, h); pen.ellipse([(x - r) * DPMM, (-y - r) * DPMM, (x + r) * DPMM, (-y + r) * DPMM], fill=255)
    thru = np.asarray(thru, np.float32) / 255; tin = np.maximum(paste, thru) * op
    # JLCPCB's green, over bare laminate and over copper; the open places: laminate, gold, and solder where paste was printed
    c = mix(rgb(9, 62, 36), rgb(17, 98, 52), cu)
    c = mix(c, mix(mix(rgb(150, 140, 96), rgb(226, 180, 98), cu), rgb(196, 198, 202), tin), op)
    ink = silk * (1 - op); c = mix(c, rgb(236, 238, 234), ink)
    metal = op * np.maximum(cu, tin)
    rough = (0.34 * (1 - op) + op * (0.30 * (1 - tin) + 0.36 * tin)) * (1 - ink) + 0.75 * ink
    high = 0.55 * cu + 0.22 * (1 - op) + 0.12 * ink + 0.6 * tin
    save = lambda a, n: Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(WORK, "%s_%s.png" % (side, n)), compress_level=1)
    save(c, "colour"); save(np.dstack([metal, rough, 0 * metal]) * 255, "finish")
    Image.fromarray(np.clip(high / 1.5 * 255, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0)).save(os.path.join(WORK, "%s_height.png" % side), compress_level=1)


def finish(name, src, dst):
    """Crop to what is there and write a WebP with its transparency."""
    from PIL import Image
    im = Image.open(src).convert("RGBA")
    a = im.getchannel("A").point(lambda v: 255 if v > 3 else 0).getbbox()
    im.crop(a).save(dst, quality=88, alpha_quality=90, method=6)
    print("%s: %d x %d, %d kB" % (os.path.relpath(dst, ROOT), a[2] - a[0], a[3] - a[1], os.path.getsize(dst) // 1000))


def main(argv):
    draft = "--draft" in argv; want = [a for a in argv if a in VIEWS] or list(VIEWS)
    if argv[:1] == ["--surface"]:
        return surface(argv[1])
    if argv[:1] == ["--finish"]:
        return finish(*argv[1:4])
    os.makedirs(WORK, exist_ok=True)
    if "--again" not in argv:                                            # (--again: the same board, only the scene changed)
        put, holes, joints = plain_copy()
        with concurrent.futures.ThreadPoolExecutor(10) as ex:
            jobs = [ex.submit(plot, l) for l in LAYERS] + [ex.submit(models), ex.submit(bodies)]
            [j.result() for j in jobs]
            json.dump(dict(put=put, holes=holes, joints=joints), open(os.path.join(WORK, "put.json"), "w"))
            list(ex.map(lambda s: subprocess.run([EM, os.path.abspath(__file__), "--surface", s], check=True), "FB"))
    out = os.path.join(WORK, "draft") if draft else os.path.join(WORK, "full"); os.makedirs(out, exist_ok=True)
    pins = float(re.search(r'\n\t\(footprint "[^"]*DS1095"[\s\S]*?\n\t\t\(at [-\d.]+ ([-\d.]+)', open(os.path.join(HW, "BenchPower.kicad_pcb")).read()).group(1))
    spec = dict(json.load(open(os.path.join(WORK, "put.json"))), work=WORK, size=SIZE, thick=THICK, usb_a_back=PAGE[1] - pins + 1.01, samples=48 if draft else 256, threads=max(2, (os.cpu_count() or 4) - 4),
                views=[dict(VIEWS[v], out=os.path.join(out, v + ".png"), scale=0.5 if draft else 1.0) for v in want])
    json.dump(spec, open(os.path.join(WORK, "scene.json"), "w"), indent=1)
    r = subprocess.run(["nice", "blender", "-b", "--factory-startup", "-P", os.path.join(HERE, "render3d", "scene.py"), "--", os.path.join(WORK, "scene.json")], capture_output=True, text=True)
    open(os.path.join(WORK, "blender.log"), "w").write(r.stdout + r.stderr)
    done = re.findall(r"RENDERED (\S+)", r.stdout)
    if len(done) != len(want):
        raise SystemExit("Blender made %d of %d pictures; build/render3d/blender.log ends:\n%s" % (len(done), len(want), (r.stdout + r.stderr)[-2500:]))
    for line in re.findall(r"NOTE .*", r.stdout):
        print(line)
    for v in want:
        subprocess.run([EM, os.path.abspath(__file__), "--finish", v, os.path.join(out, v + ".png"), os.path.join(out if draft else IMAGES, v + ".webp")], check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
