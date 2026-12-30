# astro.sindro.me

Astrophotos by Marcello Barnaba, with their shooting data. Hugo, no theme, no framework.

- `data/objects.yaml`: the objects, their names in English and Italian, type and constellation.
- `content/photos/<object>-<night>.md`: one picture, front matter only. Focal length, scale and centre are measured from the stars.
- `photos/<object>-<night>.jpg`: the pictures at full size. They are not in Git: `tools/get-photos` downloads them from the site.
- `photos/single/<object>-<night>.jpg`: one raw shot of the same night, as it came out of the camera, for the pictures whose raw files still exist. Not in Git either.
- `pipeline/`: how the raw pictures become these ones, with Siril and GraXpert.
- `i18n/`: every word of the pages. Both languages are built from the same files.

Build: `tools/get-photos && hugo`. The first build makes the smaller sizes and takes a few minutes, the next ones a second or two. Deploy: `ASTRO_HOST=user@host tools/deploy`. Then `tools/check-mobile.mjs` opens every page at phone sizes, in a Chrome with remote debugging, and lists what sticks out or is too small to tap.

## Licences

The pictures are [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/): use them for anything, credit Marcello Barnaba. The code is MIT, see `LICENSE`.
