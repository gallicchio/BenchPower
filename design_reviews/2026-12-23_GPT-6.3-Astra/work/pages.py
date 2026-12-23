"""Local PDF index for review; no vendor text or graphics in the deliverables."""
import io
import re
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
data = here.parent / 'project/datasheets'
args = sys.argv[1:]
if args[0] == 'draw':
    from PIL import Image, ImageDraw
    name, width, cols = args[1], int(args[2]), int(args[3])
    page_list = args[4:]
    out = Image.new('RGB', (cols * width, ((len(page_list)+cols-1)//cols)*(width+16)), 'white')
    for i, spec in enumerate(page_list):
        doc, page, *crop = spec.split(':')
        res = width if not crop else int(width / float(crop[2]))
        raw = subprocess.check_output(['pdftoppm', '-scale-to', str(res), '-f', page,
            '-l', page, '-singlefile', '-png', str(data / (doc + '.pdf'))])
        im = Image.open(io.BytesIO(raw))
        if crop:
            x,y,w,h = map(float,crop)
            im = im.crop((int(im.width*x),int(im.height*y),int(im.width*(x+w)),int(im.height*(y+h))))
            im.thumbnail((width,width))
        origin = i%cols*width, i//cols*(width+16)
        ImageDraw.Draw(out).text(origin,doc+' '+page,fill='black')
        out.paste(im,(origin[0],origin[1]+16))
    out.save(here/'big/tmp'/f'{name}.png')
else:
    for doc in args[0].split(','):
        pages = (data/'txt'/(doc+'.txt')).read_text().split('\f')
        if not pages[-1].strip():
            pages.pop()
        print(doc, len(pages))
        rx = re.compile(args[1] if len(args)>1 else '.', re.I)
        for i,p in enumerate(pages,1):
            if len(args)>2 and not any(int(r.split('-')[0]) <= i <= int(r.split('-')[-1]) for r in args[2].split(',')):
                continue
            for line in p.splitlines():
                s=' '.join(line.split())
                if s and rx.search(s):
                    print(i,s)
