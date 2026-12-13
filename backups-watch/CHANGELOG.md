# Changelog

## 0.1.2 (9 December 2026)

### Changed
- Safer requests: it refuses a request that is too large or has a bad length, and a sender that stalls cannot hold it up. Its base image is pinned to an exact version. How it works has not changed.

## 0.1.1 (26 November 2026)

### Changed
- Plainer wording in the text and help pages. How it works has not changed.

## 0.1.0 (22 November 2026)

### Added
- One card for your backups: the last run, the size and the failures of each Backrest plan or Kopia source.
- Alerts: once when a backup is overdue or its last run failed, and once when it is fine again, through Starboard.
- You choose the tool, its address and password, and how many hours count as overdue.
- Light: it wakes once an hour, asks the tool once and rests; its cards read what it kept.
