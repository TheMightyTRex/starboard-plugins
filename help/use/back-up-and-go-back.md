[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Back up and go back

The first time the new version starts, it copies your station file and every schedule grid to a backup folder, and only then brings your settings up to date. Nothing is ever deleted by the plug-in.

## When would you use it

- You updated the plug-in and want to know your old settings are safe.
- You want to go back to how things were before the studio.

## What is copied

- The backup is in the `backups` folder in the plug-in's data, in a folder named `schema1` and the date and time.
- The new file keeps every old setting, so the previous version of the plug-in can still read it.
- A damaged station file is not touched. A copy of it is kept and the plug-in says so.
- Stopping half way is safe. The next start finishes with the same backup.

<!-- picture owed: back-up-and-go-back-1.png: Station settings, where the moved settings now live -->

## Go back

Going back puts the backup in place and keeps what it replaced in a second folder, so nothing is lost either way. The plug-in then leaves your settings alone until you ask it to bring them up to date again.

In the studio, open **Station settings** and find **Go back to the older settings**. Select the button. The studio asks first: going back stops the studio working until you use the new settings again. Select **Go back** to confirm, or **Stay with the new settings** to leave things as they are. When it is done, **Use the new settings again** brings the settings up to date once more.

<!-- picture owed: back-up-and-go-back-2.png: The studio home after the move -->

## Check it

Open the `backups` folder. It holds the folder with the date and time, and a note of the last thing that happened.

<!-- picture owed: back-up-and-go-back-3.png: A channel's line-up, read from the updated file -->
