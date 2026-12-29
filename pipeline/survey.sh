#!/bin/bash
# survey.sh   the header of every raw picture of the archive (read only), as one table: survey.tsv. ASTRO_ARCHIVE, ASTRO_STATE: see README.md
cd "${ASTRO_ARCHIVE:?}" || exit 1; out=${ASTRO_STATE:?}/survey.tsv
find . -path '*/@eaDir' -prune -o -type f -iname '*.cr2' -print0 | nice -n 10 xargs -0 -P 3 -n 60 exiftool -fast2 -q -T -d '%Y-%m-%dT%H:%M:%S' \
    -Directory -FileName -DateTimeOriginal -Model -ExposureTime# -ISO -FNumber -FocalLength# -LensModel -CameraTemperature -ImageWidth -ImageHeight > "$out.new" && mv "$out.new" "$out"
wc -l "$out"
