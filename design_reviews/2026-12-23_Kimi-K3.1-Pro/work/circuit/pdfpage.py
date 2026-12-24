#!/usr/bin/env python3
import sys
from pathlib import Path
p = Path(sys.argv[1])
pages = p.read_text(errors='replace').split('\f')
for arg in sys.argv[2:]:
    if '-' in arg:
        a,b = map(int,arg.split('-',1))
    else:
        a=b=int(arg)
    for n in range(a,b+1):
        print(f'===== {p.stem}.pdf PDF page {n} =====')
        print(pages[n-1])
