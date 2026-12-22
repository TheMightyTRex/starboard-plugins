# Convert: Install

Add Convert from Starboard's **Catalogue**, where it is listed under **Jellyfin**. Starboard shows what it may do and tests it before anything is added. At the end, Convert is active but converts nothing until you turn on **Convert files**.

## Before you begin

- Starboard with plug-in API 1.24 or later.
- Films in `media/movies` or series in `media/tv`.
- Free room in your media folder for one new copy of your largest film while it is made, and for the originals the holding folder keeps.
- Your Starboard password. Adding and removing a plug-in ask for it.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Move films and series from your library into the holding folder in your media folder, and put them back (`library:holding`) | High |

What it runs:

- **main:** FFmpeg and Netflix's VMAF tool, with a small helper. It reaches only Starboard: no home network and no internet. It reads and writes your media folder, as the media folder's owner, and its own folder in Starboard's data (`data/plugins/convert`).

What it changes: a film or episode is replaced only when its new copy saves at least 20% and passes VMAF. The original moves to `media/.holding/convert`, at the same place it was. Nothing is deleted except a new copy that did not pass, which only Convert made.

Like every plug-in, it runs read only, as a user that is not root, with no extra rights.

## Memory and processor

- **main:** 512 MB of memory and 1 processor core at most, at the lowest priority.

Measured, as Starboard runs it (22 December 2026): about 14 MiB at rest. While converting it uses its whole core: a 20-second 720p test film took 76 seconds to convert to HEVC and check with VMAF, using up to 266 MiB. At that pace a two-hour 1080p film takes about 17 hours, at the lowest priority, so it can run on well past its hours. This is why it is off by default.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Jellyfin**, select **Convert**, then **Add**.
3. Read what it may do, enter your Starboard password and select **Add**.
4. On its tab, choose its settings, turn on **Convert files** and select **Save**.

## Remove it

1. On its tab, select **Remove**.
2. Enter your Starboard password and select **Remove**.

Converted files stay as they are. The originals stay in `media/.holding/convert` until you move or delete them.

## Find out more

- [Settings](settings.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
