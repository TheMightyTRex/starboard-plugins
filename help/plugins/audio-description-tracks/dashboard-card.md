# Audio description tracks: Dashboard card

Audio description tracks adds 1 card you can put on your dashboard. Each starts with a band: Audio description tracks' logo and name and a status in words. A footer says when it last changed.

## Description tracks to check

Shows how many added tracks are waiting for you to say whether they play in step. Under it, how many other files need checking, such as one with no match or lengths that differ, or "Nothing else waiting".

- **How often it updates:** once an hour while the dashboard is open. Nothing is asked while the browser tab is hidden.
- **When it last changed:** the time in the band is when it last checked the folder, or when a track last changed, whichever is later.
- **Example:** 2 to check, Nothing else waiting

## What the status says

| Status | Means |
|---|---|
| **OK** | Nothing is waiting for you. Every file in the folder is confirmed, already described or already added. |
| **Working** | Shown as **Adding tracks**. It is checking the folder and checking new files now. |
| **Idle** | Jellyfin's own Audio description plug-in is installed and adds the tracks, so this one adds nothing. |
| **Warning** | Files need you. The band says "To check": added tracks to play and confirm, and files it could not add, such as **Lengths differ**, **No match** or **Choose the title**. |

For each file and what to do, open **Description tracks to add** on its page. Read [Settings](settings.md).

## Add it to your dashboard

1. Select **Edit dashboard**.
2. In **Add a card**, choose the card. Its name ends with (Audio description tracks), such as **Description tracks to check (Audio description tracks)**.
3. Select **Save**.

Audio description tracks must be added and active first. Read [Install](install.md).

## Find out more

- [Use and change the dashboard, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/use-the-dashboard.html)
- [Settings](settings.md)
- [Problems](problems.md)
