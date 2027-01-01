"""pattern.py   the fixed pattern of the sensor, from the lights themselves; used by night.py.
What the master dark leaves (its own noise, another temperature, the response of each point) stays at the same place of the sensor, while the stars drift over it from frame to frame. The sum follows the stars, so it drags every such point along the drift: streaks, "walking noise".
Here the frames are NOT aligned: each one less the sky, moved back to where that frame was, leaves the pattern and noise, and the mean over the frames leaves the pattern. night.py takes it away from every frame like a second dark, before the colours are made.
Nothing here is a threshold on the picture: what the sky is comes from two sums of half the frames each, how far the two can be wrong is measured at the stars, and the windows are the drift and the width of a star."""
import math, re
import numpy as np, fits
from concurrent.futures import ThreadPoolExecutor
def box(a, n):  # mean over n x n points, n odd; at the edge over those that are there
    for ax in (0, 1):
        c = np.cumsum(a, axis=ax, dtype='f8'); c = np.concatenate([np.zeros_like(c[:1] if ax == 0 else c[:, :1]), c], axis=ax); i = np.arange(a.shape[ax]); hi, lo = np.minimum(i + n // 2 + 1, len(i)), np.maximum(i - n // 2, 0); k = (hi - lo).astype('f8')
        a = ((c[hi] - c[lo]) / k[:, None] if ax == 0 else (c[:, hi] - c[:, lo]) / k).astype('f4')
    return a
def mean(a, good, n): return box(a * good, n) / np.maximum(box(good.astype('f4'), n), 1e-6)  # the same over the good points only
def spread(a): a = a[::7, ::5]; return 1.4826 * float(np.median(np.abs(a - np.median(a))))  # sigma of the noise, stars or not
def fit(f, e, s):  # how many times e is in f, whose noise is s. A point where e is strong counts once, so that no burnt star decides
    k = 1.0
    for _ in range(9): w = 1 / (s * s + (k * e) ** 2); k = float((w * f * e).sum(dtype='f8') / (w * e * e).sum(dtype='f8'))
    return k
def places(seq):  # from Siril's .seq after `register`: for each frame the matrix to the reference, None if it has none, and the width of its stars
    rows = [re.match(r'R\S* (\S+) .* H (.*)', l) for l in open(seq)]; out = [(np.array(r[2].split(), 'f8').reshape(3, 3), float(r[1])) for r in rows if r]; return [(h if h[2, 2] else None, s) for h, s in out]
def sky(a, b, far, near):  # the sky, from the sums of the two halves: what is smooth over `far`, and of the finer part as much as both halves have, in windows of `near`
    good = (a != 0) & (b != 0); smooth, fine = np.empty_like(a), np.empty_like(a)
    for c in range(len(a)):
        x, y = ((q - mean(q, good[c], far)) * good[c] for q in (a[c], b[c])); z = fit(x, y, spread(x)); s, d = (a[c] + z * b[c]) / 2, (x - z * y) / 2  # the halves may have another exposure; d is the noise of s
        smooth[c] = mean(s, good[c], far); e = (s - smooth[c]) * good[c]; fine[c] = e * np.clip(1 - box(d * d, near) / np.maximum(box(e * e, near), 1e-30), 0, 1)
    return smooth, fine, good.astype('f4')
def sample(a, x, y):  # the value between four points
    i, j = np.floor(x).astype('i4'), np.floor(y).astype('i4'); u, v = (x - i).astype('f4'), (y - j).astype('f4'); i, j = np.clip(i, 0, a.shape[1] - 2), np.clip(j, 0, a.shape[0] - 2)
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v
def rest(frame, H, model, far, near):  # one calibrated frame, its colours not made yet, less the sky: rest and doubt about the sky, both over the noise; noise
    head, F = fits.read(frame); F = F[0]; rows, cols = F.shape; pat = re.search(rb"BAYERPAT= *'(\w{4})", head)[1].decode(); r, doubt, noise = np.empty_like(F), np.empty_like(F), np.empty((2, 2), 'f4'); smooth, fine, good = model; n, star = far // 2 | 1, near // 2 | 1  # of each colour every second point
    for j in (0, 1):
        for i in (0, 1):
            x, y = np.meshgrid(np.arange(i, cols, 2, 'f8'), rows - 1 - np.arange(j, rows, 2, 'f8')); w = H[2, 0] * x + H[2, 1] * y + H[2, 2]; u, v = (H[0, 0] * x + H[0, 1] * y + H[0, 2]) / w, rows - 1 - (H[1, 0] * x + H[1, 1] * y + H[1, 2]) / w  # Siril counts the rows from the top, the file from the bottom
            c = 'RGB'.index(pat[(rows - 1 - j) % 2 * 2 + i]); f = F[j::2, i::2]; E = sample(fine[c], u, v); M = sample(smooth[c], u, v) + E; ok = (u >= 1) & (v >= 1) & (u < cols - 2) & (v < rows - 2) & (sample(good[c], u, v) > 0.999)
            if not ok.any(): r[j::2, i::2] = np.nan; doubt[j::2, i::2] = 0; noise[j, i] = 1; continue
            h = box((f - mean(f, ok, n)) * ok, star); b = fit(h, box(E * ok, star), spread(h)); E *= b; M *= b; q = f - M; q -= np.median(q[ok]); M -= np.median(M[ok]); s = spread(q)  # over a whole star: its light is the same in frame and sum, its peak is not
            for _ in range(2):  # around each point the frame is a straight line of the sky: glow changes the one term, clouds the other
                w = ok / (s * s + E * E); most = 3 / np.sqrt(np.maximum(w, 1e-30)); k, m = box(np.clip(q, -most, most) * ok, star), box(M * ok, star); S = np.maximum(box(w, n), 1e-30); K, X = box(w * k, n) / S, box(w * m, n) / S
                z = (box(w * k * m, n) / S - K * X) / np.maximum(box(w * m * m, n) / S - X * X, 1e-6 * s * s); q = q - K - z * (M - X); s = spread(q)
            g = ok * E * E / (s * s + E * E) ** 2; d = max(float((g * (q * q - s * s)).sum(dtype='f8') / (g * E * E).sum(dtype='f8')), 0) ** .5  # what is left at the stars, as a part of them: the seeing of this frame
            r[j::2, i::2] = np.where(ok, q / s, np.nan); doubt[j::2, i::2] = d * np.abs(E) / s; noise[j, i] = s
    return r.astype('f2'), doubt.astype('f2'), noise
def together(rests, strip=256):  # the mean over the frames, each with the weight of what is known there; what only one frame has is out at 3 sigma, as in the sums of night.py
    rows, cols = rests[0][0].shape; s = np.stack([q[2] for q in rests]); P, m = np.zeros((rows, cols), 'f4'), np.zeros((rows, cols), 'f4')
    def some(y):
        r, e = (np.stack([q[k][y:y + strip] for q in rests]).astype('f4') for k in (0, 1)); S = np.tile(s, (1, r.shape[1] // 2 + 1, cols // 2 + 1))[:, :r.shape[1], :cols]; r *= S; e *= S; v = S * S + e * e; none = np.isnan(r); r[:, none.all(0)] = 0
        w = (~none & (np.abs(r - np.nanmedian(r, axis=0)) < 3 * np.sqrt(v))) / v; W = np.maximum(w.sum(0), 1e-30); P[y:y + strip] = (w * np.where(none, 0, r)).sum(0) / W; m[y:y + strip] = (w * e).sum(0) / W
    with ThreadPoolExecutor(8) as pool: list(pool.map(some, range(0, rows, strip)))
    for j in (0, 1):
        for i in (0, 1): p = P[j::2, i::2]; v = spread(p) ** 2; p *= v / (v + m[j::2, i::2] ** 2)  # where the sky may be wrong by more than the pattern is strong (the core of a galaxy, a burnt star), no pattern is better than a wrong one
    return P
def find(w, seq, counts, siril, log):  # after `register`: makes pat<n>.fit in w for each set of pp_light<n>_ that can have one, and returns their numbers. counts: how many frames each set has
    at = places(f'{w}/process/{seq.rstrip("_")}_.seq'); frames = [f'{w}/process/pp_light{n}_{k + 1:05d}.fit' for n, c in enumerate(counts) for k in range(c)]; have = [i for i, (h, _) in enumerate(at) if h is not None]; near = 2 * math.ceil(np.median([at[i][1] for i in have])) + 1
    middle = np.array([int(re.search(rb'NAXIS%d *= *(\d+)' % k, open(frames[0], 'rb').read(2880))[1]) / 2 for k in (1, 2)] + [1]); spot = {i: (at[i][0] @ middle)[:2] / (at[i][0] @ middle)[2] for i in have}
    def way(mine): p = np.array([spot[i] for i in mine]); return float(np.hypot(*(p.max(0) - p.min(0))))
    sets = {n: [i for i in have if sum(counts[:n]) <= i < sum(counts[:n + 1])] for n in range(len(counts))}
    sets = {n: mine for n, mine in sets.items() if len(mine) >= 3 and way(mine) > near}  # three frames, or none is in the middle; and a star must leave its own place, or what is under it cannot be seen. Without drift there are no streaks either
    if len(have) < 4 or not sets: return []  # two halves of two
    half = len(have) // 2; s = f'cd {w}/process\nseqapplyreg {seq} -framing=current -prefix=m_\n'
    for k, (a, b) in enumerate(((1, half), (half + 1, len(have)))): s += f'unselect m_{seq} 1 {len(have)}\nselect m_{seq} {a} {b}\nstack m_{seq} rej 3 3 -norm=addscale -weight=noise -filter-included -32b -out={w}/half{k}\n'
    ok, text = siril(w, s, 3600, log); assert ok, 'the two halves: ' + text[-300:]
    far = int(min(way(have), 10 * near)) | 1  # what is longer than the drift looks the same in sky and pattern: it stays in the sky. Ten windows of a star are wide enough, and a wider one is less at home on a galaxy. Measured on M31: 35, 75 and 151 points give the same noise, the wider take more of the galaxy, the narrower more of the faint stars
    model = sky(*(fits.read(f'{w}/half{k}.fit')[1] for k in (0, 1)), far, near)
    for n, mine in sets.items():
        with ThreadPoolExecutor(6) as pool: P = together(list(pool.map(lambda i: rest(frames[i], at[i][0], model, far, near), mine)))
        fits.write(f'{w}/pat{n}.fit', P[None], fits.read(frames[mine[0]])[0])
    return list(sets)
