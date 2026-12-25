# Real update test plan: the TV channel plug-in keeps its settings through the first update (DASH-699)

The risk: phase 1 moved 26 settings out of the manifest into the plug-in's station file. Starboard might drop a removed setting's stored value before the plug-in's first start. Then the first network would start from defaults, not from what the person chose.

Finding (Starboard main, 0.42.0): it does not. `plugin_life.update` reads `settings.json` and applies only the new manifest's declared `migrations` (`remove` and `rename`). It adds defaults for new keys and writes the same file back. A key
the manifest no longer lists stays. This plug-in's manifest declares no migration that removes a moved key (a test guards that).

## Automatic rehearsal (no server touched)

    python3 tools/tv_update_check.py --starboard ~/src/starboard

It runs Starboard's own update code on a throw-away data folder, from the manifest on `origin/main` to this tree's. Then it runs the plug-in's first-start migration on the result and checks the values reached the first network. It also checks that
`previous/settings.json` is the old file (so Roll back puts the old values back).

## By hand on a test Starboard (after the release, or with the dev image)

1. On a copy or test install of Starboard, with the old plug-in version running, change several of the 26 moved settings (Settings, Plug-ins, TV channel). Change Corner, Size, Opacity, Clock, Coming-up trailers kept, Replace after, and switch Leave out 3D films off.
2. Note `data/plugins/tv-station/settings.json` and `/run/starboard/settings.json`: `cp` both to a safe folder.
3. Update the plug-in to the new version (Settings, Plug-ins, Update). Do not open the studio yet.
4. Compare `settings.json` with the copy: every key must still be there with the same value (`diff`).
5. Open the studio. Station settings must show each changed setting as "Network setting" with the value from step 1. Every channel without its own choice must show "Station default" with that value.
6. Check `backups/schema1-*/station.json` and `starboard-settings.json` exist in the plug-in's data folder.
7. Roll back in Starboard: the old version must start with its own values (they are in `previous/settings.json`).
8. Restoring a full Starboard backup made on the old version onto the new version drops the moved keys. Starboard ignores settings the manifest no longer has when it restores. Do this only after the first start has made the backup, and say it in the release notes.

If step 4 ever shows a lost key, Starboard changed. Read the old values from the newest `previous/settings.json` or from `backups/schema1-*/starboard-settings.json`. (The plug-in already copies the moved values there before it changes anything).
