# From the raw pictures to this site

Nobody sits at the keyboard: Siril and GraXpert do the work, these scripts tell them what to do.

Three machines. **Here**: the tables, the site. **The NAS**: the archive, read only for all but `to_nas.py`. **The maker**: a PC with a big GPU (AMD, ROCm) and docker, everything under `/userdata/ai/astro`.

| Variable | What it is |
|---|---|
| `ASTRO_ARCHIVE` | the archive of the NAS, as mounted here |
| `ASTRO_NAS` | the NAS, for ssh |
| `ASTRO_MAKER` | the maker, for ssh |
| `ASTRO_STATE` | a folder here for the tables. Not in Git: paths and names of a private archive |

## The steps

| | Script | Where | Reads | Writes |
|---|---|---|---|---|
| 1 | `survey.sh` | here | the header of every raw picture | `survey.tsv` |
| 2 | `classify.py` | here | the preview inside every raw picture | `kinds.tsv`: light, dark, flat, bias. Another word there, by hand, puts a picture aside |
| 3 | `send.sh` | here | archive, tables, this folder | `raw/` and the code on the maker. `follow.py` moves there what the owner moved in the archive |
| 4 | `rawcheck.py` | maker | `raw/` | `rawcheck.tsv`: the damaged files, left out of the sums |
| 5 | `night.py` | maker | all of the above | `out/<object>_<night>/`: `sum.fit`, `A.jpg` |
| 6 | `meta.py > meta.json` | maker | `out/` | the shooting data. Copy it to `ASTRO_STATE` |
| 7 | `to_nas.py --go` | here | `out/*/A.jpg` | `processed/` on the NAS, `delivered.tsv` |
| 8 | `to_site.py` | here | `processed/`, `raw/`, `meta.json`, `kinds.tsv`, `delivered.tsv`, `own.json` | `photos/`, `photos/single/` (one shot as it came out of the camera, to compare), `content/photos/` |
| 9 | `tools/deploy` | here | the site | the web server |

What is done is skipped: every step can start again. `to_nas.py` never touches a picture that the owner changed or threw away.

## What `night.py` does to a picture

1. Finds what the telescope looked at, from the stars: the raw pictures do not say it.
2. Takes away the darks that were as warm as the pictures, with their exposure and ISO, from any night, and the flats of the same night. Aligns the frames on the stars.
3. Takes away the fixed pattern of the sensor (`pattern.py`), which the drift of the stars would drag into streaks. It comes from the frames themselves, not aligned: a first sum says what is sky, the mean of what is left is the pattern. Each exposure has its own, because each has its own master dark. It needs three frames of one exposure, four in all, and a drift wider than a star; where there is less, there are no streaks either. Then it aligns the frames again, adds them up and rejects what is in one frame only.
4. Solves the sum, cuts the edges, takes the light of the sky away, sets the colours from the catalogue of the stars.
5. Measures black and middle of the stretch **before** the denoise, and writes them to `stretch.txt`: how bright a picture comes must not depend on how clean it is.
6. Takes the noise away with GraXpert's network, while the picture is still linear.
7. Stretches, adds a little saturation, writes `A.jpg`.

`night.py again [folder ...]` does steps 4 to 7 again. To change the look of one picture, edit its `stretch.txt` and do that.

## GraXpert

`graxpert/gx.py` runs the denoise model 3.0.2 of [GraXpert](https://github.com/Steffenhir/GraXpert) with torch, because the program itself has no support for this GPU. On the same crop the two differ by 1.2e-7 at most. A picture of 20 megapixels takes one minute.

Setup, once: `docker build -t graxpert-rocm graxpert`, then put the model in `graxpert/model/model.onnx`. GraXpert downloads it at its first denoise. sha256: `e61c880e7fb955917e91141660e66801c9de5c4f3d9946dc449e5a7dd7346563`. The model is CC BY-NC-SA 4.0, by the GraXpert team, and is not in this repository.

`catalogs.sh`, also once, downloads the star catalogues for Siril. `catalog.json` has the names and the places of the objects.
