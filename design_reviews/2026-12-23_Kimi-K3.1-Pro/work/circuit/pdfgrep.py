#!/usr/bin/env python3
import re, sys
from pathlib import Path
if len(sys.argv) < 3:
    raise SystemExit('usage: pdfgrep.py REGEX PDFTEXT...')
pat = re.compile(sys.argv[1], re.I)
for fn in sys.argv[2:]:
    p = Path(fn)
    pages = p.read_text(errors='replace').split('\f')
    for no, page in enumerate(pages, 1):
        lines = page.splitlines()
        hits = [i for i, line in enumerate(lines) if pat.search(line)]
        if not hits:
            continue
        print(f'===== {p.stem}.pdf PDF page {no} =====')
        shown = set()
        for i in hits:
            for j in range(max(0, i - 2), min(len(lines), i + 4)):
                if j not in shown:
                    print(f'{j+1:03d}: {lines[j]}')
                    shown.add(j)
            print('---')
