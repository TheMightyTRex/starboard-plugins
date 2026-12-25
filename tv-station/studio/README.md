# The TV channel studio (front end)

A small Preact front end for the studio at `/t/<token>/studio` (DASH-699, phase 2). It is plain JSX, the design system's classes
(`_shared/ds-components.css`, `_shared/ds-tokens.css`, the plug-ins' one copy, served by `app.py`) and about 40 KB of script. No Tailwind, no router, no state library.

- `src/logic.js` plain functions (origin words, routes, preview, display preferences).
- `src/parts.jsx` the parts (tree, field row, preview stage, display menu).
- `src/main.jsx` the app and its views. The file `src/studio.css` is the layout only. The file `src/api.js` is the JSON API.
- Phase 3: `src/schedule.jsx` is the Schedule area (week grid, Shows at set times, Next 24 hours). The file `src/breaks.jsx` is the break grid editor and its preview. The file `src/schedule-logic.js` has times, names, tab keys, the timeline's shares and legend.

  The break preview comes from the plug-in (`breakpreview.py`, the stream's own rules). The Python tests and the front end tests alike read `test/fixtures/break_preview.json`.
- `test/` front end tests (`node:test`, bundled by esbuild; the parts are rendered to `.test-build/rendered.html`, which the
  Python words test also reads).
- Build and test: `tools/tv_studio_build.sh build|test` from the repository root (a throw-away `node:22-slim` container, so this
  computer needs no Node), or `npm ci && node build.mjs [--test] [--out DIR]` where Node exists. Output: `../studio-dist/` (not committed).
- The image: `tv-station/Dockerfile` builds the same files in a stage that is not shipped and copies only `studio.js` and `studio.css`.
  CI: `.github/workflows/tv-studio.yml` (pull requests) and `tv-station-image.yml` (the image).
- Dependencies are pinned by `package-lock.json` (preact, esbuild, preact-render-to-string). Run `npm audit` when you change them.
- Checks: `tools/tv_a11y.sh` (needs the build) runs axe and the keyboard and focus checks on the studio; `tools/tv_measure.py` measures.
- Phase 4: `src/packs.jsx` has the Broadcast packs gallery and choosing a pack for a network or channel with origin chips. It also has the pack customiser with four tabs, the colour field and the audition. The file `src/media.jsx` has the Media library buckets, upload, server folder mounting, the music pool and the audio trimmer.

  The file `src/colour.js` has WCAG contrast and the one-press fix, and `src/audio.js` the Web Audio audition (browser only). The file `src/packs-logic.js` has filters, choices and trim words, and `src/common.jsx` the tab list, confirm notice and focus helper.

  The server side is `studiopacks.py` and `guards.py`, with the `packs`, `kits`, `kit/<id>`, `media` and `music` reads. Then the `style`, `music`, `files`, `pack_choose`, `handoff_use`, `mount` and `guard` changes and the three upload routes in `app.py`. These are the old pages' own functions, so both read and write the same files.
- Phase 4b: `src/marks.jsx` has break marks in one programme, opened from Programmes this week and Next 24 hours. The file `src/webads.jsx` has Add a video from YouTube, in Your own short videos. The file `src/marks-logic.js` has typed times, the checks, the bar and YouTube addresses.

  The server side is `marks.py`, `promopick.py` and `youtarr.py`, with the `marks/<channel>/<programme>` and `adverts_web` reads. Then the `marks`, `youtarr_set` and `web_advert_*` changes in `app.py`.
- Phase 5: `src/designs.jsx` has Animations and bumpers. That is a card for each of the 7 parts and the design picker in a dialog with your own video first. It also has the logo and words of each part, and the plain movements. The file `src/designs-logic.js` has finding designs, the words on each choice and keeping still.

  The preview stage in `src/parts.jsx` has the 7 parts as moments and plays the design shown. The server side is `catalogue.py` and `catalogue.json` (210 designs as data), with the `catalogue` and `designs/<scope>/<id>` reads. Then the `design`, `design_reset`, `look`, `look_reset` and `look_all` changes in `app.py`.
- Phase 6 follow-up: `src/recipe.js` has the recipe's values at a moment, the logo corner and the showing a design needs (the same rules as `overlays.py`). The file `src/recipe.jsx` draws one recipe in a frame, over a made-up light or dark picture. The preview and the picker use them for the designs the stream draws. The file `app.py` reads `recipes/<part>`.
- Phase 9 (DASH-772 and DASH-773, 1.0.0): `src/channels.jsx` has the list of channels with order, numbers and On air, and Add a channel. It also has a channel's Basics, What it shows and the library picker. The file `src/channels-logic.js` has the words, the checks and the filters.

  The file `src/packs.jsx` has Add a pack from a zip with its downloads and the check's table (`zipRows` in `src/packs-logic.js`). The file `src/common.jsx` has the dialog, the slide-out and the sortable list's drag. The server side is the `channel_*`, `logo_remove` and `source_*` changes, the `sources` and `library` reads, and the `logo` and `packzip` uploads in `app.py`.
