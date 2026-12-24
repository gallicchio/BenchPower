#!/usr/bin/env python3
"""Split pdftotext -layout output into physical PDF pages for auditable citations."""
from pathlib import Path
import sys

for arg in sys.argv[1:]:
    src = Path(arg)
    pages = src.read_text(errors="replace").split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    out = src.parent.parent / "pages" / src.stem
    out.mkdir(parents=True, exist_ok=True)
    for number, text in enumerate(pages, 1):
        (out / f"p{number:02d}.txt").write_text(f"PDF page {number}: {src.stem}.pdf\n" + text)
    print(src.stem, len(pages))
