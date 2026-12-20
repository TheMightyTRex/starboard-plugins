# Jellystat: Settings

Jellystat's settings are on its page in Settings: go to **Settings**, then **Watch and listen**, then **Jellystat**. Starboard draws them and keeps them; secrets are never shown again once saved.

## Settings

| Setting | What it does | Default |
|---|---|---|
| **Sign in and old watch history** | A page of its own: the account Starboard made for Jellystat (admin, and its password), and what happened to your old watch history. You can read it, but not change it. | None |

## Things to note

- Jellystat is the maintained version 2, with a new PostgreSQL 18 database. Everything else is set in Jellystat itself: open it from its page with **Open**.
- Starboard gives Jellystat your Jellyfin's address and key once, the first time it starts with an empty database, and makes its first account. Sign in as admin with the password on the **Sign in and old watch history** page, then change it in Jellystat, Settings.
- Your old watch history comes from the backup that version 1.1.7 made of the old Jellystat. Jellystat accounts, settings and API keys do not come across.
- Your old database folder is kept as it was (`data/plugins/jellystat/data/db/pgdata`). Nothing is deleted. The backup is kept too.
- Settings are kept when you update or turn it off, and when you remove it they stay in its folder, with its database.

## Find out more

- [Install](install.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
