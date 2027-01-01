# Create your own radio station: Settings

Starboard keeps the plug-in's settings. The station's own settings are on the station page.

## In Starboard

| Setting | What it does | Default |
|---|---|---|
| **Station page** | The address of the station page. Open it on a phone or computer on your home network. | Filled in |
| **Address of this plug-in** | The address Radio and your players reach this plug-in at, such as `http://192.168.1.20:8800`. The stream is this address plus `/live.mp3`. | Empty |
| **Radio's address** | The address of Radio, such as `http://192.168.1.20:8798`. **Add to Radio** puts the station in its list. | Empty |

## Set up your station

1. Open the station page.
2. Enter a name and, if you like, a slogan, then select **Set up station**.
3. It makes a folder for the station in the radio folder, such as `radio:my-station`, with four folders inside it for your files: `jingles`, `beds`, `pips` and `toh`.
4. Put your files in them with your usual file tools or the shared folder.
5. Under **Folders and files**, choose your music folder. Select **Choose a folder or file** and use the picker. It lists only the music folder and the radio folder.
6. Select **Scan the music**. The page says how many songs, jingles and beds it found, and how many songs have no year.

## The picker

Select **Open** to go into a folder, **Up one folder** to go back, and **Choose** by a folder or file to use it. A folder includes everything inside it. The whole picker works with Tab, Enter and Space, and the page says what is in each folder. You can choose up to 30 places for music, jingles and beds, and one file of your own for pips.

## Jingles

| Setting | What it does | Default |
|---|---|---|
| **Jingle every this many songs** | A jingle plays after this many songs. 0 turns jingles off. | 4 |
| **At least this many minutes apart** | A jingle does not play sooner than this after the last one. | 8 |

## The top of the hour

Turn on any of **A bed plays up to the top of the hour**, **Pips on the hour** or a **Spoken at the hour** choice to make the top of the hour. Then the last song before the hour ends at least 20 seconds early, and the gap is filled in a way that ends exactly on the hour. A song is never cut off. A jingle plays after it.

| Setting | What it does | Default |
|---|---|---|
| **A bed plays up to the top of the hour** | A bed from your beds fills the gap with a fade in and a fade out. | Off |
| **End on the hour** | The bed is the track whose length fits the gap best, so it is trimmed as little as possible. A bed that is too short is played again to fill the gap. | Off |
| **Pips on the hour** | Five short tones a second apart and a long one that starts on the hour, over the end of the bed. The plug-in makes them itself. A file of your own in **Pips file of your own** replaces them, and is placed so that it ends on the hour. | Off |
| **Spoken at the hour** | Nothing, the song name, the time or both, spoken over the bed. The time is spoken right before the pips. If there is not enough room, the song name is left out first, then the time. | Nothing |
| **Longest bed, in seconds** | The top of the hour starts when this much is left before the hour. From 30 to 600. | 180 |

Example: with a 3 minute bed limit, the last song ends 2 minutes 40 seconds before 9 o'clock. A 2 minute 50 second bed is chosen, trimmed to fit with a fade out, with "That was Blue by Ann" near the start and "It is nine o'clock" before the pips.

## Voice and announcements

| Setting | What it does | Default |
|---|---|---|
| **Voice** | **eSpeak NG** is built in and speaks in a plain robot voice. **Piper** sounds more natural. It needs the `piper` program in the plug-in and a voice file, with the ending `.onnx`, that you choose with the picker. When Piper is not ready, eSpeak NG speaks, and the page says so. | eSpeak NG |
| **Say the station name every this many minutes** | "You are listening to" and the station name and slogan. 0 turns it off. From 0 to 240. | 0 |
| **Say what is coming up every this many songs** | "Coming up next" and the song and artist that really play next. 0 turns it off. From 0 to 20. | 0 |
| **Public stream** | Says the artist only, never the song title. Use it when others can listen. | Off |
| **Weather at the hour** and **Place** | The weather for the place, in a line at the top of the hour. | Off |
| **Transport at the hour** | The tube, DLR, Overground and Elizabeth line lines that have a problem. Nothing is said when all is well. | Off |
| **Transport for London app key** | Optional, in Starboard. The open data works without one, within a small limit. | Empty |

Announcements never play in the 2 minutes before the hour, and never cut a song off. When there is not room at the hour, the transport line goes first, then the weather, then the song name, then the time.

### Outside services

The weather comes from Open-Meteo and the transport status from Transport for London. Only the place name goes to Open-Meteo, and nothing about you or your music goes to either. Both are off until you turn them on. If one cannot be reached, nothing is said on air, and the page and the plug-in's card in Starboard say what went wrong.

### Example pack

Select **Make an example pack of jingles and beds** under **Voice and announcements**. It adds three short jingles and two beds, 1 minute and 2 minutes 30 seconds long, to your station's folders. It never replaces a file of yours, and it makes nothing when they are already there.

## Time blocks and shows

A block is a day or days and a time on the station's clock. Under **Time blocks and shows**, enter a name, choose the days and the start and end, then select **Save block**.

| Part | What it does |
|---|---|
| **Days, Starts, Ends** | The block starts at its start time and stops when its end time comes. A block that ends before it starts runs over midnight, such as 23:00 to 01:00 on Friday, which goes on into Saturday. Two blocks cannot overlap. |
| **Block jingles** | Up to 5 jingle files of their own, chosen with the picker. A folder counts as the files in it. A sixth is refused with a message. |
| **The block's jingles** | **Play instead of the station's jingles**, or **Play as well as the station's jingles**. Outside any block the station's own jingles play. |
| **Block bed** | A bed of its own for the top of the hour that falls in the block. Without one, the station's beds are used. |

A block never cuts a song off. When a block starts or ends while a song is playing, the song plays to its end, and the change begins with the next item.

**Example, a 90s hour:** name it `90s Friday`, choose Friday, from `20:00` to `21:00`, choose a folder holding 5 jingles, and leave **Play instead of the station's jingles**. Those 5 jingles play in that hour and the station's usual jingles play at other times.

### Shows

Tick **This block is a show that picks songs from their tags** to give the block rules. The tags are read from your music files when you scan.

| Rule | What it does |
|---|---|
| **Year from, Year to** | Only songs in these years, such as 1990 to 1999. A song with no year tag is left out, and the page lists those songs so you can tag them. |
| **Genres, Artists, Albums to play** | Only songs with one of these, separated with commas. |
| **Genres, Artists, Albums to leave out** | Songs with any of these are never played in the show. |
| **Lowest rating** | Only songs rated at least this, from 1 to 5. Songs with no rating tag are left out. |
| **Songs before a song repeats, before the same artist** | How many other songs must play before a song, or an artist, comes round again. |

Select **Check how many songs match** before you save. A show needs at least 10 matching songs. With fewer, the station's own music plays in its place, and the page says so in a message.

## Listen

The station address is on the page. Select **Add to Radio** to put it in Radio's list, where it plays like any other station, and in Jellyfin's Live TV through Radio. If the station's address is on your home network, turn on **Stations on your home network** in Radio first.

## Find out more

- [Install](install.md)
- [Problems](problems.md)
