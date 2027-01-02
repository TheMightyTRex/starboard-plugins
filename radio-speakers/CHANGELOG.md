# Changelog

## 0.2.0 (2 January 2027)

### Added
- **Set-up wizard:** finds Radio and your own address, tells Radio where the speakers are, and can set Radio up first if it never was. Run it again any time. Needs Starboard 1.42.

## 0.1.2 (1 January 2027)

### Changed
- **Needs Radio, said properly:** the manifest now lists Radio in `needs_plugins` (plug-in API 1.41) instead of `needs`, so Starboard installs Radio first, shows it before you install, and will not remove Radio while this plug-in needs it.

## 0.1.1 (31 December 2026)

### Changed
- **Design system styles (DASH-1004):** Shared design system styles refreshed (the boards, search and reflow fixes of DASH-1004); nothing you use changes on screen except long words and large text wrapping.

## 0.1.0 (31 December 2026)

### Added
- **Play a station on a speaker:** choose a station from Radio and a speaker, then Play, Stop and set the volume. Works with a Chromecast or other Google Cast speaker, a Sonos and other DLNA speakers.
- **Add a speaker by its IP address:** an address outside your home network is refused. A plug-in cannot listen for speakers on your network, so there is no search.
- **AirPlay and rooms that play in step:** a link to Music Assistant, which does them.
