# Starboard plug-ins: rules for AI agents

The catalogue of plug-ins for Starboard (TheMightyTRex/starboard). Each folder is one plug-in that runs in a locked-down container and talks to Starboard over its plug-in API. Start from `~/Documents/Claude/README.md`.

## Map

| Where | What it holds |
|---|---|
| `<plug-in>/` | One plug-in: `starboard-plugin.json` (manifest), `app.py`, `Dockerfile`, `CHANGELOG.md`, `README.md`, `logo.svg` |
| `_shared/` | Code every plug-in carries: `sbplugin.py` (API client, copied into each plug-in), `run.py`, `theme.js`, and `ds-tokens.css` and `ds-components.css` (design system copies, never edit) |
| `catalogue.json` | The catalogue Starboard reads: one entry per plug-in |
| `help/` | The plug-ins help centre (`help/plugins/<id>/`), written to the two-tier rules in `help/HOW-THIS-HELP-IS-WRITTEN.md`. `help-centre.json` lists topics |
| `tests/` | One `test_<plug-in>.py` per plug-in, `test_manifest_contract.py` for every manifest, fixtures and stand-in apps |
| `tools/` | Zips, image publishing and sync scripts |
| `.github/workflows/` | CI: contract tests, image builds, `starboard-check.yml` (Starboard's plug-in tester) |

## Commands

- Contract tests (quick, standard library only): `python3 -m unittest tests.test_manifest_contract tests.test_service_plugins`.
- One plug-in: `python3 -m unittest tests.test_<name>`. All: `python3 -m unittest discover -s tests`.
- The Starboard side (tester, API contract, smoke test) runs from the Starboard worktree: `bash tools/check-api.sh`.
- Heavy builds (Docker images, long runs) go through `/mnt/pool/build-cache/heavy-run-wt2`.

## How to change it

- Work in a worktree off `origin/main` under `/mnt/pool/build-cache/wt-<name>`. Never commit in `~/src/starboard-plugins`.
- Open a pull request, wait for CI to pass, then merge (squash). Do not merge on a red check.
- A change to a plug-in needs a version bump in its `starboard-plugin.json`, a line in its `CHANGELOG.md`, and its `catalogue.json` entry in step. `sbplugin.py` copies stay identical to `_shared/` (`tests/test_sbplugin_sync.py`).
- Plug-in help changes go with the plug-in, in `help/plugins/<id>/`.
- A design system copy change in `_shared/` needs a patch version bump and a changelog line for each plug-in that serves it. Refresh the copies with the design system's `tools/sync.py`, then put that library commit in `design-system.pin`; the Design system copies check (`.github/workflows/design-system-copies.yml`) fails when a copy differs from the library at the pinned commit.

## Rules for every change

- One pattern, one part: use the design system classes; no plug-in-only version of a part. Controls side by side share one height token; rows of cards line up.
- Lightweight first: keep idle memory low. Measure before and after, and never fold optional plug-ins such as Soulseek into standard figures.
- Plug-in API changes are additive only (the developer promise in `~/Documents/Claude/design/api-compatibility.md`). Ask for the least scope; say in plain words what a plug-in may change.
- Browser and terminal set-ups change together.
- Writing: British English, sentence case, no em dashes, no contractions, never "See" or "Look" in text people read (name the thing instead), short sentences. The guide is `docs/CONTENT-DESIGN.md` in the design system.
- No employer or work client names anywhere. Sign as TheMightyTRexUK (GitHub owner TheMightyTRex); never use a personal name in repositories, docs, commits or pages.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Releases, tags and anything on the live server need the owner's OK. Never release or tag on your own.
- Take the recommended choice on a question and record it in `~/Documents/Claude/DECISIONS-WAITING.md` as `[taken: recommended]`.
