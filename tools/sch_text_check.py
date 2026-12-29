#!/usr/bin/env python3
"""Does any word on the schematic's PDF stand on another, or on a box that is not its own? (From CostasLink-FMC's tool of that name.)

    python3 tools/sch_text_check.py              docs/BenchPower_schematic.pdf, as tools/readme_figures.py pdf plots it
    python3 tools/sch_text_check.py --planted    the check on three planted faults: it must see each

pdftotext -bbox gives each word's box, page by page. It holds far more than the letters (about 2.6 times their size), so
two words count as overlapping when their centres are less than 0.35 of a box apart in height, where the letters meet, and
the boxes share more than a fifth of the narrower one's width. And no word outside a text box may come nearer than 0.3 mm
to one. pdftotext joins words that follow each other closely into one, so every label of a sheet has to be found as a word
of its own too. The drawing's own check (gen/sch.py) works from estimated widths; this one reads what KiCad plotted.
"""
import collections, html, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "gen")]
import board_info as BI                                                                                    # noqa: E402

PDF = os.path.join(BI.ROOT, "docs", BI.NAME + "_schematic.pdf")
MM = 25.4 / 72


def pages(pdf):
    """The words of each page: [[(x0, y0, x1, y1, word)]], in points; without the letters and numbers along KiCad's page frame."""
    out = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True, check=True).stdout
    got, edge = [], 12.5 / MM
    for m in re.finditer(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', out, re.S):
        pw, ph = float(m.group(1)), float(m.group(2))
        ws = [(float(a), float(b), float(c), float(d), html.unescape(w)) for a, b, c, d, w in
              re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', m.group(3))]
        got.append([w for w in ws if len(w[4]) > 2 or (edge < (w[0] + w[2]) / 2 < pw - edge and edge < (w[1] + w[3]) / 2 < ph - edge)])
    return got


def boxes(path):
    """A sheet's text boxes: [(x0, y0, x1, y1, first words)], in mm."""
    out = []
    for m in re.finditer(r'\(text_box\s+"((?:[^"\\]|\\.)*)"(.*?)\(size ([\d.]+) ([\d.]+)\)', open(path).read(), re.S):
        x, y = (float(v) for v in re.search(r"\(at ([-\d.]+) ([-\d.]+)", m.group(2)).groups())
        out.append((x, y, x + float(m.group(3)), y + float(m.group(4)), m.group(1)[:30]))
    return out


def touching(ws, bx, gap=0.3):
    out = []
    for x0, y0, x1, y1, w in ws:
        x0, y0, x1, y1 = x0 * MM, y0 * MM, x1 * MM, y1 * MM
        cx, cy, h = (x0 + x1) / 2, (y0 + y1) / 2, (y1 - y0) / 5.2
        if any(a <= cx <= c and b <= cy <= d for a, b, c, d, _ in bx):
            continue
        out += ["%r touches the box %r at (%.0f, %.0f)" % (w, t, x0, y0) for a, b, c, d, t in bx if max(a - x1, x0 - c) < gap and max(b - cy - h, cy - h - d) < gap]
    return out


def overlapping(ws):
    cells, seen, out = collections.defaultdict(list), set(), []
    for i, (x0, y0, x1, y1, w) in enumerate(ws):                    # cells of 20 points: each word against its neighbours only
        for cx in range(int(x0 // 20), int(x1 // 20) + 1):
            for cy in range(int(y0 // 20), int(y1 // 20) + 1):
                cells[cx, cy].append(i)
    for idx in cells.values():
        for m, i in enumerate(idx):
            for j in idx[m + 1:]:
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                a, b = ws[i], ws[j]
                ox = min(a[2], b[2]) - max(a[0], b[0])
                far = abs((a[1] + a[3]) - (b[1] + b[3])) / 2
                if far < 0.35 * min(a[3] - a[1], b[3] - b[1]) and ox > 0.2 * min(a[2] - a[0], b[2] - b[0]):
                    out.append("%r / %r at (%.0f, %.0f)" % (a[4], b[4], a[0] * MM, a[1] * MM))
    return out


def labels(path):
    """How often each label's name stands on a sheet; a name with a space or a bar is no single word and is left out."""
    names = re.findall(r'\n\t\((?:global_|hierarchical_)?label "([^"\\]+)"', open(path).read())
    return collections.Counter(n for n in names if re.fullmatch(r"[\w+.-]+", n))


def swallowed(ws, want):
    have = collections.Counter(w[4] for w in ws)
    return ["the label %r is a word of its own %d times, not %d" % (n, have[n], k) for n, k in sorted(want.items()) if have[n] < k]


def check(all_pages):
    bad, n_words, n_boxes, n_labels = [], 0, 0, 0
    for k, ws in enumerate(all_pages, 1):
        named = [(x0 + y0, os.path.join(BI.HW, w)) for x0, y0, _, _, w in ws if w.endswith(".kicad_sch")]
        assert named and os.path.exists(max(named)[1]), "page %d names no sheet" % k          # the title block's, at the lower right: the first page names every sheet
        bx = boxes(max(named)[1])
        want = labels(max(named)[1])
        n_words, n_boxes, n_labels = n_words + len(ws), n_boxes + len(bx), n_labels + sum(want.values())
        bad += ["page %d: %s" % (k, t) for t in overlapping(ws) + touching(ws, bx) + swallowed(ws, want)]
    return bad, n_words, n_boxes, n_labels


def main():
    got = pages(PDF)
    if "--planted" in sys.argv:
        base = len(check(got)[0])
        a = next(w for w in got[1] if len(w[4]) > 5)
        first = [list(p) for p in got]
        first[1].append((a[0] + 2, a[1] + 1, a[2] + 2, a[3] + 1, "PLANTED"))                 # a word on a word
        b = boxes(os.path.join(BI.HW, "control.kicad_sch"))[-1]
        second = [list(p) for p in got]
        x, y = b[2] / MM, (b[1] + b[3]) / 2 / MM
        second[1].append((x + 0.3, y - 3, x + 30, y + 3, "PLANTED"))                         # a word at a box's edge
        third = [list(p) for p in got]
        i = next(i for i, w in enumerate(third[1]) if w[4] == "RUN_M")
        third[1][i] = third[1][i][:4] + ("RUN_M26",)                                          # a label on a pin's number
        seen = [len(check(p)[0]) > base for p in (first, second, third)]
        print("sch_text_check: planted faults seen: %d of 3" % sum(seen))
        return 0 if all(seen) else 1
    bad, n_words, n_boxes, n_labels = check(got)
    print("sch_text_check: %d words, %d labels and %d boxes on %d pages; %d stand on another or on a box that is not theirs" % (n_words, n_labels, n_boxes, len(got), len(bad)))
    for b in bad[:60]:
        print("   " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
