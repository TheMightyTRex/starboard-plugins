# Create your own radio station: For developers

Create your own radio station is a small Python program that uses the standard library, FFmpeg and eSpeak NG. Its code is in `radio-station/` in the plug-ins repository, and `tests/test_radio_station.py` tests it with a made-up clock and short made-up sounds.

## Parts

| File | What it does |
|---|---|
| `planner.py` | What plays next, from a time on the station's clock. Pure logic, with no files or clock of its own |
| `render.py` | The top of the hour as one file of exact length, and the generated pips |
| `engine.py` | The stream: items decoded in turn, kept to the clock, encoded to MP3 for the listeners |
| `library.py` | Tags and lengths, read once per file with ffprobe |
| `blocks.py` | Time blocks: their times, the rule against overlap, and which block covers a moment |
| `shows.py` | Which songs a show's rules on tags pick |
| `voices.py` | Speech: Piper when ready, otherwise eSpeak NG, kept by a hash of the words |
| `weather.py`, `tfl.py` | Open-Meteo and Transport for London, read in the background and kept, with the fetch passed in so tests need no internet |
| `example_pack.py` | Makes the example jingles and beds with FFmpeg |
| `roots.py` | The music and radio folders, and the rule that a place stays inside them |
| `config.py` | The station's settings, checked on the way in |
| `app.py`, `page.py` | The web server and the station page |
| `safepath.py`, `speak.py` | Shared parts, copies of `_shared/` |

## The top of the hour

The planner asks for each item when the one before has ended, with the exact time that point is on the station's clock. A song is chosen only if it ends at least 20 seconds before the hour. When the time left is at most the longest bed, or no song fits, it makes one item that ends exactly on the hour: the bed trimmed or repeated to fill the gap with fades, the spoken lines placed at offsets from the start, and the pips. The sixth pip starts on the hour, so the item ends half a second later. `render.py` makes it with one FFmpeg command and the tests check its length and the pip times to a few hundredths of a second.

## Manifest

- Permissions: `network:lan` and `network:port`. Requires Radio: `needs` names `radio` (Starboard's own check of a plug-in that needs another is DASH-997).
- One container, published, started when needed, 512 MB of memory, mounting `media/music` read only and `media/radio`.
- Settings: a custom link, `station_address` and `radio_address`.

## Find out more

- [Plug-in manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
