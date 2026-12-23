"""Lines of a data sheet's text that match, with the PDF page they are on:  python3 pg.py FILE.txt REGEX [lines after] [first page-last page]"""
import re, sys
t = open(sys.argv[1], errors="replace").read().split("\f"); rx = re.compile(sys.argv[2], re.I); n = int(sys.argv[3]) if len(sys.argv) > 3 else 0
lo, hi = map(int, sys.argv[4].split("-")) if len(sys.argv) > 4 else (1, 9999)
for k, page in enumerate(t, 1):
    if lo <= k <= hi:
        L, last = page.split("\n"), -1
        for i, l in enumerate(L):
            if rx.search(l):
                for j in range(max(i, last + 1), min(len(L), i + n + 1)):
                    if L[j].strip():
                        print("p%d: %s" % (k, re.sub(r"\s{2,}", "  ", L[j].strip())[:190]))
                last = max(last, i + n)
