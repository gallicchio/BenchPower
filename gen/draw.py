#!/usr/bin/env python3
"""Draw the model as KiCad sheets, read them back through KiCad, and compare with the model.

    python3 gen/draw.py                    everything
    python3 gen/draw.py --only power ...   some sheets, plotted into build/sch_preview to look at
    python3 gen/draw.py --planted          the checks of the layout, each on a sheet with its fault put in

The schematic is a view of the model (gen/blocks.py); gen/sheets.py draws it by hand. KiCad then runs its ERC and exports
its netlist, and that netlist is compared with the model's pin by pin: a drawing slip is an error here, not a circuit
fault. Writes hardware/*.kicad_sch, hardware/checks/*, docs/SCHEMATIC_CHECKS.md.
"""
import collections, concurrent.futures, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import kienv, kisch, sexp                                                                                  # noqa: E402
import board_info as BI                                                                                    # noqa: E402
import blocks, model, sch, sch_root, sch_sym, sheets                                                       # noqa: E402,F401
from model import PWR                                                                                      # noqa: E402

NAME, HW = BI.NAME, BI.HW
kisch.POWER_LIB = NAME
SAYS = ("An isolated USB hub and power unit for bringing up boards with nobody in the room: a program plugs, switches, limits and measures what a hand would.",
        "Each box is a page of its own, where every section says what it does and why it is done that way. Every signal that two pages share is a wire here; 12 V, 5.1 V and 3.3 V are not drawn.")
G = 2.54


def new_sheet(name, paper="User 2000 1500"):
    title, fn = sheets.SHEETS[name]
    s = kisch.Sch(NAME, name + ".kicad_sch", paper=paper, title="%s: %s" % (NAME, title), rev=BI.REV, date=BI.DATE, company=BI.AUTHORS,
                  comments=["Drawn by gen/sheets.py from the model (gen/blocks.py): a view, not the source", "CERN-OHL-P-2.0"])
    return s, fn


def page(s):
    """The page that fits what is drawn: a margin past it, and room for the title block where the drawing leaves none."""
    boxes = [t[:4] for t in s.texts] + [i[:4] for i in s.items] + [(min(g[0], g[2]), min(g[1], g[3]), max(g[0], g[2]), max(g[1], g[3])) for g in s._segs]
    boxes += sch.SECTIONS
    w, h = max(b[2] for b in boxes) + 20, max(b[3] for b in boxes) + 20
    w, h = max(w, 297), max(h, 210)
    if any(b[2] > w - 125 and b[3] > h - 50 for b in boxes):
        h += 34
    return w, h


def draw_sheets(c, names):
    problems, out = [], {}
    for name in names:
        # twice: first on a page without end, to see which parts must stand the other way round (their pin 1 at the model's
        # pin-1 net) and how large the page must be; then on that page
        flags = list(sch.FLAGS)
        s, fn = new_sheet(name)
        sch.begin(s, c, name)
        fn(c)
        sch.FLIP |= sch.reversed_parts()
        sch.done(check_it=False)
        sch.FLAGS[:] = flags
        for r in [r for r, sh in sch.DRAWN.items() if sh == name]:
            del sch.DRAWN[r]
        s, fn = new_sheet(name, "User %.0f %.0f" % page(s))
        sch.begin(s, c, name)
        fn(c)
        problems += sch.done() + ["%s: %s stands the wrong way round" % (name, r) for r in sorted(sch.reversed_parts())]
        out[name] = s
    return out, problems


def prepare(c):
    share = kienv.share()
    for k, lid in sch.STOCK.items():
        node = kisch.SYMS.stock(sch.STOCK_FROM[k], os.path.join(share, "symbols"))
        kisch.SYMS._sym[lid] = (node, kisch._pins_of(node))
    sch.flag_sym()
    for n in ["GND"] + list(c.rails) + list(c.derived):
        kisch.make_power(kisch.power_lib_id(n), n, down=n in sch.GNDS)
    powered = {inst.net.get(p.num) for inst in c.parts.values() for p in inst.type.pins if p.kind in (PWR, model.GND)}
    sch.NEED = ({"GND"} | set(c.rails) | sch.FLAG_AS_RAIL | powered) - {None}
    return share


def kicad_nets(path):
    out = {}
    for nets in sexp.kids(sexp.parse(open(path).read())[0], "nets"):
        for net in sexp.kids(nets, "net"):
            for node in sexp.kids(net, "node"):
                out[(sexp.val(sexp.kid(node, "ref")), sexp.val(sexp.kid(node, "pin")))] = sexp.val(sexp.kid(net, "name"))
    return out


def compare(c, got):
    """The drawn netlist against the model's; two-pin parts may stand either way round."""
    bad = []
    group = collections.defaultdict(set)
    for node, name in got.items():
        group[name].add(node)
    two = lambda n: len(c.parts[n[0]].type.pins) == 2                                                      # noqa: E731
    for mnet, nodes in c.nets.items():
        solid = {n for n in nodes if not two(n)}
        names = {got.get(n) for n in solid}
        if None in names:
            bad.append("%s: %s not in KiCad's netlist" % (mnet, sorted(n for n in solid if n not in got)))
            continue
        if len(names) > 1:
            bad.append("%s is in pieces: %s" % (mnet, sorted(names)))
            continue
        kn = names.pop() if names else mnet
        if kn != mnet:
            bad.append("%s is named %r in KiCad's netlist" % (mnet, kn))
        extra = {n for n in group[kn] if n[0] in c.parts and not two(n)} - solid
        if extra:
            bad.append("%s is joined to %s" % (mnet, sorted(extra)))
    for ref, inst in c.parts.items():
        if len(inst.type.pins) == 2:
            a, b = [p.num for p in inst.type.pins]
            if (got.get((ref, a)), got.get((ref, b))) != (inst.net[a], inst.net[b]):
                bad.append("%s is between %s and %s; the model has %s and %s" % (ref, got.get((ref, a)), got.get((ref, b)), inst.net[a], inst.net[b]))
    return bad


def main():
    c = blocks.build(model.Circuit(NAME))
    share = prepare(c)
    os.makedirs(BI.CHECKS, exist_ok=True)
    drawn, problems = draw_sheets(c, list(sheets.SHEETS))
    undrawn = sorted(set(c.parts) - set(sch.DRAWN))
    if undrawn:
        problems.append("%d parts are on no sheet: %s" % (len(undrawn), " ".join(undrawn[:40])))
    on = collections.defaultdict(set)
    for b, s in drawn.items():
        for n in s.glabel_names():
            on[n].add(b)
    cross = {n: ss for n, ss in on.items() if len(ss) > 1}
    shapes = {}
    for b, s in drawn.items():
        for n, shp in s.to_hier({n for n, ss in cross.items() if b in ss}).items():
            shapes[(b, n)] = shp
    P = sch_root.plan(cross)
    paper = "User %.0f %.0f" % (P["width"] + 10, P["height"] + 48)
    root = kisch.Sch(NAME, NAME + ".kicad_sch", paper=paper, title=NAME + ": " + BI.TAGLINE, rev=BI.REV, date=BI.DATE, company=BI.AUTHORS,
                     comments=["Drawn by gen/draw.py and gen/sch_root.py from the model: a view, not the source", "CERN-OHL-P-2.0"])
    root.text(25.4, 27.94, NAME, size=7.0, bold=True)
    root.text(25.4, 35.56, SAYS[0], size=2.8, italic=True)
    root.text(25.4, 41.91, SAYS[1], size=2.2)
    xk = 25.4
    for colour, word in sch_root.KEY:
        wk, _ = root.note(xk, 45.72, word, size=1.8, cols=60, color=colour)
        xk += wk + G
    pages = {b: k + 2 for k, b in enumerate(drawn)}
    problems += sch_root.draw(root, P, shapes, {b: v[0] for b, v in sheets.SHEETS.items()}, pages)
    for b in drawn:
        drawn[b].save(HW, is_root=False)
    root.save(HW, is_root=True)
    os.makedirs(os.path.join(HW, "lib"), exist_ok=True)
    mine = sorted((lid.split(":", 1)[1], node) for lid, (node, pins) in kisch.SYMS._sym.items() if lid.startswith(NAME + ":"))
    open(os.path.join(HW, "lib", NAME + ".kicad_sym"), "w").write(kisch.library_text(mine))
    open(os.path.join(HW, "sym-lib-table"), "w").write(
        '(sym_lib_table\n\t(version 7)\n\t(lib (name "%s") (type "KiCad") (uri "${KIPRJMOD}/lib/%s.kicad_sym") (options "") '
        '(descr "Every symbol this board uses; written by gen/draw.py"))\n)\n' % (NAME, NAME))
    fplibs = sorted({sch.foot(i.type).split(":")[0] for i in c.parts.values()})
    open(os.path.join(HW, "fp-lib-table"), "w").write("(fp_lib_table\n\t(version 7)\n" + "".join(
        '\t(lib (name "%s") (type "KiCad") (uri "%s/%s.pretty") (options "") (descr ""))\n'
        % (l, "${KIPRJMOD}/lib" if l == NAME else "${KICAD10_FOOTPRINT_DIR}", l) for l in fplibs) + ")\n")
    pro = os.path.join(HW, NAME + ".kicad_pro")
    if not os.path.exists(pro):
        json.dump({"meta": {"filename": NAME + ".kicad_pro", "version": 3}, "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
                   "sheets": [], "text_variables": {}}, open(pro, "w"), indent=2)

    def fp_path(f):
        lib_, name = f.split(":")
        return os.path.join(HW, "lib", NAME + ".pretty", name + ".kicad_mod") if lib_ == NAME else os.path.join(share, "footprints", lib_ + ".pretty", name + ".kicad_mod")
    nofp = sorted({sch.foot(i.type) for i in c.parts.values() if not os.path.exists(fp_path(sch.foot(i.type)))})
    top = BI.SCH
    kienv.run_cli(["sch", "upgrade", "--force", top])
    erc = os.path.join(BI.CHECKS, "erc.json")
    with concurrent.futures.ThreadPoolExecutor() as ex:                       # both only read the sheets
        for f in [ex.submit(kienv.run_cli, ["sch", "erc", "--format", "json", "--severity-all", "--units", "mm", "-o", erc, top], ok=(0, 5)),
                  ex.submit(kienv.run_cli, ["sch", "export", "netlist", "--format", "kicadsexpr", "-o", BI.NETLIST, top])]:
            f.result()
    txt = open(BI.NETLIST).read()
    txt = re.sub(r'\(source "[^"]*"\)', '(source "%s")' % os.path.relpath(top, BI.CHECKS), txt, count=1)
    txt = re.sub(r'\(date "[^"]*"\)', '(date "")', txt)
    open(BI.NETLIST, "w").write(txt)
    d = json.load(open(erc))
    d["date"] = ""
    d["source"] = os.path.basename(top)
    json.dump(d, open(erc, "w"), indent=1)
    got = kicad_nets(BI.NETLIST)
    bad = ["the drawing: " + p for p in problems] + compare(c, got) + ["footprint %s is in no library" % f for f in nofp]
    items = [(v.get("severity"), v.get("type"), v.get("description", ""), sh.get("path", ""), " / ".join(i.get("description", "") for i in v.get("items", [])))
             for sh in d.get("sheets", []) for v in sh.get("violations", [])]
    cnt = collections.Counter((i[0], i[1]) for i in items)
    L = ["# The drawn schematic, checked", "", "Written by `gen/draw.py`; do not edit.", "", "## Against the model", "",
         "KiCad's exported netlist (%d pins) compared with the model's, pin by pin: " % len(got) + ("**the same.**" if not bad else "**%d differences:**" % len(bad)), ""]
    L += ["* " + b for b in bad] + ["", "## KiCad's ERC", "", "| severity | rule | count |", "|---|---|---|"]
    L += ["| %s | %s | %d |" % (s, t, n) for (s, t), n in sorted(cnt.items())] + [""] if items else ["| | none | 0 |", ""]
    open(os.path.join(ROOT, "docs", "SCHEMATIC_CHECKS.md"), "w").write("\n".join(L))
    print("%d sheets, %d nets between them; KiCad's netlist has %d pins; against the model: %s" % (len(drawn), len(cross), len(got), "the same" if not bad else "%d DIFFERENCES" % len(bad)))
    for b in bad[:int(os.environ.get("DRAW_DIFFS", "30"))]:
        print("  DIFF  " + b)
    print("ERC: %d items: %s" % (len(items), dict(cnt)))
    for i in [i for i in items if i[0] == "error"][:12]:
        print("  ERC   " + " | ".join(i[1:]))
    return 1 if bad or any(i[0] == "error" for i in items) else 0


def preview(names):
    c = blocks.build(model.Circuit(NAME))
    prepare(c)
    drawn, problems = draw_sheets(c, names)
    out = os.path.join(ROOT, "build", "sch_preview")
    os.makedirs(out, exist_ok=True)
    for name, s in drawn.items():
        path = s.save(out, is_root=True)
        pdf = os.path.join(out, name + ".pdf")
        kienv.run_cli(["sch", "export", "pdf", "-o", pdf, path])
        subprocess.call(["pdftoppm", "-r", os.environ.get("DPI", "70"), "-png", "-singlefile", pdf, os.path.join(out, name)])
    for p in problems[:int(os.environ.get("DRAW_DIFFS", "30"))]:
        print("  " + p)
    print("%d sheets; %d problems" % (len(drawn), len(problems)))
    return 1 if problems else 0


def planted():
    """The checks of the layout, each on a sheet with one fault put in: each must see its own."""
    c = blocks.build(model.Circuit(NAME))
    prepare(c)
    drawn, problems = draw_sheets(c, ["power"])
    s, S = drawn["power"], sch.S
    assert s is S and not problems, problems
    chip_ = next(i for i in s.items if i[4] == "U201")
    label = next(t for t in s.texts if t[4] == "ALLOFF_N")
    value = next(t for t in s.part_texts if t[4] == "C235")
    head, frame = sch.HEADS[0], sch.SECTIONS[0]
    mid = lambda b: ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
    (cx, cy), (lx, ly), (vx, vy), (hx, hy) = (mid(b) for b in (chip_, label, value, head))
    faults = [("a ground symbol on", s.items, (cx - 1.27, cy, cx + 1.27, cy + 2.6, "#gnd")),
              ("a wire runs through the text", s._segs, (lx, ly - 9, lx, ly + 9)),
              ("a wire runs through the body", s._segs, (chip_[0] - 5, cy, chip_[2] + 5, cy)),
              ("a wire runs through the heading", s._segs, (hx, hy - 20, hx, hy + 20)),
              ("an arrow runs through", sch.ARROWS, (vx - 8, vy - 8, vx + 8, vy + 8)),
              ("text overlap", s.texts, value[:4] + ("PLANTED",)),
              ("crosses the edge of the frame", s.texts, (frame[2] - 4, hy + 30, frame[2] + 4, hy + 32, "PLANTED"))]
    s.texts.append(value)                                                    # a part's own words are held apart from the net names: the overlap is planted between two of one list
    before, missed = sch.laid_out(), 0
    for words, where, what in faults:
        where.append(what)
        seen = [m for m in sch.laid_out() if words in m and m not in before]
        where.pop()
        missed += not seen
        print("  %-34s %s" % (words, "seen: " + seen[0] if seen else "NOT SEEN"))
    print("gen/draw.py: planted faults seen: %d of %d" % (len(faults) - missed, len(faults)))
    return 1 if missed else 0


if __name__ == "__main__":
    if os.environ.get("PYTHONHASHSEED") != "0":                              # the same file on every run
        os.execve(sys.executable, [sys.executable] + sys.argv, dict(os.environ, PYTHONHASHSEED="0"))
    if "--planted" in sys.argv:
        sys.exit(planted())
    sys.exit(preview(sys.argv[sys.argv.index("--only") + 1:]) if "--only" in sys.argv else main())
