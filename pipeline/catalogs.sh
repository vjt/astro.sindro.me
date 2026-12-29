#!/bin/bash
# catalogs.sh   the two Gaia star catalogues that Siril reads from disk (positions, and spectra for the colours), from Zenodo, checked against its md5
D=/userdata/ai/astro/catalogs; mkdir -p $D/photo; cd $D
python3 - <<'P' > list
import json, urllib.request
for r, d in ((14692304, '.'), (14738271, 'photo')):
    for f in json.load(urllib.request.urlopen(f'https://zenodo.org/api/records/{r}', timeout=60))['files']:
        if f['key'].endswith('.bz2'): print(f['checksum'][4:], d, f['key'], f['links']['self'])
P
get() { md5=$1 d=$2 k=$3 u=$4; out=$d/${k%.bz2}; [ -e "$out" ] && exit 0
    for t in 1 2 3; do curl -sL --retry 3 -o "$d/$k" "$u" && [ "$(md5sum < "$d/$k" | cut -c1-32)" = $md5 ] && nice bunzip2 "$d/$k" && { echo "ok $k"; exit 0; }; rm -f "$d/$k"; done; echo "FAILED $k"; }
export -f get; head -1 list | xargs -L1 bash -c 'get "$@"' _; tail -n +2 list | xargs -L1 -P 3 bash -c 'get "$@"' _; echo done
