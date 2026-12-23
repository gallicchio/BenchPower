import json
from pathlib import Path
import re
import sys
work = Path(__file__).resolve().parent
parts = json.loads((work/'big/parts.json').read_text())

if __name__ == '__main__':
    args = sys.argv[1:]
    filters = [s for s in args if not s.startswith('-')]
    for r,t in sorted(parts.items()):
        if not any(re.fullmatch(f,r) or re.fullmatch(f,t['v']) or
                   (f.startswith('@') and any(re.fullmatch(f[1:],n) for n in t['pins'].values())) for f in filters):
            continue
        fmt = lambda n:'-' if n.startswith('unconnected') else n.split('/')[-1]
        print(r,t['v'],t['code'],*t['xy'],int(t['rot']),end=' ')
        if '-p' in args:
            print(' '.join(f'{pn}:{fmt(n)}({x},{y})' for pn,n,x,y in t['pads']))
        elif '-s' in args:
            print(t['fp'])
        else:
            print(' '.join(f'{p}:{fmt(n)}' for p,n in sorted(t['pins'].items(),key=lambda x:int(x[0]) if x[0].isdigit() else 1000)))
