#!/usr/bin/env python3
"""meta.py   on the maker: what each stack of out/ was made of, as JSON on stdout: frames taken and used, exposure, ISO, darks, flats, seconds in the sum, focal length, scale, centre, rotation, field."""
import glob, json, os, re
AT = '/userdata/ai/astro/'; done = {}
logs = sorted(glob.glob(AT + 'night*.log'), key=os.path.getmtime)
for f in logs:
    for l in open(f, errors='replace'):
        m = re.match(r"\S+ done (.+) (\d{4}-\d\d-\d\d) (\d+) of (\d+) (\[.*\])", l)
        if m: done[f'{m[1].replace(" ", "_")}_{m[2]}'] = (int(m[3]), int(m[4]), re.findall(r'(\d+)x([\d.]+)s ISO(\d+) darks (\d+) flats (\d+)', m[5]))
out = {}
for d in sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(AT + 'out/*/sum.fit')):
    t = open(f'{AT}out/{d}/log.txt', errors='replace').read(); h = open(f'{AT}out/{d}/sum.fit', 'rb').read(28800).decode('latin1'); h = dict((c[:8].strip(), c[10:].split('/')[0].strip(" '")) for c in (h[i:i + 80] for i in range(0, len(h), 80)) if c[8:9] == '=')
    last = lambda p: (re.findall(p, t) or [None])[-1]
    used, taken, groups = done.get(d, (None, None, []))
    out[d] = dict(used=used, taken=taken, groups=[dict(n=int(a), exp=float(b), iso=int(c), darks=int(k), flats=int(f)) for a, b, c, k, f in groups], seconds=float(h.get('LIVETIME', 0)), camera=h.get('INSTRUME'), focal=last(r'Focal length:\s+([\d.]+)'), scale=last(r'Resolution:\s+([\d.]+)'), centre=last(r'Image center: alpha: ([\d ]+\.\d+), delta: ([+-][\d ]+\.\d+)'), field=last(r'Field of view:\s+(.+)'), up=last(r'Up is ([+-][\d.]+) deg (\w+)'))
print(json.dumps(out, indent=1))
