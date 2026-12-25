# Style library

A list of styles (broadcast packs for Create your own TV channel) that other people made. It is for the Online sources plug-in's page **Styles from the library**. **It is empty, and it stays a private draft until the owner of Starboard's plug-ins has read each style and
chosen to list it.**

## What may be listed (rules of 28 November 2026)

A style may be listed when its licence allows reuse, with changes, when credit is given. Allowed licence ids:

| Licence id | Notes |
|---|---|
| MIT, Apache-2.0, BSD-2-Clause, BSD-3-Clause, ISC | Code and general work |
| CC0-1.0, Unlicense | Public domain dedications |
| CC-BY-3.0, CC-BY-4.0 | Pictures, music, video: credit is required |
| OFL-1.1 | Fonts |

**Not allowed as a pack:** any NonCommercial or NoDerivatives licence, GPL, AGPL, LGPL, CC-BY-SA and other share-alike licences. Any licence that is not on the list above is not allowed either.

**Link only until the owner decides:** CC-BY-SA-3.0, CC-BY-SA-4.0, GPL-2.0, GPL-3.0,
AGPL-3.0, LGPL-2.1 and LGPL-3.0 may appear as a link entry, which is never downloaded. A link entry is a name, the maker and a link to the maker's page.
NonCommercial and NoDerivatives licences are not listed at all.

**Unknown or no licence (owner, 28 November 2026):** allowed, as the work may be personal and for personal use. It is a link entry
only, with the licence `"Unknown"` (or left out). The maker and the credit line are optional for it.

The page labels it **Licence not
known. For your own use only.** 

This repository is public, so a style with an unknown licence is **never hosted or redistributed here**. It has no zip in `packs/` and no preview of its pictures. A person who wants one imports it on their own server (Import a kit in Create your own TV channel). Share only what you made or
have the right to share.

Every pack entry also needs:

- the **licence id** from the allowed list, or a list of **parts** (below) when a pack mixes licences;
- the **exact credit line** the licence requires (`credits`, or each part's `credit`);
- the **maker** and a **source** link (https) to where the style came from;
- a **`LICENCE.txt` in the pack** that carries each part's licence (its id or a link to its text) and its credit line, word for word;
- who read it and when (`reviewed`).

A pack must be a creative work, not a folder of unchanged stock pictures or music.

## An entry

```json
{"id": "evening-news", "kind": "pack", "name": "Evening news", "maker": "A. Maker", "licence": "MIT",
 "credits": "Pictures and music by A. Maker", "source": "https://example.org/a-maker/evening-news", "size": 123456, "sha256": "<64 letters and numbers>",
 "file": "packs/evening-news.zip", "preview": "previews/evening-news.png", "reviewed": {"by": "TheMightyTRex", "on": "2026-11-30"}}
```

### A pack with more than one licence

Give `licences` instead of `licence`. Each part has a name, a licence id from the allowed list and its own credit line:

```json
{"id": "harbour-lights", "kind": "pack", "name": "Harbour lights", "maker": "A. Maker and B. Artist",
 "licences": [{"part": "Pictures and layout", "licence": "MIT", "credit": "Pictures and layout by A. Maker"},
              {"part": "Music", "licence": "CC-BY-4.0", "credit": "Harbour Theme by B. Artist, CC BY 4.0"}],
 "source": "https://example.org/harbour-lights", "size": 123456, "sha256": "<64 letters and numbers>",
 "file": "packs/harbour-lights.zip", "preview": "previews/harbour-lights.png", "reviewed": {"by": "TheMightyTRex", "on": "2026-11-30"}}
```

### A link entry

```json
{"id": "sunset-kit", "kind": "link", "name": "Sunset kit", "maker": "C. Maker", "licence": "CC-BY-SA-4.0",
 "credits": "Sunset kit by C. Maker, CC BY-SA 4.0", "link": "https://example.org/sunset-kit", "reviewed": {"by": "TheMightyTRex", "on": "2026-11-30"}}
```

A link entry has no file, size or sha256 and is never downloaded. An unknown-licence one looks like this:

```json
{"id": "garage-kit", "kind": "link", "name": "Garage kit", "licence": "Unknown", "link": "https://example.org/garage-kit",
 "reviewed": {"by": "TheMightyTRex", "on": "2026-11-30"}}
```

## Checks

`python3 tools/check_style_library.py` checks the file. Every licence id must be on the allowed list (link only ones only on link entries). Every credit line and the maker must be given (not for an unknown licence, which must be a link entry). A pack must have an https source.

The zip must exist, and its size and sha256 must match.

The zip must be a pack (a `pack.json`, a `LICENCE.txt`, no path outside it). The `LICENCE.txt` must carry each part's licence (its id or link) and each credit line word for word. The preview must exist, and nothing may be bigger than 25 MB. The Online sources plug-in repeats the licence and credit checks
before it uses a style.
