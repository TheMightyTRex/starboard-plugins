# Changelog

## 0.6.0 (2 January 2027)

### Added
- **Saved station directory:** search reads a small on-disk copy, fast and offline. Read once a week or on demand, it keeps the last good copy if a read fails. Choose several languages, countries and genres (English, United Kingdom and United States at first).
- **Favourites:** a Favourite button on every station, and a list you can reorder, remove from and play.
- **Last 10 stations:** the last ten different stations played, newest first, with **Clear the list**.

### Changed
- **The player page** follows the design system in full: its buttons, fields, rows, chips, empty states and sortable list.

## 0.5.1 (31 December 2026)

### Changed
- **Design system styles (DASH-1004):** Shared design system styles refreshed (the boards, search and reflow fixes of DASH-1004); nothing you use changes on screen except long words and large text wrapping.

## 0.5.0 (31 December 2026)

### Added
- **Link to Radio speakers:** a setting for the address of the Radio speakers plug-in. The player then links to it, to play a station on a Chromecast, a Sonos or another DLNA speaker.

## 0.4.0 (30 December 2026)

### Added
- **Listen page:** every station on one page at `/listen`, with a **Cast to a speaker** button for a Chromecast or other cast speaker. Casting needs the page to open at an `https://` address, and Google Chrome or Microsoft Edge.
- **Allow casting:** a setting, on by default. Off, there is no Cast button and nothing is loaded from Google. Google's Cast script is never loaded until someone selects the button.

## 0.3.0 (30 December 2026)

### Added
- **Jellyfin Live TV:** your stations as radio channels. Add this plug-in's `/livetv.m3u` as an M3U tuner in Jellyfin.

## 0.2.0 (30 December 2026)

### Added
- **Lists for other players:** download your stations as M3U or PLS, or import a file. The lists name this plug-in's own addresses, so they play over https:// and on a Chromecast.
- **Subsonic internet radio:** a Subsonic phone app that uses this plug-in's address as its server lists and plays your stations. No password is asked for.

## 0.1.0 (30 December 2026)

### Added
- **Find stations:** search Radio Browser, the community directory, by name, country or tag.
- **Your list:** add a station by its address, put it in a group and remove it.
- **A player page** for a phone or computer, with the lock screen and media keys, and the song title when a station sends one.
- **Plain http:// stations play** inside an https:// page, and a Chromecast gets an https:// address, because every station plays through this plug-in's own address.
