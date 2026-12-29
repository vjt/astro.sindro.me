#!/usr/bin/env python3
"""to_nas.py [--go]   the finished pictures, out/<object>_<night>/A.jpg on the machine that makes them, to <object>/<session>/processed on the NAS. Without --go it only says what it would do.
The owner works on those files too, so nothing of his is touched: delivered.tsv remembers what this put there: path, md5, folder of out/. The same md5 is still there: replaced. Another one: he has changed it, left alone.
Nothing there any more: he threw it away, it does not come back. ASTRO_MAKER, ASTRO_NAS: the two machines, for ssh; ASTRO_STATE: where delivered.tsv is."""
import os, re, subprocess, sys
MAKER, NAS = os.environ['ASTRO_MAKER'], os.environ['ASTRO_NAS']; AT, ROOT = '/userdata/ai/astro/out', '/volume1/docs/Foto/astro'; LEDGER = os.environ['ASTRO_STATE'] + '/delivered.tsv'
# the folder of each object, by the name that night.py gives it
FOLDER = {
    'M 2': 'M2', 'M 8': 'M8 Laguna', 'M 11': 'M11 Anatra selvatica', 'M 13': 'M13 Ercole', 'M 15': 'M15', 'M 16': 'M16 Aquila', 'M 17': 'M17 Omega', 'M 20': 'M20 Trifida',
    'M 24': 'M24 Nube del Sagittario', 'M 27': 'M27 Manubrio', 'M 31': 'M31 Andromeda', 'M 32': 'M31 Andromeda', 'M 110': 'M31 Andromeda', 'M 33': 'M33 Triangolo', 'M 42': 'M42 Orione',
    'M 43': 'M42 Orione', 'M 45': 'M45 Pleiadi', 'M 53': 'M53', 'M 56': 'M56', 'M 57': 'M57 Anello', 'M 63': 'M63 Girasole', 'M 65': 'M66 Tripletto del Leone', 'M 66': 'M66 Tripletto del Leone',
    'M 71': 'M71', 'M 101': 'M101 Girandola', 'M 51': 'M51 Vortice', 'East Veil Nebula': 'NGC 6992 Velo est', 'Filamentary Nebula': 'NGC 6960 Velo ovest',
    'Fireworks Galaxy': "NGC 6946 Fuochi d'artificio", 'Bubble Nebula': 'NGC 7635 Bolla', 'Snowball Nebula': 'NGC 6781', 'Crescent Nebula': 'NGC 6888 Crescente',
    'Blinking Planetary Nebula': 'NGC 6826 Occhiolino', 'Double Cluster': 'NGC 869 Doppio ammasso', 'Heart Nebula': 'IC 1805 Cuore', 'Soul Nebula': 'IC 1848 Anima',
    "Barnard's Galaxy": 'NGC 6822 Galassia di Barnard', 'Cocoon Nebula': 'IC 5146 Bozzolo', 'Vega': 'Vega', 'Altair': 'Altair', 'Aldebaran': 'Aldebaran', 'Blue Snowball': 'NGC 7662 Palla di neve blu',
    'M 92': 'M92', 'Pacman Nebula': 'NGC 281 Pacman', 'MIRACH': 'Mirach e NGC 404', 'NGC6871': 'NGC 6871', 'γ Cas Nebula': 'Gamma Cassiopeiae', 'M27': 'M27 Manubrio', 'M92': 'M92',
    '20.95h+31.3': 'NGC 6992 Velo est', 'Pelican Nebula': 'IC 5070 Pellicano', 'North America Nebula': 'NGC 7000 Nord America', '21.00h+44.8': 'NGC 7000 Nord America',
    '20.95h+44.0': 'NGC 7000 Nord America', '20.97h+43.6': 'NGC 7000 Nord America',
}
CLOCK = {'2024-04-18': '2024-09-02', '2024-04-19': '2024-09-03'}  # nights when the clock of the camera was wrong: Jupiter tells the true date
def there(host, where, find): return dict(reversed(l.split('  ', 1)) for l in subprocess.run(['ssh', '-a', host, f"cd '{where}' && {find} -print0 | xargs -0 md5sum"], capture_output=True, text=True, check=True).stdout.splitlines())
made = there(MAKER, AT, "find . -mindepth 2 -maxdepth 2 -name A.jpg"); now = there(NAS, ROOT, "find . -path '*/@eaDir' -prune -o -type f -path '*/processed/*.jpg'")
sessions = [l[2:] for l in subprocess.run(['ssh', '-a', NAS, f"cd '{ROOT}' && find . -mindepth 2 -maxdepth 2 -type d"], capture_output=True, text=True, check=True).stdout.splitlines()]
ours = {l.split('\t')[0]: l.rstrip('\n').split('\t')[1:] for l in open(LEDGER)} if os.path.exists(LEDGER) else {}; send = []
for a, md5 in sorted(made.items()):
    d = a.split('/')[1]; name, night = d.rsplit('_', 1); o = FOLDER.get(re.sub(r'^M(\d+)$', r'M \1', name.replace('_', ' '))); n = CLOCK.get(night, night); s = [x for x in sessions if x.startswith(f'{o}/{n}')]
    if len(s) != 1: print('no folder, or more than one:', d, o, n, s); continue
    to = f'{s[0]}/processed/{o} {n}.jpg'; old = now.get('./' + to)
    if old == md5: continue
    if to in ours and old != ours[to][0]: print('thrown away by him, skipped:' if old is None else 'changed by him, skipped:', to); continue
    if to not in ours and old: print('there, and not ours, skipped:', to); continue
    print('new' if old is None else 'again', to); send.append((d, to, md5))
print(len(send), 'to send,', len(ours), 'delivered so far')
if '--go' in sys.argv:
    for d, to, md5 in send:  # a name of its own first, so that nobody sees half a picture
        q = to.replace("'", "'\\''"); src = subprocess.Popen(['ssh', '-a', MAKER, f'cat "{AT}/{d}/A.jpg"'], stdout=subprocess.PIPE)
        r = subprocess.run(['ssh', '-a', NAS, f"cd '{ROOT}' && f='{q}' && mkdir -p \"${{f%/*}}\" && cat > \"$f.new\" && chmod 644 \"$f.new\" && md5sum < \"$f.new\" && mv \"$f.new\" \"$f\""], stdin=src.stdout, capture_output=True, text=True)
        assert r.returncode == 0 and r.stdout.split()[0] == md5, (to, r.stdout, r.stderr); ours[to] = [md5, d]
        with open(LEDGER + '.new', 'w') as f: f.writelines('\t'.join([k, *v]) + '\n' for k, v in sorted(ours.items()))
        os.rename(LEDGER + '.new', LEDGER)
    print('sent', len(send))
