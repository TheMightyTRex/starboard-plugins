# Radio speakers: For developers

Radio speakers is a small Python program that uses only the standard library. Its code is in `radio-speakers/` in the plug-ins repository, and `tests/test_radio_speakers.py` tests it against a Cast speaker made for the test (over TLS) and a UPnP device.

## Parts

| File | What it does |
|---|---|
| `app.py` | The web server: the speakers page and its API |
| `speakers.py` | The list, and one set of actions over the three kinds |
| `castv2.py` | The part of Google Cast's protocol needed to start a station, stop it and set the volume |
| `upnp.py` | DLNA and Sonos: AVTransport and RenderingControl over SOAP |
| `addresses.py` | Which addresses a speaker may have |
| `page.py` | The speakers page |

## Why no search

Finding speakers needs multicast on the home network, and a plug-in container has no route to it. Each speaker is added by its IP address instead. A change to Starboard that gives a plug-in the host network would allow a search, and is not made.

## Safety

A speaker address must be an IP address inside the home network: a name, loopback and public addresses are refused. A DLNA device's control addresses must be on the same computer as its description. A description that holds a document type or entity is refused. A speaker is told to play only `<Radio's address>/stream/<id>` for a station in Radio's own list.

## Manifest

- Permissions: `network:lan` and `network:port`. Requires Radio: `needs` names `radio` (Starboard's own check of a plug-in that needs another is DASH-997).
- One container, published, started when needed, 64 MB of memory.
- Settings: `radio_address`, `music_assistant_address` and a custom link.

## Find out more

- [Plug-in manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
