# Soulseek: Updates

Soulseek 0.1.0 is the latest version. It needs Starboard with plug-in API 1.15 or later.

## Versions

| Version | Needs plug-in API | Released |
|---|---|---|
| 0.1.0 | 1.15 or later | 15 December 2026 |

## What is new in 0.1.0

Added:

- **Soulseek as a plug-in,** through slskd 0.26.2 inside your VPN, with your own Soulseek account, sharing off, and downloads in `media/music/slskd`.

## How an update is kept safe

- **Before the update** Starboard asks Soulseek to get ready: it starts nothing new and lets anything running finish, for up to 60 seconds. If it is not ready, nothing changes and Starboard says why.
- **After the update,** or after a Roll back, it carries on with its work.
- Starboard waits for the new version to answer. If it does not, Starboard goes back to the version you had by itself, with your settings as they were.
- Your settings, slskd's settings and the queue, and your downloads are kept.

## Update it

1. Go to **Settings**, then **Plug-ins**. When a newer version is known, Soulseek has an **Update** chip in **Manage**.
2. Select **Soulseek** to open its page.
3. In **Versions**, select **Update to** and the new version.
4. Read **What is new since** your version and **How the update is kept safe**, enter your Starboard password, and select **Update Soulseek**.
5. When the dialog says it is updated, select **Done**.

## Find out more

- [Settings](settings.md)
- [Problems](problems.md)
