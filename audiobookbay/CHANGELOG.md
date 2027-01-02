# Changelog

## 0.3.1 (2 January 2027)

### Fixed
- **A read that stopped early tries again sooner:** after a stop (for example three errors in a row) the next read starts once the wait is over, not three days later.

## 0.3.0 (1 January 2027)

### Added
- **Authors on each audiobook:** every audiobook has a button for each of its authors (up to four). Choose one to open that author's audiobooks in place of the list. **Back to the list** returns to where you were.
- **Only audiobooks in a series:** a tick beside **Show** that works with **Newest**, **Categories**, **Authors** and search. With it on, the category and author lists count only audiobooks in a series, and the audiobooks shown are only those in a series.

### Changed
- **The Series view is now the tick.** The books show in a grid.
- Needs Starboard with plug-in API 1.40 or later.

## 0.2.0 (29 December 2026)

### Added
- **Sci-fi comedy:** a new view on Discover lists audiobooks that are in both Sci-Fi and Humor (you can change the pair in the settings). Each read now also reads the newest pages of the Humor listing, and these audiobooks are always given a download link first. It keeps the name after "Shared by" for each audiobook. It does not read members' lists: the site's robots.txt asks automated readers not to, so it never signs in.

## 0.1.4 (20 December 2026)

### Changed
- **Clearer help:** under **Audiobooks** in **Search the sites**, Starboard asks the cache first and names its matches "AudioBookBay (cached)". How it works has not changed.

## 0.1.3 (17 December 2026)

### Changed
- Gentler on the site: the gap between two requests is now 20 to 40 seconds, not 5 to 10. A read of 150 requests takes about 75 minutes. It still makes one request at a time and still stops on a refusal, a rate limit, a busy site or a bot check.

## 0.1.2 (17 December 2026)

### Added
- **What is in the cache** now says how many audiobooks the cache holds in each category (the most common 40). These are books in your cache, not the site's totals. The Categories view on Discover already shows the same number beside each name.

## 0.1.1 (17 December 2026)

### Added
- A log of what it is doing: the last 300 lines are kept in its data folder and shown by `docker logs plugin-audiobookbay-main`, and the last 60 are at `/log`. The latest line is at the end of the card's text.

### Fixed
- When the site did not answer at all (for example the VPN was not ready), it now waits 30 minutes before trying again, not 6 hours.

## 0.1.0 (16 December 2026)

### Added
- A searchable copy of AudioBookBay's listings, read gently every 3 days through your VPN: one request at a time, 5 to 10 seconds apart, robots.txt kept to, and a stop at the first refusal, rate limit or bot check. No sign-in is needed and it keeps no account.
- A Discover page for audiobooks (newest, categories, authors, series and search), and a search source for Search the sites. Add sends a book to Reelix as an audiobook.
