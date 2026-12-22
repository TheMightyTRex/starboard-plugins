# Changelog

## 1.2.0 (22 December 2026)

### Added
- **Pause Tdarr** and **Resume Tdarr** on its tab in Starboard. Pause stops it starting new work; what is running finishes. Starboard makes a key for Tdarr when it starts and keeps it, so the plug-in never holds it.

### Changed
- Needs Starboard with plug-in API 1.34 or later. A Starboard with an older plug-in API keeps version 1.1.3.

## 1.1.3 (20 December 2026)

### Changed
- **Clearer words:** its install steps and help now say **Turn on** and **Turn off**, the words Starboard uses. How it works has not changed.
- **Correct steps:** adding it from elsewhere names **Catalogue** and **The plug-in's manifest address**, and removing Tdarr from the main install goes through **Settings**, **Apps**, **Install apps**.

## 1.1.2 (26 November 2026)

### Changed
- Plainer wording in the text and help pages. How it works has not changed.

## 1.1.1 (17 November 2026)

### Changed
- **Logo description:** where its logo stands on its own, a screen reader says "Tdarr logo", the plug-in's name, instead of a description of the symbol.

## 1.1.0 (15 November 2026)

### Added
- **A logo** in Settings, Plug-ins and in the Catalogue.

### Changed
- Needs Starboard with plug-in API 1.14 or later. A Starboard with an older plug-in API keeps version 1.0.2.

## 1.0.2 (13 November 2026)

### Changed
- Files are converted in a tdarr-cache folder on your media drives, not on the system disk, so working copies of large films cannot fill it. Starboard points its Films and Series libraries there.

## 1.0.1 (13 November 2026)

### Fixed
- The worker can download Tdarr's plug-ins: it has a folder it may write to.

## 1.0.0 (13 November 2026)

### Added
- Tdarr as a plug-in, outside the main install, on its own page on your home network.
