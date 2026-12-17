# Changelog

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
