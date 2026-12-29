#!/usr/bin/env python3
"""gx.py IN.fits OUT.fits [IN.fits OUT.fits ...]   GraXpert's denoise (denoising.py at 3.1.0rc2, model 3.0.2, whole strength) with the network run by torch on the GPU.
Same tiles, same sums, same blend as theirs, only the engine differs: on a piece of M 31 the two results were equal to 1.2e-7. FITS of three layers, 32 bits, linear."""
import os, sys, time, warnings, numpy as np, onnx, torch
from onnx2torch import convert
import fits
warnings.filterwarnings('ignore'); BATCH = int(os.environ.get('BATCH', 32)); T, S, O, LIMIT = 256, 128, 64, 10.0  # tile, step, border thrown away, brightest thing the network has learnt
net = convert(onnx.load('/model/model.onnx')).eval().to('cuda')
def quiet(first):
    H, W, _ = first.shape; median = np.median(first[::4, ::4], axis=[0, 1]).astype('f4'); mad = np.median(np.abs(first[::4, ::4] - median), axis=[0, 1]).astype('f4'); im = first
    ni, nj = H // S + 1, W // S + 1; im = np.concatenate((im, im[H - (ni * S - H):]), 0); im = np.concatenate((im, im[:, W - (nj * S - W):]), 1); h, w, _ = im.shape
    im = np.concatenate((im[:O], im, im[h - O:]), 0); im = np.concatenate((im[:, :O], im, im[:, w - O:]), 1); out = im.copy(); spots = [(S * i, S * j) for j in range(nj) for i in range(ni)]
    with torch.inference_mode():
        for k in range(0, len(spots), BATCH):
            now = spots[k:k + BATCH]; x = np.stack([(im[y:y + T, z:z + T] - median) / mad * 0.04 for y, z in now]).astype('f4')
            r = net(torch.from_numpy(np.clip(x, -LIMIT, LIMIT)).to('cuda')).float().cpu().numpy(); r = np.where(x < LIMIT, r, x) / 0.04 * mad + median
            for (y, z), tile in zip(now, r): out[y + O:y + O + S, z + O:z + O + S] = tile[O:O + S, O:O + S]
    return np.clip(np.where(first < LIMIT / 0.04 * mad + median, out[O:H + O, O:W + O], first), 0, 1)
for src, dst in zip(sys.argv[1::2], sys.argv[2::2]):
    t = time.time(); head, a = fits.read(src); out = quiet(np.moveaxis(a, 0, -1)); assert np.isfinite(out).all(), src
    fits.write(dst + '.new', np.moveaxis(out, -1, 0), head); os.rename(dst + '.new', dst); print('quiet', src.split('/')[-2], round(time.time() - t), 's', flush=True)
