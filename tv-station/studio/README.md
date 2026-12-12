# The TV channel studio (front end)

A small Preact front end for the studio at `/t/<token>/studio` (DASH-699, phase 2). It is plain JSX, the design system's classes
(`ds-components.css`, `ds-tokens.css`, served by `app.py`) and about 40 KB of script. No Tailwind, no router, no state library.

- `src/logic.js` plain functions (origin words, routes, preview, display preferences). `src/parts.jsx` the parts (tree, field row,
  preview stage, display menu). `src/main.jsx` the app and its views. `src/studio.css` the layout only. `src/api.js` the JSON API.
- Phase 3: `src/schedule.jsx` (the Schedule area: week grid, Shows at set times, Next 24 hours), `src/breaks.jsx` (the break grid editor and its preview), `src/schedule-logic.js` (times, names, tab keys, the timeline's shares and legend). The break preview comes from the plug-in (`breakpreview.py`, the stream's own rules); `test/fixtures/break_preview.json` is read by the Python tests and the front end tests alike.
- `test/` front end tests (`node:test`, bundled by esbuild; the parts are rendered to `.test-build/rendered.html`, which the
  Python words test also reads).
- Build and test: `tools/tv_studio_build.sh build|test` from the repository root (a throw-away `node:22-slim` container, so this
  computer needs no Node), or `npm ci && node build.mjs [--test] [--out DIR]` where Node exists. Output: `../studio-dist/` (not committed).
- The image: `tv-station/Dockerfile` builds the same files in a stage that is not shipped and copies only `studio.js` and `studio.css`.
  CI: `.github/workflows/tv-studio.yml` (pull requests) and `tv-station-image.yml` (the image).
- Dependencies are pinned by `package-lock.json` (preact, esbuild, preact-render-to-string). Run `npm audit` when you change them.
- Checks: `tools/tv_a11y.sh` (needs the build) runs axe and the keyboard and focus checks on the studio; `tools/tv_measure.py` measures.
- Phase 4: `src/packs.jsx` (the Broadcast packs gallery, choosing a pack for a network or channel with origin chips, the pack customiser with four tabs, the colour field and the audition), `src/media.jsx` (the Media library buckets, upload, server folder mounting, the music pool and the audio trimmer), `src/colour.js` (WCAG contrast and the one-press fix), `src/audio.js` (Web Audio audition, browser only), `src/packs-logic.js` (filters, choices, trim words), `src/common.jsx` (tab list, confirm notice, focus helper). The server side is `studiopacks.py`, `guards.py` and the `packs`, `kits`, `kit/<id>`, `media` and `music` reads, the `style`, `music`, `files`, `pack_choose`, `handoff_use`, `mount` and `guard` changes and the three upload routes in `app.py`: the old pages' own functions, so both read and write the same files.
- Phase 4b: `src/marks.jsx` (break marks in one programme, opened from Programmes this week and Next 24 hours), `src/webads.jsx` (Add a video from YouTube, in Your own short videos), `src/marks-logic.js` (typed times, the checks, the bar, YouTube addresses). The server side is `marks.py`, `promopick.py` and `youtarr.py`, with the `marks/<channel>/<programme>` and `adverts_web` reads and the `marks`, `youtarr_set` and `web_advert_*` changes in `app.py`.
- Phase 5: `src/designs.jsx` (Animations and bumpers: a card for each of the 7 parts, the design picker in a dialog with your own video first, the logo and words of each part, the plain movements), `src/designs-logic.js` (finding designs, the words on each choice, keeping still). The preview stage in `src/parts.jsx` has the 7 parts as moments and plays the design shown. The server side is `catalogue.py` and `catalogue.json` (210 designs as data), with the `catalogue` and `designs/<scope>/<id>` reads and the `design`, `design_reset`, `look`, `look_reset` and `look_all` changes in `app.py`.
