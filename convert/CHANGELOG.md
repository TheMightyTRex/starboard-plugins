# Changelog

## 0.2.0 (22 December 2026)

### Added
- Processor cores: it may use 2, 3 or 4 cores, so a film converts in a few hours instead of most of a day. Needs Starboard with plug-in API 1.35.
- 4K files: off by default. On, files larger than 1080p are converted too.

## 0.1.0 (22 December 2026)

### Added
- Converts films and series to HEVC or AV1 in the hours you choose, one file at a time, at the lowest priority. Off until you turn on Convert files.
- Keeps a new file only when it saves at least 20% and passes a VMAF check against the original. Originals move to the holding folder, never deleted, with Put back.
