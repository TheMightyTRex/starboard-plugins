# Radio: For developers

Radio is a small Python program that uses only the standard library. Its code is in `radio/` in the plug-ins repository, and `tests/test_radio.py` tests it against stations made for the test.

## Parts

| File | What it does |
|---|---|
| `app.py` | The web server: the player page, the station list, search, `/stream/<id>` and `/now/<id>` |
| `stations.py` | The list, and the stations that a search returned, by id |
| `directory.py` | Radio Browser: search, a play count, one vote every 10 minutes |
| `proxy.py` | The stream proxy and its checks |
| `lists.py` | M3U and PLS to write and read, the Jellyfin Live TV channel list, and the part of Subsonic that lists internet radio stations |
| `page.py` | The player page |
| `listen.py` | The listen page, with the Cast button |

## The stream proxy

A station plays only from `/stream/<id>`, and an id names a station in your list or a search, never an address that arrives in a request. For each address, and each redirect, it finds the name's address and refuses loopback, link-local, private and reserved addresses unless the owner allows the home network. It then connects to the address it checked and, for `https://`, checks the certificate against the name. It follows up to 4 redirects and resolves an M3U or PLS address to the stream it names. It reads the song titles a station sends (ICY metadata), takes them out of the audio and keeps the latest for `/now/<id>`. It sends `Access-Control-Allow-Origin: *` so a Chromecast can fetch the audio.

## Manifest

- Permissions: `network:lan` and `network:port`.
- One container, published, started when needed, 96 MB of memory.
- Settings: `address`, `listeners`, `lan_stations` and a custom `player` link.

## Find out more

- [Plug-in manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
