#!/bin/bash
# send.sh   what the maker needs: this code, the tables, and the raw pictures it does not have yet, under their paths in the archive. ASTRO_ARCHIVE, ASTRO_STATE, ASTRO_MAKER: see README.md
set -eu; cd "$(dirname "$0")"; at=/userdata/ai/astro; to=${ASTRO_MAKER:?}
rsync -a --rsh='ssh -a' night.py pattern.py meta.py rawcheck.py follow.py catalogs.sh graxpert "$to:$at/"
rsync -a --rsh='ssh -a' "${ASTRO_STATE:?}"/{survey.tsv,catalog.json} "$to:$at/"
rsync -a --rsh='ssh -a' "$ASTRO_STATE/kinds.tsv" "$to:$at/kinds.tsv.new"; ssh -a "$to" "python3 $at/follow.py"
cut -f1 "$ASTRO_STATE/kinds.tsv" | rsync -a --ignore-missing-args --no-owner --no-group --rsh='ssh -a' --files-from=- "${ASTRO_ARCHIVE:?}/" "$to:$at/raw/"
