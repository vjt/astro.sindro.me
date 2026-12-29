#!/usr/bin/env python3
"""follow.py   on the maker, started by send.sh: the owner moved pictures in his archive, so raw/ and the tables that go by path move too. kinds.tsv is how it was, kinds.tsv.new how it is.
A picture that he threw away goes from raw/ to gone/, and out of the tables."""
import os
AT = os.path.dirname(os.path.abspath(__file__)) + '/'; key = lambda c: (os.path.basename(c[0]), c[6]); rows = lambda f: [l.rstrip('\n').split('\t') for l in open(AT + f)] if os.path.exists(AT + f) else []
now = {key(c): c[0] for c in rows('kinds.tsv.new')}; to = {c[0]: now.get(key(c)) for c in rows('kinds.tsv')}; moved = gone = 0
for a, b in to.items():
    if a == b or not os.path.exists(AT + 'raw/' + a): continue
    b = AT + ('raw/' + b if b else 'gone/' + a); moved += b.startswith(AT + 'raw/'); gone += b.startswith(AT + 'gone/')
    if os.path.exists(b): os.remove(AT + 'raw/' + a) if os.path.samefile(AT + 'raw/' + a, b) or open(AT + 'raw/' + a, 'rb').read() == open(b, 'rb').read() else print('two different ones:', a, b); continue
    os.makedirs(os.path.dirname(b), exist_ok=True); os.rename(AT + 'raw/' + a, b)
for f in ('places.tsv', 'rawcheck.tsv'):
    r = [[to.get(c[0], c[0])] + c[1:] for c in rows(f)]
    with open(AT + f + '.new', 'w') as o: o.writelines('\t'.join(c) + '\n' for c in r if c[0])
    os.rename(AT + f + '.new', AT + f)
os.rename(AT + 'kinds.tsv.new', AT + 'kinds.tsv')
for d, _, _ in os.walk(AT + 'raw', topdown=False):
    if not os.listdir(d): os.rmdir(d)
print(moved, 'moved,', gone, 'gone')
