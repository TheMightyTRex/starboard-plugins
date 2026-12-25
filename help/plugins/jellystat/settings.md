# Jellystat: Settings

Jellystat's settings are on its page in Settings: go to **Settings**, then **Watch and listen**, then **Jellystat**. Starboard draws them and keeps them; secrets are never shown again once saved.

## Restore a Jellystat backup

| Setting | What it does | Default |
|---|---|---|
| **Backup file to restore** | Only if you have one: the name of a pg_dump file you put in the restore folder, such as jfstat.pgdump. Enter the file's name only, not a path. | Empty |

## Settings

| Setting | What it does | Default |
|---|---|---|
| **Restore a Jellystat backup** | A page of its own: where to put a backup, the files in the restore folder with their size and when they were added, and how the last restore went. You can read it, but not change it. | None |

## Buttons

These are on Jellystat's page.

- **Restore the backup** restores the file named in **Backup file to restore**, after you confirm. Jellystat's figures are replaced by the backup's, and your current figures are kept in a database beside it, never deleted. The **Restore a Jellystat backup** page says when it is done.

## Things to note

- Everything else is set in Jellystat itself: open it from its page with **Open**. Its own account and password are kept by Jellystat, not Starboard.
- Starboard gives Jellystat your Jellyfin's address and key once, the first time it starts with an empty database, so you never enter them.
- The backup must be a PostgreSQL backup made with `pg_dump -Fc`, in `data/plugins/jellystat/data/main/restore` in Starboard's data folder. Jellystat's own JSON backups are restored in Jellystat itself.
- A restore goes into a new database first. Only when that worked is it swapped in. If it fails, nothing is changed.
- Settings are kept when you update or turn it off, and when you remove it they stay in its folder, with its database.

## Find out more

- [Install](install.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
