#!/usr/bin/env python3
"""classify.py   what each raw picture is, from its own preview (read only): light, dark, bias or flat. Writes kinds.tsv. What it has seen already it knows again by name and time, also in another folder: the owner tidies up. What is not in the archive any more goes away.
A light has stars, small and round points well above their surroundings; a dark has only lone hot pixels, whose neighbours are dark even when the picture is made four times smaller (`wide`: light around the forty brightest points over their own); a flat is bright and smooth."""
import io, os, subprocess, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
OUT = os.environ['ASTRO_STATE']; ROOT = os.environ['ASTRO_ARCHIVE'] + '/'; KINDS = OUT + '/kinds.tsv'
SPLIT = float(os.environ.get('SPLIT', 0.5))
seen = {(os.path.basename(c[0]), c[6]): c for c in (l.rstrip('\n').split('\t') for l in open(KINDS))} if os.path.exists(KINDS) else {}
def look(c):
    path = os.path.normpath(c[0] + '/' + c[1])
    try:
        jpg = subprocess.run(['exiftool', '-b', '-PreviewImage', ROOT + path], capture_output=True, timeout=60).stdout
        im = Image.open(io.BytesIO(jpg)); im.draft('L', (im.width // 4, im.height // 4)); a = np.asarray(im.convert('L'), dtype=np.float32)
        a = a[a.shape[0] // 6:-a.shape[0] // 6, a.shape[1] // 6:-a.shape[1] // 6]; h, w = (s // 8 * 8 for s in a.shape); a = a[:h, :w]
        level = float(np.median(a)); block = a.reshape(h // 8, 8, w // 8, 8).max(axis=(1, 3)); base = a.reshape(h // 8, 8, w // 8, 8).mean(axis=(1, 3))
        s = float(c[4]); e = np.pad(a - level, 1); near = sum(np.roll(e, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1)) - e
        peak = (e >= np.maximum.reduce([np.roll(e, (y, x), (0, 1)) for y in (-1, 0, 1) for x in (-1, 0, 1)])) & (e > 25)
        top = np.argsort(np.where(peak, e, 0), axis=None)[-40:]; top = top[peak.flat[top]]; wide = float(np.median(near.flat[top] / e.flat[top])) if len(top) else 0
        points = int(peak.sum()); stars = int((block - base > 60).sum())
        kind = 'bias' if s < 0.002 and level < 40 else 'flat' if level > 60 and stars < 5 and s < 5 else 'light' if points >= 5 and (wide > SPLIT or level >= 4) else 'dark' if level < 4 else 'unsure'
        return f"{path}\t{kind}\t{s:g}\t{c[5]}\t{level:.0f}\t{stars}\t{c[2]}\t{c[3]}\t{points}\t{wide:.2f}"
    except Exception as e: return f"{path}\tbroken\t{c[4]}\t{c[5]}\t-\t-\t{c[2]}\t{type(e).__name__}"
rows = [l.rstrip('\n').split('\t') for l in open(OUT + '/survey.tsv', errors='replace')]; new = [c for c in rows if (c[1], c[2]) not in seen]
with ThreadPoolExecutor(3) as pool: lines = ['\t'.join([os.path.normpath(c[0] + '/' + c[1])] + seen[c[1], c[2]][1:]) for c in rows if (c[1], c[2]) in seen] + list(pool.map(look, new))
with open(KINDS + '.new', 'w') as f: f.writelines(l + '\n' for l in sorted(lines))
os.rename(KINDS + '.new', KINDS); print(len(rows), 'pictures,', len(new), 'looked at')
