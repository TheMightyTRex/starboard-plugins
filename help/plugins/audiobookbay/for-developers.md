# AudioBookBay (cached): For developers

How it is built, for anyone who wants to change it or make one like it. It is MIT, by TheMightyTRexUK, and works with plug-in API `>=1.40 <2.0`. It is not made by or connected to AudioBookBay.

## Its files

- [`starboard-plugin.json`](../../../audiobookbay/starboard-plugin.json)
- [`app.py`](../../../audiobookbay/app.py): routes, settings, the two ways out
- [`abbscraper.py`](../../../audiobookbay/abbscraper.py): the gentle reader and its stop rules
- [`abbparse.py`](../../../audiobookbay/abbparse.py): reads listing and details pages
- [`abbstore.py`](../../../audiobookbay/abbstore.py): SQLite with a full-text index
- [`sbplugin.py`](../../../audiobookbay/sbplugin.py), [`Dockerfile`](../../../audiobookbay/Dockerfile), [`install.py`](../../../audiobookbay/install.py), [`logo.svg`](../../../audiobookbay/logo.svg)
- [`tests/test_audiobookbay.py`](../../../tests/test_audiobookbay.py) and saved pages in `tests/fixtures/audiobookbay`

## How it works

- One container on the VPN network, Python's standard library only. It reads the site through the VPN, or, if you choose, through Starboard's fetch (`fetch` permission and the site names in `fetch`).
- A Starboard job runs every 6 hours and only starts a read when one is due (every 3 days by default). The read runs in the background.
- Search is SQLite FTS5: every word that is not a stop word must match, best match first, with the title and author counting most.
- The Discover page is Starboard's `discover` field (API 1.29): Starboard POSTs `/discover` for each view and search, with the ticks that are on as `toggles` and a link on each item for each author (API 1.40), and `/item` for Add.

  The answer to `/item` is a magnet link, which Starboard sends to Reelix. The plug-in never has Reelix's key.
- `POST /search` is for Search the sites. Starboard sends `{"q": "words", "limit": 20}` under **Audiobooks** before it asks Reelix, and the plug-in answers `{"source", "total", "results"}`. Each result has a text `id` (the one `/item` takes), `title` (with the author), `size` in bytes, `published`, `info_url` (the audiobook's page) and `categories` (`[3030]`). Fewer than 2 letters gives no results, and `limit` is at most 100.
- When the cache answers with no results, is turned off or does not answer, Starboard searches the sites through Reelix as before. **Get** on a cached row goes through `/item`, the same as **Add** on Discover.

## Find out more

- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
- [Settings](settings.md)
