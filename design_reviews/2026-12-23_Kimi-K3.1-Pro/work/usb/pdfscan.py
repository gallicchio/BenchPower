#!/usr/bin/env python3
"""Search pdftotext -layout output and report physical PDF page numbers.
Usage: pdfscan.py FILE REGEX [CONTEXT] ; use --page N REGEX to print matching full-page lines only.
"""
import re
import sys

path, pattern = sys.argv[1], sys.argv[2]
context = int(sys.argv[3]) if len(sys.argv) > 3 else 2
pages = open(path, encoding="utf-8", errors="replace").read().split("\f")
rx = re.compile(pattern, re.I)
for page, text in enumerate(pages, 1):
    lines = text.splitlines()
    hits = [i for i, line in enumerate(lines) if rx.search(line)]
    if not hits:
        continue
    print(f"\n=== PDF PAGE {page} ===")
    shown = set()
    for i in hits:
        for j in range(max(0, i-context), min(len(lines), i+context+1)):
            if j not in shown:
                print(f"{j+1:4}: {lines[j]}")
                shown.add(j)
        print("  --")
