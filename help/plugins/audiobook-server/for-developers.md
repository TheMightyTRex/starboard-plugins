# Audiobook server: For developers

How Audiobook server is built, for anyone who wants to change it or make one like it. It is MIT, by TheMightyTRexUK, and works with plug-in API `>=1.16 <2.0`.

## Its files

- [`starboard-plugin.json`](../../../audiobook-server/starboard-plugin.json)
- [`helper.py`](../../../audiobook-server/helper.py), the catalogue
- [`install.py`](../../../audiobook-server/install.py)
- [`logo.svg`](../../../audiobook-server/logo.svg)
- [`tests/test_audiobook_server.py`](../../../tests/test_audiobook_server.py)
- [`tools/make_app_helpers.py`](../../../tools/make_app_helpers.py), which copies `helper.py` into the manifest

## Containers

| Container | Network | Folders | Runs as | Starts | Limits |
|---|---|---|---|---|---|
| `main` | `lan`, published | `data:/helper`, `media/audiobooks:ro` | `10001:10001` | `always` | 64 MB, 0.25 core |

Its image is pinned by digest: `docker.io/library/python@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`, the official Python 3.12 image on Alpine.

## What Starboard and apps call

| Path | What it is |
|---|---|
| `GET /health` | Health: 200 while it runs |
| `GET /card` | The Audiobooks card (stat) |
| `GET /address` | The Address for your listening app page |
| `POST /scan` | The Scan now button, at most once a minute |
| `GET /opds` | The OPDS 1.2 start: All audiobooks, By author, Newest |
| `GET /opds/all`, `/opds/new`, `/opds/authors`, `/opds/author/<id>` | The feeds, 50 books a page with `next` and `previous` |
| `GET /opds/search?q=` and `/opds/search.xml` | The search and its OpenSearch description |
| `GET /file/<book>/<part>` and `/cover/<book>` | A part or a cover, with `Range` |

## How it works

- **No image of ours.** Python's standard library only, in the manifest's `files` as `app-0.1.0.py`, run by `command` in the official Python image.
- **Read only.** The audiobooks folder is mounted `:ro`. Files are served only by the id of a book and the number of a part from the last scan, never by a path from the request, and each is checked to be inside the folder.
- **No passwords yet.** TheMightyTRexUK chose OPDS only first (18 December 2026). Per-user passwords and listening progress are for a later version.
- **Address.** `STARBOARD_HOME_ADDRESS`, given by Starboard to a published container (plug-in API 1.16), plus `/opds`.

## Find out more

- [The plug-in collection's developer pages](../../developers/plug-in-api.md)
- [App plug-ins](../../developers/app-plug-ins.md)
- [Plug-in manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
