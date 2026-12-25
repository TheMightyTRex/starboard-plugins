# Lingarr: Updates

Lingarr 0.1.0 is the latest version. It needs Starboard with plug-in API 1.21 or later.

## Versions

| Version | Needs plug-in API | Released |
|---|---|---|
| 0.1.0 | 1.21 or later | 22 December 2026 |

The catalogue offers each Starboard the newest version it can run.

## What is new in 0.1.0

Added:

- Lingarr as a plug-in, with a LibreTranslate engine on this server. It translates English subtitles of the films and series Reelix has into the language you choose. No subtitle text leaves your server.

## How an update is kept safe

- Lingarr has no step before an update: Starboard stops it, installs the new version and starts it again. A translation that was running starts again after the update.
- Starboard waits for its helper to answer its health check. If it does not, Starboard goes back to the version you had by itself.
- Your settings, its folder, the language the engine fetched and the translated subtitles are kept.
- **Roll back** brings back the older Lingarr and your settings. It does not bring back its folder as it was. If the newer app changed its own data, that stays.

## Update it

1. Go to **Settings**, then **Plug-ins**. When a newer version is known, Lingarr has an **Update** chip in **Manage**.
2. Select **Lingarr** to open its page.
3. In **Versions**, select **Update to** and the new version.
4. Read **What is new since** your version and **How the update is kept safe**, enter your Starboard password, and select **Update Lingarr**.
5. When the dialog says it is updated, select **Done**.

## Roll it back

1. On Lingarr's page, in **Versions**, select **Roll back to** and the version you had.
2. Enter your Starboard password and select **Roll back**.
3. When the dialog says it is back on that version, select **Done**.

Rolling back needs no download, and only one earlier version is kept.

## Find out more

- [Update a plug-in and roll it back, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/update-a-plugin.html)
- [Lingarr's changes, in full](../../../lingarr/starboard-plugin.json)
- [Problems](problems.md)
