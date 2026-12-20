# Jellystat: Problems

Find what is wrong with Jellystat, then follow the numbered answer.

```flow
title: Find your answer
start: Jellystat is not working as it should
q: What does its page say?
  Failed or Not answering -> 1
  Needs an update -> 2
  Active, but the card is wrong -> q2
q2: What does the card say?
  No Jellyfin key -> 3
  Jellystat is not answering yet -> 4
  Not set up yet -> 5
  My old history is missing -> 6
1: Start it again #start-it-again
2: Update it or update Starboard #update-it-or-update-starboard
3: Add Jellyfin to Starboard #add-jellyfin-to-starboard
4: Wait for Jellystat to start #wait-for-jellystat-to-start
5: Check Jellyfin is running #check-jellyfin-is-running
6: Bring in your old history #bring-in-your-old-history
```

## Start it again

1. On Jellystat's page, read the message under its state: it says why it stopped.
2. Select **Try again**.
3. If it stopped soon after an update, select **Roll back to** and the version you had. Read [Updates](updates.md).
4. Still failing: go to **System**, then **Logs**, and find its name.

If the card says **No answer from** and its name, it did not answer in 3 seconds. Check that it is **Active** on its page, then wait a minute.

## Update it or update Starboard

Your Starboard's plug-in API is outside what this version of Jellystat works with, so Starboard stopped it.

1. Select **Check for an update** on its page.
2. If there is none, update Starboard. Read [Update Starboard](https://themightytrex.github.io/starboard/help/topics/update-starboard.html).

## Add Jellyfin to Starboard

The card says "Starboard has no Jellyfin key to give yet: add Jellyfin in Settings, Apps."

1. Go to **Settings**, then **Apps**.
2. Add Jellyfin, with its address and API key.
3. Wait up to 2 minutes: it gives Jellystat the address and key by itself.

## Wait for Jellystat to start

The card says "Jellystat is not answering yet". Jellystat and its database take a while to start.

1. Wait a few minutes. It asks again every 2 minutes.
2. If it still says so, on Jellystat's page select **Turn off**, then **Turn on**.
3. Still not answering: go to **System**, then **Logs**, and find its name.

## Check Jellyfin is running

The card says "Jellystat did not accept Jellyfin's address and key". Jellystat checks them against Jellyfin before saving them.

1. Check Jellyfin is running and its address in **Settings**, then **Apps**, is right.
2. Wait up to 2 minutes: it tries again by itself.

## Bring in your old history

1. On Jellystat's page, open **Sign in and old watch history**. **Your old watch history** says what happened.
2. "Started bringing in": Jellystat is restoring it. Open Jellystat, **Settings**, **Tasks**, and wait for the restore to end. It runs after the first sync, which takes a while on a large library.
3. "No backup of the old Jellystat was found": the update from version 1 needs version 1.1.7 first, which makes the backup. Select **Roll back to** and 1.1.7 or 1.1.6, update to 1.1.7, then update again. Or, if you have a backup from the old Jellystat, add the file in Jellystat, **Settings**, **Backups**.
4. Your old database folder is kept as it was, so nothing is lost.

## Report a problem

If none of these helps, tell its maker, with what its page and the card say: [the plug-ins' issues on GitHub](https://github.com/TheMightyTRex/starboard-plugins/issues).

## Find out more

- [Settings](settings.md)
- [Updates](updates.md)
- [If a plug-in will not add, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/add-a-plugin.html#if-it-does-not-work)
