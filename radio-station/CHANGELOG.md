# Changelog

## 0.2.0 (31 December 2026)

### Added
- **Time blocks:** a day or days and a start and end time, such as a 90s hour on Friday from 20:00 to 21:00, with up to 5 jingles of their own and a bed of their own. Block jingles play instead of the station's jingles, or as well as them. A block that ends before it starts runs over midnight. Blocks cannot overlap. A block never cuts a song off.
- **Shows:** a block that picks its songs from the tags in your music: a year or range of years, genres, artists, albums and a lowest rating, each with a list to include and to leave out, and no repeat of a song or artist inside a gap you set. The page says how many songs match before you save, and lists the songs with no year. A show with too few matching songs plays the station's own music and says so.

## 0.1.0 (31 December 2026)

### Added
- **A station of your own:** set it up with a name, and it makes a folder for it in the radio folder, with `jingles`, `beds`, `pips` and `toh` folders for your files.
- **Choose folders and files:** a picker that works with the keyboard and reaches only the music and radio folders, for the music, jingles, beds and a pips file of your own.
- **Jingles:** one every so many songs, and not sooner than a number of minutes after the last.
- **The top of the hour:** a bed that plays up to the hour, **End on the hour** to pick the bed that fits the gap best, pips on the hour that the plug-in makes itself, and the song name or the time spoken over the bed. A song is never cut off.
- **Add to Radio:** the station plays in Radio and in Jellyfin's Live TV like any other station.
