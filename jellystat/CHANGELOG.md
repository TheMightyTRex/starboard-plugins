# Changelog

## 2.0.0 (20 December 2026)

### Changed
- **A new database:** Jellystat 1 is no longer developed, so this plug-in now runs the maintained Jellystat 2 with a new PostgreSQL 18 database. Jellystat accounts, settings and API keys do not come across: sign in as admin with the password on the plug-in's sign-in page.
- **Old watch history:** it comes across from the backup that 1.1.7 made, and only where it matches the Jellyfin server this plug-in is set up with. History from any other server is left out. Updating from 1.1.6 or earlier, there is no backup, so no history comes across.
- **The old database:** its folder is kept as it was, in the plug-in's folder (data/db/pgdata). Nothing is deleted. Jellystat 2 does not read it, and you can remove it yourself once you are happy with your history.
- Jellystat answers inside the container at port 8080; the address on your home network is still port 3000.

### Removed
- Restoring a pg_dump backup. Jellystat 2 restores from its own Backups page.

## 1.1.7 (20 December 2026)

### Added
- **A backup before the move to Jellystat 2:** Jellystat 1 is no longer developed. The next update, 2.0.0, moves Jellystat to the maintained version 2 with a new database. Before that update, Starboard asks Jellystat for its own backup of your watch history and keeps a copy in the plug-in's folder. If the backup cannot be made, the update stops and changes nothing.

### Changed
- The update step may now take up to 5 minutes, for a large history.

## 1.1.6 (9 December 2026)

### Changed
- **Safer requests:** it refuses a request that is too large or has a bad length, and a sender that stalls cannot hold it up.

## 1.1.5 (26 November 2026)

### Changed
- Plainer wording in the text and help pages. How it works has not changed.

## 1.1.4 (17 November 2026)

### Changed
- **Clearer words:** its messages say to enter a backup's name in 'Backup file to restore', the Restore page says when a restore is done, and the card says "Jellystat is connected to Jellyfin."
- **Logo description:** where its logo stands on its own, a screen reader says "Jellystat logo", the plug-in's name, instead of a description of the symbol.

## 1.1.3 (17 November 2026)

### Changed
- **Shared helper:** its helper's shared code sends Jellyfin's key the way Jellyfin 12 asks for it. It hands the key to Jellystat as before.

## 1.1.2 (16 November 2026)

### Changed
- **Lighter at rest:** its helper wakes about once a minute while nothing asks it anything, not twice a second.
- **Starts faster:** its helper's image comes with Python's modules already compiled.

## 1.1.1 (15 November 2026)

### Fixed
- **Its card's example** in the Catalogue and on Edit dashboard now shows what the card really says: "Jellystat has your Jellyfin."

## 1.1.0 (15 November 2026)

### Added
- **A logo** in Settings, Plug-ins, in the Catalogue and on its dashboard cards.
- **Its card says how things are:** a status and when it last changed, in the grey band at the top of the card.
- **Updates safely:** an update waits for a restore that is running, or is refused until it is done.

### Changed
- Needs Starboard with plug-in API 1.14 or later. A Starboard with an older plug-in API keeps version 1.0.0.

## 1.0.0 (13 November 2026)

### Added
- Jellystat and its PostgreSQL 15 database as one plug-in, outside the main install, on its own page on your home network.
- Jellyfin's address and key handed over by Starboard, and a database password made for this install.
- Restore a Jellystat backup: a pg_dump file, restored beside your figures and then swapped in.
