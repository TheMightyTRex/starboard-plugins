# Create your own radio station

Makes a radio station from your own music, with jingles and a top of the hour with a bed, pips and the time. It plays
only while someone listens, and Radio plays it like any other station.

A Starboard plug-in by TheMightyTRexUK, MIT licence. Needs the Radio plug-in.

## What it may do

- It reaches your home network, to give Radio the station's address.
- It opens its own page and the station's stream on your home network, at a port Starboard chooses.
- It reads your music folder and keeps the station's files in a folder of its own inside the radio folder. It changes nothing else.
- It runs FFmpeg and a speech program only while someone listens (and a little to read tags), so it rests when nobody does.

## Set up

1. Add Radio, then add this plug-in, under Settings, Plug-ins.
2. Set **Address of this plug-in** and **Radio's address**.
3. Open the station page, enter a name and select **Set up station**. It makes `media/radio/<name>/` with `jingles`, `beds`, `pips` and `toh` folders.
4. Put your jingles and beds in those folders, choose your music folder, and select **Scan the music**.
5. Select **Add to Radio**.

## The rules

- **Jingle every N songs**, at least some minutes after the last one.
- **The top of the hour:** the last song ends at least 20 seconds before the hour, then a bed fills the gap with a fade in and a fade out, with the song name and the time spoken over it and the pips over its end. A jingle follows. A song is never cut off.
- **End on the hour:** picks the bed whose length fits the gap best, so it is trimmed as little as possible.
- **Pips:** five short tones a second apart and a long one on the hour, made by the plug-in at 1000 Hz. The long one starts on the hour and lasts half a second.

## How it keeps you safe

- A folder or file can be chosen only inside the music and radio folders. A path that leaves them, or a link out of them, is refused.
- Nothing plays until someone listens.

## Tests

`python3 -m unittest tests.test_radio_station`
