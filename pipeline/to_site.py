#!/usr/bin/env python3
"""to_site.py [--data]   the finished pictures of the NAS to this site: photos/<slug>.jpg (no metadata but credit and licence, colour profile kept) and content/photos/<slug>.md (shooting data).
photos/single/<slug>.jpg: one raw picture of the same night as the camera shows it, the JPEG that it writes inside the CR2, for the visitor to compare. No raw picture with the exposure and ISO of the finished one, no single/.
What is not on the NAS any more leaves the site too. An .md that exists is kept as it is: it may have been edited by hand (--data writes them all again).
ASTRO_ARCHIVE: the NAS, mounted here. ASTRO_STATE: the folder with meta.json (meta.py), kinds.tsv (classify.py), delivered.tsv (to_nas.py) and own.json: pictures that the owner finished himself (own), the ones not to show (skip), the town of each night (places)."""
import collections, concurrent.futures as cf, json, os, re, subprocess, sys
NAS = os.environ['ASTRO_ARCHIVE'] + '/'; SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; STATE = os.environ['ASTRO_STATE'] + '/'
meta = json.load(open(STATE + 'meta.json')); src = {l.split('\t')[0]: l.rstrip('\n').split('\t')[2] for l in open(STATE + 'delivered.tsv')}
own = json.load(open(STATE + 'own.json')); SKIP = set(own['skip'])  # skip: not good enough to show, they stay on the NAS
OLD = [(o['path'], o['slug'], o['night'], o['processed'], o.get('stack') or o['data'], o.get('data', {})) for o in own['own']]  # made by the owner over the years; stack: of the same shots as that folder of out/
PLACE = own['places']  # night -> town. No more than the town: no home, no friends' names
def slug(o): return 'ngc404' if 'NGC 404' in o else re.sub(r'^(M|NGC |IC )(\d+).*', lambda m: m[1].strip().lower() + m[2], o) if re.match(r'(M\d|NGC |IC )', o) else o.lower()
def tube(night, focal):
    if night < '2020': return 'Celestron C11', 280, None
    return 'TEC 160 FL', 160, 'TEC 0.9x' if focal < 1050 else 'Tele Vue Powermate 2x' if focal > 2000 else None
def mount(night): return 'Sky-Watcher EQ6' if night < '2018-07-09' else 'Avalon M-Uno'  # the day of its invoice
def stack(key, night):
    m = meta[key]; f = float(m['focal']); t, a, x = tube(night, f); ra, dec = m['centre']; h, mi, s = ra.split(); d, dm, ds = dec.split()
    r = dict(telescope=t, aperture=a, focal=round(f), scale=float(m['scale']), camera=m['camera'], ra=f'{h}h {mi}m {float(s):.0f}s', dec=f'{d.replace("-", "−")}° {dm}′ {float(ds):.0f}″', frames=[dict(n=g['n'], exposure=g['exp'], iso=g['iso']) for g in m['groups']])
    if x: r['optics'] = x
    return r, m
shots = collections.defaultdict(list)  # folder of a night -> its raw pictures of the sky
for l in open(STATE + 'kinds.tsv'):
    k = l.rstrip('\n').split('\t')
    if k[1] in ('light', 'unsure'): shots[k[0].split('/raw/')[0]].append(k)
def single(p, frames):
    """of the raw pictures with the exposure and ISO that make most of the light, the middle one by number of stars: neither the best nor the worst"""
    if not frames: return None
    g = max(frames, key=lambda g: g.get('n', 1) * g['exposure']); e = g['exposure']
    like = sorted((k for k in shots['/'.join(p.split('/')[:2])] if abs(float(k[2]) - e) <= .02 * e and int(k[3]) == g['iso']), key=lambda k: int(k[8]))
    return (like[len(like) // 2][0], dict(exposure=e, iso=g['iso'])) if like else None
CREDIT = ['-Artist=Marcello Barnaba', '-Copyright=(c) Marcello Barnaba, CC BY 4.0, https://astro.sindro.me', '-XMP-cc:License=https://creativecommons.org/licenses/by/4.0/', '-XMP-cc:AttributionName=Marcello Barnaba', '-XMP-cc:AttributionURL=https://astro.sindro.me']
jobs = []
for d, _, fs in os.walk(NAS):
    if '@eaDir' in d or not d.endswith('/processed'): continue
    for f in fs:
        p = os.path.relpath(f'{d}/{f}', NAS); key = src.get(p)
        if not key: continue
        obj, ses = p.split('/')[:2]; night = ses.split(' ')[0]; r, m = stack(key, night); r |= dict(used=m['used'], taken=m['taken'], seconds=m['seconds'], darks=max(g['darks'] for g in m['groups']), flats=max(g['flats'] for g in m['groups']), software='Siril, GraXpert')
        o = slug(obj); jobs.append((p, f'{o}-{night}', o, night, 2026, r))
for p, s, night, year, k, d in OLD:
    if not os.path.exists(NAS + p): continue
    if isinstance(k, str): r, _ = stack(k, night); r |= {'software': 'DeepSkyStacker' if year == 2015 else 'GIMP'} | d
    else: r = dict(k)
    jobs.append((p, s, s.split('-')[0], night, year, r))
jobs = [j for j in jobs if j[1] not in SKIP]; assert len({j[1] for j in jobs}) == len(jobs)
os.makedirs(SITE + 'photos/single', exist_ok=True); os.makedirs(SITE + 'content/photos', exist_ok=True); keep = {j[1] for j in jobs}
for d, e in (('photos/', '.jpg'), ('photos/single/', '.jpg'), ('content/photos/', '.md')):
    for f in os.listdir(SITE + d):
        if f.endswith(e) and not f.startswith('_') and f[:-len(e)] not in keep: os.remove(SITE + d + f); print('gone', f)
def one(j):
    p, s, o, night, year, r = j; out = f'{SITE}photos/{s}.jpg'; at = os.path.getmtime(NAS + p)
    if not os.path.exists(out) or os.path.getmtime(out) != at:
        tmp = out + '.new.jpg'
        if p.lower().endswith('.png'): subprocess.run(['magick', NAS + p, '-quality', '95', tmp], check=True)
        else: open(tmp, 'wb').write(open(NAS + p, 'rb').read())
        # all goes but the colour profile
        subprocess.run(['exiftool', '-q', '-overwrite_original', '-all=', '-tagsfromfile', '@', '-icc_profile', '-Orientation', *CREDIT, tmp], check=True); os.utime(tmp, (at, at)); os.rename(tmp, out)
    if (t := subprocess.run(['exiftool', '-n', '-s3', '-Orientation', out], capture_output=True, text=True).stdout.strip()) not in ('', '1'): sys.exit(f'{s}: turned by a tag ({t}), Hugo does not see it: turn the pixels (jpegtran) first')
    if one_shot := single(p, r.get('frames')):
        raw, r['single'] = one_shot; to = f'{SITE}photos/single/{s}.jpg'; at = os.path.getmtime(NAS + raw)
        if not os.path.exists(to) or os.path.getmtime(to) != at:
            tmp = to + '.new.jpg'; open(tmp, 'wb').write(subprocess.run(['exiftool', '-b', '-PreviewImage', NAS + raw], capture_output=True, check=True).stdout)
            subprocess.run(['exiftool', '-q', '-overwrite_original', '-all=', *CREDIT, tmp], check=True); os.utime(tmp, (at, at)); os.rename(tmp, to)
    w, h = map(int, subprocess.run(['magick', out, '-auto-orient', '-format', '%w %h', 'info:'], capture_output=True, text=True, check=True).stdout.split())
    if r.get('scale'): r['field'] = [round(w * r['scale'] / 60, 1), round(h * r['scale'] / 60, 1)] if year == 2026 else None
    if night in PLACE: r['place'] = PLACE[night]
    r = {k: v for k, v in r.items() if v is not None}
    fm = dict(date=night if len(night) > 4 else f'{night}-01-01', **({} if len(night) > 4 else dict(year_only=True)), objects=[o], processed=year, mount=mount(night), **r)
    md = f'{SITE}content/photos/{s}.md'
    if '--data' in sys.argv or not os.path.exists(md): open(md, 'w').write('---\n' + ''.join(f'{k}: {v if k == "date" else json.dumps(v, ensure_ascii=False)}\n' for k, v in fm.items()) + '---\n')
with cf.ThreadPoolExecutor(4) as pool: list(pool.map(one, jobs))
print(len(jobs), 'pictures')
