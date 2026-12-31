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

## Listen

The station address is on the page. Select **Add to Radio** to put it in Radio's list, where it plays like any other station, and in Jellyfin's Live TV through Radio. If the station's address is on your home network, turn on **Stations on your home network** in Radio first.

## Find out more

- [Install](install.md)
- [Problems](problems.md)
