# Changelog

## 0.4.0 (2 January 2027)

### Added
- **Set-up wizard:** sets up Radio first if needed, then asks for the name, music, jingles, speech and weather, tests each answer and builds the station. You can skip it or run it again. Needs Starboard 1.42.

### Changed
- **No `toh` folder:** a new station no longer makes one. A `toh` folder you already have is left alone, and you can remove it by hand.

## 0.3.2 (1 January 2027)

### Changed
- **Needs Radio, said properly:** the manifest now lists Radio in `needs_plugins` (plug-in API 1.41) instead of `needs`, so Starboard installs Radio first, shows it before you install, and will not remove Radio while this plug-in needs it.

## 0.3.1 (31 December 2026)

### Changed
- **Design system styles (DASH-1004):** Shared design system styles refreshed (the boards, search and reflow fixes of DASH-1004); nothing you use changes on screen except long words and large text wrapping.

## 0.3.0 (31 December 2026)

### Added
- **Voice:** eSpeak NG is built in. Piper is used when its program and a voice file you choose are there, and eSpeak NG speaks when they are not.
- **Announcements:** the station name every so many minutes, and what is coming up before every so many songs. A public stream says the artist, never the song.
- **Weather and transport at the hour:** the local weather from Open-Meteo and the tube, DLR, Overground and Elizabeth line problems from Transport for London, spoken over the bed. Both are off by default, say nothing when they fail, and show in the settings as outside services.
- **Example pack:** one button makes three jingles and two beds that the plug-in synthesises itself, so you can try the station with nothing to license.

### Changed
- Spoken lines at the hour are placed again using how long each really takes. When there is not room, transport goes first, then the weather, then the song name, then the time.

## 0.2.0 (31 December 2026)

### Added
- **Time blocks:** a day or days and a start and end time, such as a 90s hour on Friday from 20:00 to 21:00, with up to 5 jingles of their own and a bed of their own. Block jingles play instead of the station's jingles, or as well as them. A block that ends before it starts runs over midnight. Blocks cannot overlap. A block never cuts a song off.
- **Shows:** a block that picks its songs from the tags in your music: a year or range of years, genres, artists, albums and a lowest rating, each with a list to include and to leave out, and no repeat of a song or artist inside a gap you set. The page says how many songs match before you save, and lists the songs with no year. A show with too few matching songs plays the station's own music and says so.

## 0.1.0 (31 December 2026)

### Added
- **A station of your own:** set it up with a name, and it makes a folder for it in the radio folder, with `jingles`, `beds` and `pips` folders for your files.
- **Choose folders and files:** a picker that works with the keyboard and reaches only the music and radio folders, for the music, jingles, beds and a pips file of your own.
- **Jingles:** one every so many songs, and not sooner than a number of minutes after the last.
- **The top of the hour:** a bed that plays up to the hour, **End on the hour** to pick the bed that fits the gap best, pips on the hour that the plug-in makes itself, and the song name or the time spoken over the bed. A song is never cut off.
- **Add to Radio:** the station plays in Radio and in Jellyfin's Live TV like any other station.
