# Jellystat: Updates

Jellystat 2.0.0 is the latest version. It needs Starboard with plug-in API 1.14 or later.

## Versions

| Version | Needs plug-in API | Released |
|---|---|---|
| 2.0.0 | 1.14 or later | 20 December 2026 |
| 1.1.7 | 1.14 or later | 20 December 2026 |
| 1.1.6 | 1.14 or later | 9 December 2026 |
| 1.1.5 | 1.14 or later | 26 November 2026 |
| 1.1.4 | 1.14 or later | 17 November 2026 |
| 1.1.3 | 1.14 or later | 17 November 2026 |
| 1.1.2 | 1.14 or later | 16 November 2026 |
| 1.1.1 | 1.14 or later | 15 November 2026 |
| 1.1.0 | 1.14 or later | 15 November 2026 |
| 1.0.0 | 1.13 or later | 13 November 2026 |

The catalogue offers each Starboard the newest version it can run, so an older Starboard keeps an earlier version.

## What is new in 2.0.0

Changed:

- **A new database:** Jellystat 1 is no longer developed, so this plug-in now runs the maintained Jellystat 2 with a new PostgreSQL 18 database. Jellystat accounts, settings and API keys do not come across: sign in as admin with the password on the plug-in's sign-in page.
- **Old watch history:** it comes across from the backup that 1.1.7 made, and only where it matches the Jellyfin server this plug-in is set up with. History from any other server is left out. Updating from 1.1.6 or earlier, there is no backup, so no history comes across.
- **The old database:** its folder is kept as it was, in the plug-in's folder (data/db/pgdata). Nothing is deleted. Jellystat 2 does not read it, and you can remove it yourself once you are happy with your history.
- Jellystat answers inside the container at port 8080; the address on your home network is still port 3000.

Removed:

- Restoring a pg_dump backup. Jellystat 2 restores from its own Backups page.

Update to 1.1.7 first. Its update step makes the backup, and stops the update to 2.0.0 if it cannot.

## What is new in 1.1.7

Added:

- **A backup before the move to Jellystat 2:** Jellystat 1 is no longer developed. The next update, 2.0.0, moves Jellystat to the maintained version 2 with a new database. Before that update, Starboard asks Jellystat for its own backup of your watch history and keeps a copy in the plug-in's folder.

  If the backup cannot be made, the update stops and changes nothing. Your old database folder is kept as it is. Jellystat accounts, settings and API keys do not come across.

Changed:

- The update step may now take up to 5 minutes, for a large history.

## What is new in 1.1.6

Changed:

- **Safer requests:** it refuses a request that is too large or has a bad length, and a sender that stalls cannot hold it up.

## What is new in 1.1.4

Changed:

- **Clearer words:** its messages say to enter a backup's name in 'Backup file to restore'. The Restore page says when a restore is done. The card says "Jellystat is connected to Jellyfin."
- **Logo description:** where its logo stands on its own, a screen reader says "Jellystat logo", the plug-in's name, instead of a description of the symbol.

## What is new in 1.1.3

Changed:

- **Shared helper:** its helper's shared code sends Jellyfin's key the way Jellyfin 12 asks for it. It hands the key to Jellystat as before.

## What is new in 1.1.2

Changed:

- **Lighter at rest:** its helper wakes about once a minute while nothing asks it anything, not twice a second.
- **Starts faster:** its helper's image comes with Python's modules already compiled.

## What is new in 1.1.1

Fixed:

- **Its card's example** in the Catalogue and on Edit dashboard now shows what the card says: "Jellystat has your Jellyfin."

## What is new in 1.1.0

Added:

- **A logo** in Settings, Plug-ins, in the Catalogue and on its dashboard cards.
- **Its card says how things are:** a status and when it last changed, in the grey band at the top of the card.
- **Updates safely:** an update waits for a restore that is running, or is refused until it is done.

Changed:

- Needs Starboard with plug-in API 1.14 or later. A Starboard with an older plug-in API keeps version 1.0.0.

## What is new in 1.0.0

Added:

- Jellystat and its PostgreSQL 15 database as one plug-in, outside the main install, on its own page on your home network.
- Jellyfin's address and key handed over by Starboard, and a database password made for this install.
- Restore a Jellystat backup: a pg_dump file, restored beside your figures, then swapped in.

## How an update is kept safe

- **Before the update** Starboard asks Jellystat to get ready. Jellystat starts nothing new and lets a running restore finish, for up to 60 seconds. If it is not ready, nothing changes and Starboard says why.
- **After the update,** or after a Roll back, it carries on with its work.
- Starboard waits for the new version to answer. If it does not, Starboard goes back to the version you had by itself, with your settings as they were.
- Your settings and its folder are kept.
- **Roll back** brings back the older Jellystat and your settings, but not its folder as it was. If the newer app changed its own data, that change stays. Back up its folder first if you are unsure.

## Update it

1. Go to **Settings**, then **Plug-ins**. When a newer version is known, Jellystat has an **Update** chip in **Manage**.
2. Select **Jellystat** to open its page.
3. In **Versions**, select **Update to** and the new version.
4. Read **What is new since** your version and **How the update is kept safe**, enter your Starboard password, and select **Update Jellystat**.
5. When the dialog says it is updated, select **Done**.

## Roll it back

1. On Jellystat's page, in **Versions**, select **Roll back to** and the version you had.
2. Enter your Starboard password and select **Roll back**.
3. When the dialog says it is back on that version, select **Done**.

Rolling back needs no download, and only one earlier version is kept.

## Find out more

- [Update a plug-in and roll it back, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/update-a-plugin.html)
- [Jellystat's changes, in full](../../../jellystat/starboard-plugin.json)
- [Problems](problems.md)
