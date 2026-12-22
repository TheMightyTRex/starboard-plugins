# Navidrome: Settings

From version 1.2.0, Navidrome has three settings in Starboard. Everything else is set in the app itself, on its own page.

- **Scan the music folder**: only when files change (the default), every hour, every 6 hours or once a day. Navidrome
  notices new files as they arrive either way; a timed scan also finds what it missed.
- **Let people download music**: on by default.
- **Let people share links to music**: off by default. A shared link plays for anyone who has it.

Starboard gives these to Navidrome when it starts, so a change takes effect after you turn Navidrome off and on again.

Navidrome has no buttons on its tab. A **Scan now** button would need Starboard to keep Navidrome's admin password,
because Navidrome has no API key, so it is left out. Its tab shows its state, its versions, **Its web page** with
**Open Navidrome**, and what it may do.

## Things to note

- Navidrome reads `music` in your media folder, read only, so it never changes or deletes a file.
- Its accounts and settings are kept in its own folder, `data/plugins/navidrome`.
- Starboard chooses its port, 4533 when it is free, and shows it in **Its web page**.
- Jellyfin also plays music. Navidrome is for Subsonic apps on phones and in the car.
- Everything it keeps stays when you update or turn it off, and when you remove it, it stays in its folder.

## Find out more

- [Install](install.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
