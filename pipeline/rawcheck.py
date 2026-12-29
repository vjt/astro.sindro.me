#!/usr/bin/env python3
"""rawcheck.py   on the maker: decodes every CR2 of raw/ with libraw and writes rawcheck.tsv (path, code of open/unpack, number of `data corrupted` reports, first offset, size). Needs LD_LIBRARY_PATH=squashfs-root/usr/lib."""
import ctypes as C, os, sys
from concurrent.futures import ProcessPoolExecutor
AT = '/userdata/ai/astro/'; CB = C.CFUNCTYPE(None, C.c_void_p, C.c_char_p, C.c_longlong)
def one(p):
    L = C.CDLL('libraw.so.27'); L.libraw_init.restype = C.c_void_p; bad = []
    cb = CB(lambda d, f, at: bad.append(at)); h = C.c_void_p(L.libraw_init(0)); L.libraw_set_dataerror_handler.argtypes = [C.c_void_p, CB, C.c_void_p]; L.libraw_set_dataerror_handler(h, cb, None)
    a = L.libraw_open_file(h, os.fsencode(AT + 'raw/' + p)); b = L.libraw_unpack(h) if a == 0 else 'none'; L.libraw_close(h)
    return p, a, b, len(bad), bad[0] if bad else '', os.path.getsize(AT + 'raw/' + p)
if __name__ == '__main__':
    files = sorted(os.path.relpath(os.path.join(d, f), AT + 'raw') for d, _, fs in os.walk(AT + 'raw') for f in fs if f.lower().endswith('.cr2'))
    with ProcessPoolExecutor(14) as pool, open(AT + 'rawcheck.tsv', 'w') as out:
        n = bad = 0
        for r in pool.map(one, files, chunksize=8): out.write('\t'.join(map(str, r)) + '\n'); n += 1; bad += bool(r[1] or r[2] or r[3])
    print(n, 'raws', bad, 'bad')
