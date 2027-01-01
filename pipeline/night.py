#!/usr/bin/env python3
"""night.py [only this night, 2020-08-16 | again [FOLDER_OF_OUT ...]]   from the raw pictures to one finished picture for each object of each night, nobody at the keyboard. README.md tells the steps.
`again` does only the part after the sum: sky, colours, denoise, stretch; without names, for every picture there is.
Next to it: raw/ (the archive, each picture once), kinds.tsv, survey.tsv, rawcheck.tsv, catalog.json, siril in squashfs-root, the star catalogue, graxpert/. Out: out/<object>_<night>/ with sum.fit, A.jpg, stretch.txt (black and middle of the stretch: change them, delete nothing, and `again`), log.txt; with KEEP=1 also linear.fit and clean.fit, before and after the denoise;
places.tsv (path, RA hours, Dec, width of the field in degrees, focal length) and out/summary.tsv. What is done is skipped: start it again and it goes on."""
import collections, datetime as dt, json, math, os, re, shutil, subprocess, sys, threading, time, traceback
from concurrent.futures import ThreadPoolExecutor
AT = '/userdata/ai/astro'; RAW = AT + '/raw/'; OUT = AT + '/out'; GUARD = '/userdata/jobs/GUARD.astro'; PIXEL = {'Canon EOS 6D': 6.54, 'Canon EOS 7D': 4.29}; LAT, LON = 42, 13
sys.path.insert(0, AT + '/graxpert'); import fits, pattern; CLIP, SKY = float(os.environ.get('CLIP', 0.75)), 0.07  # how far under the sky black begins, in sigmas of its noise; how bright the sky comes out
env = dict(os.environ, HOME=AT + '/home'); lock = threading.Lock(); only = sys.argv[1] if len(sys.argv) > 1 else ''
def siril(where, script, limit=1800, log=None):
    with open(where + '/s.ssf', 'w') as f: f.write('requires 1.4.0\n' + script)
    try: r = subprocess.run(['nice', AT + '/squashfs-root/AppRun', 'siril-cli', '-d', where, '-s', where + '/s.ssf'], capture_output=True, text=True, errors='replace', env=env, timeout=limit)
    except subprocess.TimeoutExpired: return False, 'too long'
    text = '\n'.join(l for l in r.stdout.splitlines() if not l.startswith('progress'))
    if log: open(log, 'a').write(text + '\n')
    return r.returncode == 0, text
class Pic: pass
lens = {}; warm = {}
for l in open(AT + '/survey.tsv'):
    c = l.rstrip('\n').split('\t'); path = os.path.normpath(c[0] + '/' + c[1]); lens[path] = float(c[7] or 0) if c[7] != '-' else 0; warm[path] = float(c[9]) if re.fullmatch(r'-?[\d.]+', c[9]) else None  # the temperature of the sensor
broken = {c[0] for c in (l.rstrip('\n').split('\t') for l in open(AT + '/rawcheck.tsv')) if c[1:4] != ['0', '0', '0']}  # by rawcheck.py: half a frame of rubbish spoils a sum
pics = []
for l in open(AT + '/kinds.tsv'):
    c = l.rstrip('\n').split('\t'); p = Pic(); p.path, p.kind, p.exp, p.iso, p.model, p.points = c[0], c[1], float(c[2]), c[3], c[7], int(c[8]); p.lens = lens.get(p.path, 0); p.warm = warm.get(p.path); p.at = None; p.new = False
    if p.kind == 'unsure' and p.exp >= 5 and p.points >= 100: p.kind = 'light'  # a bright sky, and stars on it
    try: p.when = dt.datetime.fromisoformat(c[6])
    except ValueError: continue
    p.night = (p.when - dt.timedelta(hours=12)).date().isoformat()
    if os.path.exists(RAW + p.path) and p.path not in broken: pics.append(p)
pics.sort(key=lambda p: (p.when, p.path))
PLACES = AT + '/places.tsv'; known = {}
if os.path.exists(PLACES):
    for l in open(PLACES): c = l.rstrip('\n').split('\t'); known[c[0]] = tuple(map(float, c[1:5])) if c[1] != 'no' else None
def high(ra, dec, when):  # degrees above the horizon, the best of the hours that the clock of the camera may mean
    d = (when - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400; best = -90
    for h in (0, 1, 2):
        t = math.radians((280.46 + 360.9856474 * (d - h / 24) + LON - ra * 15) % 360); a, b = math.radians(dec), math.radians(LAT)
        best = max(best, math.degrees(math.asin(math.sin(a) * math.sin(b) + math.cos(a) * math.cos(b) * math.cos(t))))
    return best
GRID = [(24 * k / n, dec) for dec, n in ((85, 1), (55, 5), (18, 9), (-18, 8)) for k in range(n)]
CATALOG = json.load(open(AT + '/catalog.json'))
def ask(p, ra, dec, focal, radius):
    d = f'{AT}/tmp/{threading.get_ident()}'; os.makedirs(d, exist_ok=True); h, m = int(ra), int(ra % 1 * 60); s = int(ra * 3600 % 60); g = abs(dec)
    ok, text = siril(d, f"setcpu 1\nload \"{RAW + p.path}\"\nplatesolve {h:02d}:{m:02d}:{s:02d},{'-' if dec < 0 else '+'}{int(g):02d}:{int(g % 1 * 60):02d}:00 -focal={focal:.0f} -pixelsize={PIXEL[p.model]} -downscale -force -catalog=localgaia -radius={radius}\n", 60)
    a = re.search(r'Image center: alpha: +(\d+) +(\d+) +([\d.]+), delta: *([+-])(\d+) +(\d+) +([\d.]+)', text); f = re.search(r'Focal length: +([\d.]+)', text)
    if not (ok and a and f): return None
    x = a.groups(); return (int(x[0]) + int(x[1]) / 60 + float(x[2]) / 3600, (-1 if x[3] == '-' else 1) * (int(x[4]) + int(x[5]) / 60 + float(x[6]) / 3600), math.degrees(5.4 * PIXEL[p.model] / float(f[1])), float(f[1]))
LADDER = [1000, 2715, 1950, 1350]  # reducer and refractor, the big mirror, what may be between; the solver forgives a fifth
def keep(p, at):
    with lock:
        known[p.path] = p.at = at; p.new = bool(at); open(PLACES, 'a').write('\t'.join([p.path] + ([f'{v:.5f}' for v in at] if at else ['no'])) + '\n')
def hints(p):  # the objects that the name of the folder says, as people write them
    said = p.path.lower(); out = []
    for word, what in (('veil', 'NGC 6992'), ('ngc6974', 'NGC 6992'), ('ngc6995', 'NGC 6992'), ('pleiades', 'M 45'), ('leo triplet', 'M 66'), ('sunflower', 'M 63'), ('whirlpool', 'M 51'), ('crescent', 'NGC 6888'), ('orion', 'M 42'), ('altair', 'Altair'), ('vega', 'Vega')):
        if word in said: out.append(what)
    out += [f'{k.upper()} {n}' for k, n in re.findall(r'(?<![a-z])(m|ngc|ic) ?(\d+)', said)]
    return [(o[2], o[3]) for w in dict.fromkeys(out) for o in CATALOG if w in o[0]]
def anywhere(p, pool, focals):
    near = [(p, ra, dec, f, 5) for f in focals for ra, dec in hints(p)]
    for at in pool.map(lambda a: ask(*a), near):
        if at: return at
    for f in focals:
        # Most people photograph the famous objects: there the solver is quick. A wide search is quick enough only with a wide field.
        spots = [(p, o[2], o[3], f, 1.5 if f < 1200 else 1) for o in CATALOG if any(re.fullmatch(r'M \d+', n) for n in o[0]) and high(o[2], o[3], p.when) > 10]
        if f < 1200: spots += [(p, ra, dec, f, 25) for ra, dec in GRID if high(ra, dec, p.when) > -15]
        for at in pool.map(lambda a: ask(*a), spots):
            if at: return at
def far(a, b): return math.hypot((((a[0] - b[0]) * 15 + 180) % 360 - 180) * math.cos(math.radians(a[1])), a[1] - b[1])
def name(at):
    best = None
    for names, kind, ra, dec, mag, size in CATALOG:
        d = far((ra, dec), at)
        if d > at[2] * 0.4: continue
        messier = next((n for n in names if re.fullmatch(r'M \d+', n)), None); score = (6 if messier else 3 if kind != '*' else 0) - d / at[2] * 8 - (mag if mag is not None else 8) * 0.4 + min(size or 0, 60) / 30
        if best is None or score > best[0]: best = (score, messier or names[0], names)
    return (best[1].replace(' ', '') if re.fullmatch(r'(M|NGC|IC) \d+', best[1]) else best[1], best[2]) if best else (f'{at[0]:.2f}h{at[1]:+.1f}', [])
OFFSET = {'Canon EOS 6D': 2048}  # what the camera adds to every point, at every ISO: read on darks and bias from ISO 100 to 3200. With it a flat needs no bias pictures
def darks_for(lights):  # the darks of one night, whichever it is, that were as warm as these pictures: a dark does not know the telescope, only temperature, exposure and ISO
    p = lights[0]; nights = collections.defaultdict(list); median = lambda v: sorted(v)[len(v) // 2]; heat = [q.warm for q in lights if q.warm is not None]
    for q in pics:
        if q.kind == 'dark' and (q.model, q.iso) == (p.model, p.iso) and abs(q.exp - p.exp) <= 0.1 * p.exp and q.warm is not None: nights[q.night].append(q)
    nights = [v for v in nights.values() if len(v) >= 3]
    return min(nights, key=lambda v: (abs(median([q.warm for q in v]) - median(heat)), abs((v[0].when - p.when).days))) if nights and heat else []
def flats_for(p):  # only of the same night: measured, the good flats of one night leave bright corners on the pictures of another, the camera had been off in between. The ISO does not matter
    isos = collections.defaultdict(list)
    for q in pics:
        if q.kind == 'flat' and (q.model, q.lens, q.night) == (p.model, p.lens, p.night) and q.model in OFFSET: isos[q.iso].append(q)
    best = max(isos.values(), key=len, default=[]); return best if len(best) >= 8 else []
MINE = (1, 0.611, 0.783)  # red, green, blue of the 6D under stars, the middle of the 17 sums whose stars agreed best
def poor(folder):  # Siril says itself when the stars do not agree about the colours
    return os.path.exists(folder + '/log.txt') and 'imprecise solution' in open(folder + '/log.txt', errors='replace').read()
def balance(path, by):  # each colour from its own dark sky, by its factor
    import numpy as np
    raw = open(path, 'rb').read(); at = 0
    while raw[at + 0:at + 2880].find(b'END' + b' ' * 77) < 0: at += 2880
    at += 2880; card = lambda k: float(re.search(rb'%s *= *(\S+)' % k, raw[:at])[1]); shape = [int(card(k)) for k in (b'NAXIS3', b'NAXIS2', b'NAXIS1')]; assert card(b'BITPIX') == -32
    a = np.frombuffer(raw, '>f4', math.prod(shape), at).reshape(shape).astype('f4')
    for c in range(3): a[c] = np.clip((a[c] - np.median(a[c])) * by[c] + 0.01, 0, 1)
    with open(path, 'wb') as f: b = a.astype('>f4').tobytes(); f.write(raw[:at] + b + b'\0' * (-len(b) % 2880))
def size(fit):
    head = subprocess.run(['head', '-c', '11520', fit], capture_output=True).stdout.decode('ascii', 'replace'); return head, *(int(re.search(rf'NAXIS{k} *= *(\d+)', head)[1]) for k in (1, 2))
def linear(folder, w, ra, dec, focal, model, cut, W, H, log):  # from the sum to linear.fit: straight sky, right colours, the noise still there
    crop = f'crop {int(W * cut)} {int(H * cut)} {int(W * (1 - 2 * cut))} {int(H * (1 - 2 * cut))}\n'; sky = 'subsky -rbf -samples=40 -tolerance=2.0 -smooth=0.15\n'; out = f'{w}/linear'; by = (1, 1, 1)
    begin = f"load {folder}/sum\nplatesolve {int(ra):02d}:{int(ra % 1 * 60):02d}:{int(ra * 3600 % 60):02d},{'-' if dec < 0 else '+'}{int(abs(dec)):02d}:{int(abs(dec) % 1 * 60):02d}:00 -focal={focal:.0f} -pixelsize={PIXEL[model]} -downscale -force -catalog=localgaia -radius=5\n" + crop + sky
    ok, text = siril(w, begin + f'pcc -catalog=localgaia\nsave {out}\n', 900); notes = []
    if not ok or 'imprecise solution' in text:
        by = MINE; notes = ['in the colours of the camera']; ok, text = siril(w, begin + f'save {out}\n', 900, log)
        if not ok: ok, text = siril(w, f'load {folder}/sum\n' + crop + sky + f'save {out}\n', 900, log)
    else: open(log, 'a').write(text)
    if not ok: return ['no linear picture']
    balance(out + '.fit', by); os.replace(out + '.fit', folder + '/linear.fit'); return notes  # both ways the three colours must start from the same dark: pcc leaves them apart, and the stretch, one for all three, then makes the sky grey
def fresh(new, old): return os.path.exists(new) and os.path.getmtime(new) >= os.path.getmtime(old)
def quiet(folders):  # linear.fit -> clean.fit: GraXpert's network on the big GPU. When a game or another job has it, this waits; when one takes it away, this goes on from where it was
    left = lambda: [d for d in folders if not fresh(f'{d}/clean.fit', f'{d}/linear.fit')]; todo = left()
    while todo:
        r = subprocess.run([AT + '/graxpert/run.sh', *(x for d in todo for x in (f'{d}/linear.fit', f'{d}/clean.fit'))]).returncode; before, todo = todo, left()
        if r == 3: print('the GPU is taken', dt.datetime.now().strftime('%H:%M:%S'), flush=True); time.sleep(60)
        else: assert len(todo) < len(before), f'graxpert: {r}'
def stretch(path):  # Siril's linked autostretch, measured before the denoise: how bright the picture comes must not depend on how clean it is
    import numpy as np
    _, a = fits.read(path); m = [float(np.median(c)) for c in a]; low = sum(x - CLIP * 1.4826 * float(np.median(np.abs(c - x))) for c, x in zip(a, m)) / len(m); low = max(low, 0); x = sum(m) / len(m) - low
    return low, (SKY - 1) * x / ((2 * SKY - 1) * x - SKY)  # the middle that brings the sky to SKY
def develop(folder, w, log):  # clean.fit -> A.jpg. stretch.txt holds black and middle: measured the first time, then it is a knob for the hand
    knob = folder + '/stretch.txt'
    if not os.path.exists(knob): open(knob, 'w').write('%.6f %.6f\n' % stretch(f'{folder}/linear.fit'))
    low, mid = open(knob).read().split(); ok, _ = siril(w, f'load {folder}/clean\nmtf {low} {mid} 1.0\nsatu 1.0 1\nsavejpg {folder}/A 95\n', 900, log)
    if ok and not os.environ.get('KEEP'): os.remove(f'{folder}/linear.fit'); os.remove(f'{folder}/clean.fit')
    return [] if ok else ['no picture']
def again(d):  # linear.fit of a folder of out/ from its sum, with the place and the cut of the first time
    folder = f'{OUT}/{d}'; w = folder + '/work'; log = folder + '/log.txt'; t = open(log, errors='replace').read(); os.makedirs(w, exist_ok=True)
    if fresh(folder + '/linear.fit', folder + '/sum.fit'): return folder
    c = re.findall(r'Image center: alpha: (\d+) (\d+) ([\d.]+), delta: ([+-])(\d+) (\d+) ([\d.]+)', t)[-1]; focal = float(re.findall(r'Focal length: +([\d.]+)', t)[-1]); head, W, H = size(folder + '/sum.fit')
    j = open(folder + '/A.jpg', 'rb').read(); at = 2
    while j[at + 1] not in (0xC0, 0xC1, 0xC2): at += 2 + int.from_bytes(j[at + 2:at + 4], 'big')
    cut = 0.03 if int.from_bytes(j[at + 7:at + 9], 'big') > W * 0.9 else 0.07
    dec = (int(c[4]) + int(c[5]) / 60) * (-1 if c[3] == '-' else 1); notes = linear(folder, w, int(c[0]) + int(c[1]) / 60 + float(c[2]) / 3600, dec, focal, re.search(r"INSTRUME= *'([^']+?) *'", head)[1], cut, W, H, log)
    print('linear', d, notes, flush=True); return folder if os.path.exists(folder + '/linear.fit') else None
def all_again(names):  # the part after the sums, for many pictures: the CPU works on four at a time, the GPU once for all
    with ThreadPoolExecutor(4) as pool:
        done = [f for f in pool.map(again, names or sorted(d for d in os.listdir(OUT) if os.path.exists(f'{OUT}/{d}/sum.fit') and os.path.exists(f'{OUT}/{d}/A.jpg'))) if f]; quiet(done)
        for f, notes in zip(done, pool.map(lambda f: develop(f, f + '/work', f + '/log.txt'), done)): shutil.rmtree(f + '/work', ignore_errors=True); print('done', os.path.basename(f), notes, flush=True)
def picture(group, what, names, night):
    folder = f"{OUT}/{what.replace('/', '-')}_{night}".replace(' ', '_'); log = folder + '/log.txt'
    if not any(p.new for p in group) and (os.path.exists(folder + '/A.jpg') and not poor(folder) or os.path.exists(folder + '/failed')): return
    shutil.rmtree(folder, ignore_errors=True); w = folder + '/work'; os.makedirs(w + '/process')
    try:
        sets = collections.defaultdict(list); s = ''; seqs = []; notes = []
        for p in group: sets[(round(p.exp, 1 if p.exp < 10 else 0), p.iso)].append(p)
        longest = max(k[0] for k in sets); sets = {k: v for k, v in sets.items() if len(v) >= 3 and k[0] >= longest / 4} or {k: v for k, v in sets.items() if len(v) == max(map(len, sets.values()))}
        def put(kind, files):
            os.makedirs(f'{w}/{kind}', exist_ok=True)
            for n, q in enumerate(files): os.symlink(RAW + q.path, f'{w}/{kind}/{n:04d}.CR2')
            return f'cd {w}/{kind}\nconvert {kind} -out={w}/process\ncd {w}/process\n'
        for n, ((exp, iso), lights) in enumerate(sets.items()):
            darks = darks_for(lights); flats = flats_for(lights[0]); offset = f'"-bias=={OFFSET.get(lights[0].model)}"'
            if darks: s += put(f'dark{n}_', darks) + f'stack dark{n}_ rej 3 3 -nonorm -out={w}/mdark{n}\n'
            if flats: s += put(f'flat{n}_', flats) + f'calibrate flat{n}_ {offset}\nstack pp_flat{n}_ rej 3 3 -norm=mul -out={w}/mflat{n}\n'
            how = (f' -dark={w}/mdark{n} -cc=dark' if darks else f' {offset}' if flats else '') + (f' -flat={w}/mflat{n} -equalize_cfa' if flats else '') + ' -cfa'
            if len(lights) > 1: s += put(f'light{n}_', lights) + f'calibrate light{n}_' + how + '\n'; seqs.append(f'bkg_rgb_pp_light{n}_')
            else: s += put(f'light{n}_', lights) + f'calibrate_single light{n}_00001' + how + f' -debayer\nload pp_light{n}_00001\nsubsky 1\nsave {w}/alone/{n:04d}\n'; seqs = ['one_']; os.makedirs(w + '/alone', exist_ok=True)  # for Siril one file is no sequence; the sets are then all of one frame, together they are one
            notes.append(f'{len(lights)}x{exp:g}s ISO{iso} darks {len(darks)} flats {len(flats)}')
        seq = 'all' if len(seqs) > 1 else seqs[0]
        def coloured(pats=()): return f'cd {w}/process\n' + ''.join(f'calibrate pp_light{n}_' + (f' -dark={w}/pat{n}' if n in pats else '') + f' -cfa -debayer -prefix=rgb_\nseqsubsky rgb_pp_light{n}_ 1\n' for n in range(len(seqs))) + ('merge ' + ' '.join(seqs) + ' all\n' if len(seqs) > 1 else '')
        if seq == 'one_': s += f'cd {w}/alone\nconvert one_ -out={w}/process\ncd {w}/process\n'  # only now: every `stack` before it writes down the sequences it sees, short as they are
        else:
            ok, text = siril(w, s + coloured() + f'register {seq} -2pass\n', 3600, log); assert ok, 'the frames: ' + text[-300:]
            pats = pattern.find(w, seq, [len(v) for v in sets.values()], siril, log); notes.append(f'pattern of the sensor from sets {pats}' if pats else 'no pattern'); s = coloured(pats) if pats else f'cd {w}/process\n'
        total = sum(map(len, sets.values())); strict = ' -filter-wfwhm=2.5k -filter-round=2.5k' if total >= 8 else ''
        s += f'register {seq} -2pass\nseqapplyreg {seq}{strict} -framing=min\nstack r_{seq} rej 3 3 -norm=addscale -output_norm -rgb_equal -weight={"noise" if len(seqs) > 1 else "wfwhm"} -32b -out={folder}/sum\n'
        ok, text = siril(w, s, 3600, log); at = group[len(group) // 2].at
        if not ok and '-framing=min' in s: ok, text = siril(w, s[s.index(f'register {seq}'):].replace('-framing=min', '-framing=current').join([f'cd {w}/process\n', '']), 3600, log)
        assert ok, 'the sum: ' + ' / '.join(l for l in text.splitlines() if re.search('error|fail|not enough|cannot', l, re.I))[-300:]
        used = re.findall(r'complete\. (\d+) images', text); used = int(used[-1]) if used else 0
        _, W, H = size(folder + '/sum.fit')
        notes += linear(folder, w, *at[:2], at[3], group[0].model, 0.03 if flats else 0.07, W, H, log); quiet([folder]); notes += develop(folder, w, log)
        light = sum(p.exp for v in sets.values() for p in v) / 60
        with lock: open(OUT + '/summary.tsv', 'a').write('\t'.join([what, night, f'{used} of {total}', f'{light:.0f} min', f'{at[3]:.0f} mm', '; '.join(notes), ', '.join(names[:3]), group[0].path.split('/')[0]]) + '\n')
        print(dt.datetime.now().strftime('%H:%M:%S'), 'done', what, night, used, 'of', total, notes, flush=True)
    except Exception as e:
        open(folder + '/failed', 'w').write(traceback.format_exc()); print(dt.datetime.now().strftime('%H:%M:%S'), 'FAILED', what, night, str(e)[:300], flush=True)
    finally: shutil.rmtree(w, ignore_errors=True)
def main():
    os.makedirs(OUT, exist_ok=True); lights = [p for p in pics if p.kind == 'light' and p.exp >= 5 and p.points >= 8 and p.model in PIXEL and (not p.lens or p.lens >= 70 or p.model == 'Canon EOS 7D') and only in p.night]
    nights = collections.Counter()
    for p in lights: nights[p.night] += p.exp
    print(len(lights), 'lights in', len(nights), 'nights', flush=True); good = collections.Counter({1000: 1})
    for night, _ in nights.most_common(): one_night([p for p in lights if p.night == night], good)  # the nights with most light first
    print('end', dt.datetime.now().strftime('%H:%M:%S'), flush=True)
def one_night(lights, good):
    last = None; tonight = {}; print('==', lights[0].night, len(lights), 'lights,', round(sum(p.exp for p in lights) / 60), 'min', flush=True)
    with ThreadPoolExecutor(14) as pool:
        starts = [p for i, p in enumerate(lights) if i == 0 or p.night != lights[i - 1].night or (p.exp, p.iso) != (lights[i - 1].exp, lights[i - 1].iso) or (p.when - lights[i - 1].when).total_seconds() > 600 + p.exp or i % 12 == 0]
        for p in starts:  # one at a time, the whole machine looks for it
            if p.path in known: p.at = known[p.path]
            else:
                f = p.lens if p.lens and p.model != 'Canon EOS 7D' else None; near = last and last[0] == p.night and last[1]
                at = near and ask(p, near[0], near[1], near[3], 3 if near[3] < 1200 else 1.5); ladder = [f] if f else list(dict.fromkeys([k for k, _ in good.most_common(4)] + LADDER)) if p.night not in tonight else list(dict.fromkeys([tonight[p.night]] + LADDER))
                at = at or anywhere(p, pool, ladder); keep(p, at)
                if at and not f: good[min(LADDER, key=lambda k: abs(math.log(k / at[3])))] += 1
            if p.at: last = (p.night, p.at)
            if p.at and not p.lens: tonight[p.night] = p.at[3]
        print('starts placed', sum(1 for p in starts if p.at), 'of', len(starts), dt.datetime.now().strftime('%H:%M:%S'), flush=True)
        for p in lights:
            if known.get(p.path): p.at = known[p.path]
        seen = [p for p in lights if p.at]  # the starts, and what was placed before
        def rest(p):
            if p.path in known: p.at = known[p.path]; return
            for q in sorted((q for q in seen if q.night == p.night and q.lens == p.lens), key=lambda q: abs((q.when - p.when).total_seconds()))[:3]:
                at = ask(p, q.at[0], q.at[1], q.at[3], 2)
                if at: return keep(p, at)
            keep(p, None)
        list(pool.map(rest, [p for p in lights if p not in starts]))
    placed = [p for p in lights if p.at]; print('placed', len(placed), 'of', len(lights), dt.datetime.now().strftime('%H:%M:%S'), flush=True); groups = []
    for p in placed:
        g = next((g for g in groups if g[0].night == p.night and g[0].model == p.model and abs(math.log(g[0].at[3] / p.at[3])) < 0.05 and far(g[0].at, p.at) < 0.35 * p.at[2]), None)
        g.append(p) if g else groups.append([p])
    groups = [g for g in groups if len(g) >= 3]; groups.sort(key=lambda g: -sum(p.exp for p in g)); print(len(groups), 'pictures to make', flush=True); taken = collections.Counter()
    for g in groups:
        what, names = name(g[len(g) // 2].at); taken[(what, g[0].night)] += 1; n = taken[(what, g[0].night)]; picture(g, what + (f' ({n})' if n > 1 else ''), names, g[0].night)
if __name__ == '__main__':
    open(GUARD, 'w').close()
    try: all_again(sys.argv[2:]) if sys.argv[1:2] == ['again'] else main()
    finally: os.remove(GUARD); shutil.rmtree(AT + '/tmp', ignore_errors=True)
