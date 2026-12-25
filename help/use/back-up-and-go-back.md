[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Back up and go back

The first time the new version starts, it copies your station file and every schedule grid to a backup folder. Only then does it bring your settings up to date. Nothing is ever deleted by the plug-in.

## When would you use it

- You updated the plug-in and want to know your old settings are safe.
- You want to go back to an earlier version of the plug-in.

## What is copied

- The backup is in the `backups` folder in the plug-in's data, in a folder named `schema1` and the date and time.
- The new file keeps every old setting, so the previous version of the plug-in can still read it.
- A damaged station file is not touched. A copy of it is kept and the plug-in says so.
- Stopping half way is safe. The next start finishes with the same backup.

![Station settings, where the moved settings now live, with the Station settings area at the top and the page heading outlined](../images/tv-station/back-up-and-go-back-1.png)

## Go back

Going back puts the backup in place and keeps what it replaced in a second folder, so nothing is lost either way. The plug-in then leaves your settings alone until you ask it to bring them up to date again.

The way back is **Roll back** in Starboard, on the plug-in's page in **Settings**, then **Plug-ins**. It puts back the earlier version of the plug-in and its settings. Your channels, files and packs stay as they are.

![The studio home after the move, with the Networks and channels heading outlined, and the list of channels](../images/tv-station/back-up-and-go-back-2.png)

## Check it

Open the `backups` folder. It holds the folder with the date and time, and a note of the last thing that happened.

![A channel's Line-up and timing page, read from the updated file, with the Order and Programmes start settings outlined](../images/tv-station/back-up-and-go-back-3.png)
