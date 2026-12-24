#!/usr/bin/env python3
"""Print page-numbered matches with context from existing read-only datasheet text."""
import os, re, sys
name, pattern = sys.argv[1:3]
context = int(sys.argv[3]) if len(sys.argv) > 3 else 2
path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../project/datasheets/txt", name + ".txt"))
rx = re.compile(pattern, re.I)
for page, text in enumerate(open(path, errors="replace").read().split("\f"), 1):
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if rx.search(line):
            print(f"--- {name}.pdf PDF page {page}, text line {i+1} ---")
            for j in range(max(0, i-context), min(len(lines), i+context+1)):
                print(f"{j+1}: {lines[j]}")
