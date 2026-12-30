# Radio: Settings

Radio's settings are on its page in Settings. Starboard draws them and keeps them.

## Player

| Setting | What it does | Default |
|---|---|---|
| **Player** | The address of the player page. Open it on a phone or computer on your home network. | Filled in |
| **Web address of this plug-in** | The `https://` address you reach Radio at, such as `https://radio.example.com`. Stations with a plain `http://` address inside an `https://` page, and a Chromecast, need it. Leave it empty if you only use the player at home on `http://`. | Empty |
| **Most listeners at once** | Each listener holds one connection to a station. From 1 to 32. | 8 |
| **Stations on your home network** | Off, a station whose address is inside your network is refused. Turn on for your own station, such as an Icecast server at home. | Off |

## Your stations

Your list is kept in the player page, not here. Search Radio Browser, the community directory of stations, by name, country or tag, then select **Add to my list**. Or enter a station's stream address under **Your stations**. An address starts with `http://` or `https://`, and an address that holds a playlist (M3U or PLS) plays the first stream it names.

## Lists for other players

Under **Your stations**, download your list as **M3U** or **PLS**, or import a file. A list names this plug-in's own address for each station, never the station's, so it plays over `https://` and on a Chromecast, and sharing it reveals nothing about where a station is.

**Subsonic apps:** in a Subsonic app that plays internet radio, add this plug-in's address as the server. Any user name and password are accepted, so anyone on your home network can listen. The app lists your stations under internet radio. Radio answers nothing else of Subsonic's.

## Jellyfin Live TV

Your stations can be radio channels in Jellyfin's Live TV, so Jellyfin apps on a television or phone play them.

1. In Jellyfin, go to **Dashboard**, then **Live TV**, then add a tuner of the type **M3U Tuner**.
2. For **File or URL**, enter this plug-in's address followed by `/livetv.m3u`, such as `http://192.168.1.20:8798/livetv.m3u`.
3. Save, then refresh the guide data. The stations appear under Live TV channels. Each is marked as radio in the list, which a Jellyfin that reads that mark shows as a radio channel.

Jellyfin reads each station through this plug-in too, so a station with a plain `http://` address works. If Jellyfin reaches the server at another address than your browser does, enter it in **Address Jellyfin uses to reach this plug-in**.

## Find out more

- [Install](install.md)
- [Problems](problems.md)
