"""FITS as Siril writes it, 32 bits and three layers: read(path) -> header, array (layers, rows, columns); write(path, array)."""
import re, numpy as np
def read(path):
    raw = open(path, 'rb').read(); at = 0
    while raw[at:at + 2880].find(b'END' + b' ' * 77) < 0: at += 2880
    at += 2880; card = lambda k: int(re.search(rb'%s *= *(-?\d+)' % k, raw[:at])[1]); assert card(b'BITPIX') == -32
    n = [card(b'NAXIS%d' % k) for k in range(card(b'NAXIS'), 0, -1)]; n = n if len(n) == 3 else [1] + n
    return raw[:at], np.frombuffer(raw, '>f4', n[0] * n[1] * n[2], at).reshape(n).astype('f4')
def write(path, a, head=None):
    if head is None:
        cards = ['SIMPLE  =                    T', 'BITPIX  =                  -32', 'NAXIS   =                    3'] + [f'NAXIS{i}  = {n:20d}' for i, n in zip((1, 2, 3), a.shape[::-1])] + ['END']
        head = ''.join(c.ljust(80) for c in cards).encode(); head += b' ' * (-len(head) % 2880)
    b = a.astype('>f4').tobytes(); open(path, 'wb').write(head + b + b'\0' * (-len(b) % 2880))
