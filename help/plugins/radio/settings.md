# Radio: Settings

Radio's settings are on its page in Settings. Starboard draws them and keeps them.

## Player

| Setting | What it does | Default |
|---|---|---|
| **Saved station directory** | A link to the player page's **Station directory** section, where you choose which languages, countries and genres the saved copy keeps. The next section says how. | Filled in |
| **Player** | The address of the player page. Open it on a phone or computer on your home network. | Filled in |
| **Web address of this plug-in** | The `https://` address you reach Radio at, such as `https://radio.example.com`. Stations with a plain `http://` address inside an `https://` page, and a Chromecast, need it. Leave it empty if you only use the player at home on `http://`. | Empty |
| **Most listeners at once** | Each listener holds one connection to a station. From 1 to 32. | 8 |
| **Allow casting** | On, the listen page shows a **Cast to a speaker** button. Selecting it loads Google's Cast script, so Google learns that the page was opened. Off, there is no button and nothing is loaded from Google. | On |
| **Address of Radio speakers** | Optional. The address of the [Radio speakers](../radio-speakers/install.md) plug-in, such as `http://192.168.1.20:8799`. The player then links to it, to play a station on a speaker. | Empty |
| **Stations on your home network** | Off, a station whose address is inside your network is refused. Turn on for your own station, such as an Icecast server at home. | Off |

## Station directory

Radio keeps a small saved copy of the station directory (Radio Browser), so a search is fast and works when the internet does not. The copy is a file on disk, and Radio holds none of it in memory.

1. On the player page, go to **Station directory**. It says when the copy was last read and how many stations it holds.
2. Under **What to keep**, tick the **Languages**, **Countries** and **Genres** you want. You can tick several of each. A station must match one of each kind you choose, and a kind with nothing ticked allows any. At first the copy keeps English stations in the United Kingdom and the United States, of any genre.
3. Select **Save and read the directory**. Radio reads the directory again for your new choice.

Radio reads the directory about once a week on its own. To read it sooner, select **Read the directory now**. You can read it at most once every 30 seconds. If a read fails, Radio keeps the last good copy and says so. The copy holds at most 5,000 stations.

**Search** reads the saved copy first. If nothing is saved yet, or you select **Search the live directory instead**, Radio asks the directory itself.

## Favourites and the last 10 stations

Select **Favourite** on any station to keep it under **Favourites**. Select it again, or **Remove**, to take it out. Use **Move up** and **Move down** to change the order, and **Play** to listen. Favourites stay when you update or restart Radio.

**Last 10 stations** lists the last ten different stations you played, newest first. Select **Clear the list** to empty it.

## The listen page

Add `/listen` to Radio's address to open one page with every station in your list and a **Play** button for each. Select **Cast to a speaker**, choose a Chromecast or other cast speaker, then select **Play** on a station to hear it there. Select **Stop casting** to end it.

Casting needs the page to open at an `https://` address (set **Web address of this plug-in**) and Google Chrome or Microsoft Edge. Turn off **Allow casting** to remove the button.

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
