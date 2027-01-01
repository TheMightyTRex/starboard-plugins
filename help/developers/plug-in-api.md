[Help centre](../README.md) · Developers · reference
<!-- help: dev / build -->
<!-- plugin-api: 1.41 -->

# Plug-in API for the collection

Most plug-ins in the collection use plug-in API 1.14, in Starboard 0.18.0 or later. Some use a newer one, up to 1.41
(each plug-in's Install page says which). Starboard 0.46.3 has plug-in API 1.29; Starboard 1.1.0 has 1.41.

This page sums up what each plug-in API version since 1.14 added and how the plug-ins here use them.
Starboard's help has the full references.

## When would you use it

- You want to change a plug-in here, or add one, and need to know what it must do.
- You are bringing a plug-in of your own up to a newer plug-in API.

## What plug-in API 1.41 added

- `needs_plugins` may carry a version range after the id, such as `radio >=0.3.0`. A bare id works as before. Starboard installs the plug-ins a plug-in needs first, checks an update keeps every need true, and will not remove a plug-in that another needs.

  Radio speakers and Create your own radio station use it to need Radio. Added 31 December 2026.

## What plug-in API 1.40 added

- `discover.toggles`: up to three ticks on a plug-in's Discover page, each drawn beside **Show** and sent with every request, so a tick works with each view and with search.
- `links` on a Discover item, up to four: a quiet button that opens a view or a search.

  AudioBookBay 0.3.0 uses both, for **Only audiobooks in a series** and the author buttons. Added 28 December 2026.

## What plug-in API 1.39 added

- `settings_group`: the Settings group a plug-in's settings show in, so Starboard lists the plug-in there, on the Settings home and in its search. Added 25 December 2026.

## What plug-in API 1.38 added

- `jellyfin-operations-more`: with `jellyfin:refresh` a plug-in tells Jellyfin a file or folder changed and refreshes the Live TV guide. With `jellyfin:read` it lists Live TV's lists and guides and a library's items. Live TV moves off `jellyfin:key` to these. Added 24 December 2026.

## What plug-in API 1.37 added

- `download-operations` and the permission `downloads:control`: a plug-in pauses, resumes and rechecks downloads in qBittorrent, SABnzbd and NZBGet through Starboard, which never hands over the apps' keys.
- `jellyfin:manage` also lists and changes a library's options and one setting of a Jellyfin plug-in, after a person reviews the change. Added 24 December 2026.

## What plug-in API 1.36 added

- `own-app-password`: an own app with no API key, such as Navidrome, signs in with an admin's user name and password. The password is a secret setting on the shared settings form, saved with Starboard's password and kept encrypted. Starboard sends a salted Subsonic token, never the password.

  Navidrome 1.3.0 uses it for **Scan now** (`navidrome.library.scan`). Added 22 December 2026.

## What plug-in API 1.35 added

- `more-resources` and the permission `resources:more`: a plug-in without its own page may ask for the app ceiling of 2048 MB and 4 processor cores. Convert 0.2.0 uses it. Added 22 December 2026.

## What plug-in API 1.34 added

- `own-app-operations` and the permission `app:own`: an app plug-in's buttons can run named operations in its own app, such as a Kavita scan. Starboard reads the app's key itself and never hands it to the plug-in. An action names an `operation` and its `args` instead of a `path`.

  Kavita, Seerr, Maintainerr, Tdarr and Wizarr use it. Read [Operations in its own app](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html#operations-in-its-own-app-api-134).
- `{setting:<key>}` in a container's `env`, for a choice, number, switch or time setting. Navidrome uses it. Added 22 December 2026.

## What plug-in API 1.33 added

- `app-operations`: named operations in Jellyfin or Reelix, run by Starboard with the key it keeps. A plug-in with `starboard_api` from 1.33 cannot ask for `jellyfin:key` or `reelix:key`. Added 22 December 2026.

## What plug-in API 1.32 added

- `settings-schema`: settings on Starboard's shared settings form. `task-progress`: a button marked `task` reports its steps and progress. Line speed uses both. Added 21 December 2026.

## What plug-in API 1.29 added

- `discover`: a Discover page of the plug-in's own, drawn by Starboard from the plug-in's answers. It has views (rows of covers, or lists such as categories), search and covers from up to eight named hosts. Starboard sends Add to Reelix as a raw grab, so the plug-in never has Reelix's key.

  AudioBookBay (cached) uses it. Read [A Discover page](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html#a-discover-page-discover).

## What plug-in API 1.28 added

- `media_types`: up to four kinds of media a plug-in adds to Starboard's list (an id, a label, a plural name, an icon and its capabilities). Starboard lists them at `GET /api/media-types` and `GET /api/v1/media-types`. The six core types cannot be replaced, and an unknown type is drawn with a generic icon. Added 16 December 2026.

## What plug-in API 1.27 added

- `media-server`: a plug-in with its own container can be Starboard's media server. It answers the media server contract over HTTP at `/media-server/`. Jellyfin, Emby and Plex stay built in. Added 13 December 2026.

## What plug-in API 1.26 added

- The one shared wizard, a sentence with selects and media cards whose preview plays only when pressed. Also rows shown by Show more settings, a preview pane, and the desktop notice on a plug-in page. A plug-in names these in its answers, and Starboard says which it can draw in `X-Starboard-Can`. Added 28 November 2026, with the TV channel settings redesign.

## What plug-in API 1.25 added

- `fetch`: a manifest list of up to 12 named sites and `POST /api/v1/plugin/fetch`. The plug-in keeps a network with no way out, and Starboard fetches from those sites only. It refuses home network addresses and redirects to other sites, limits size and time, and runs one fetch at a time.

  The plug-in's page lists each fetch under What it fetched. Online sources uses it. Read [Fetching from named sites](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html#fetching-from-named-sites-api-125).
- `handoff:send` and `handoff:receive`: one shared folder for one kind of thing, such as `tv-pack`. One plug-in puts files in it and another uses them. Read [Handing files to another plug-in](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html#handing-files-to-another-plug-in-api-125).

## What plug-in API 1.24 added

- `power:hold` and `POST /api/v1/plugin/hold`: a plug-in may ask Starboard to hold its heavy automatic jobs, scheduled backups and downloads, such as on battery power. The hold ends by itself after 10 minutes unless the plug-in asks again, and what was held starts afterwards. UPS and power 0.2.0 uses it. Read [Holding heavy jobs](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html#holding-heavy-jobs-api-124).
- The `time` setting type: one time of day, such as `22:00`, in a time box.

## What plug-in API 1.22 added

- `starboard_tested` and `capabilities`: a plug-in names the newest plug-in API it was tested with, and the optional parts of Starboard it needs or uses. No plug-in here uses them yet.

## What plug-in API 1.21 added

- `needs_plugins` and `switch`: a plug-in may list the plug-ins it needs, and name its own main switch. Turning off a plug-in, or saving its switch as inactive, asks first when other active plug-ins need it. It names them in plain words, and turns them off too on a yes.

  Single sign-on 0.1.0 uses `switch`. Read the [manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html#plug-ins-that-need-another-plug-in-needs_plugins-and-switch).

## What plug-in API 1.20 added

- `first_sign_in`: Starboard makes a password for an app plug-in, and the app sets it before it first starts. The plug-in's page shows it once, after the Starboard password. Calibre-Web 1.2.0 uses it, so it does not start with the default sign-in everyone knows. A plug-in that needs it names `>=1.20` in `starboard_api`, so an older Starboard is offered the earlier version.

## What plug-in API 1.17 added

Plug-in API 1.17 comes with the Starboard release after 0.24. Nothing was taken away: a plug-in made for 1.16 works as before.

| Part | What it is | Used here by |
|---|---|---|
| The `sparkline` card | `{"series": [{"title", "points", "unit", "detail"}], "note"}`: up to 8 series of up to 96 numbers (`null` for a gap). Starboard draws a small line for each, hidden from screen readers, and writes the latest, lowest and highest in words | Uptime and status's **Response times** |
| `alerts:send` and `POST /api/v1/plugin/alerts` | A plug-in raises and clears alerts with its own key: `{"key", "state": "raised" or "cleared", "title", "message", "level"}`. Each key is sent once until it is cleared, through the same channel, events and log as Starboard's own, at most 30 new ones an hour. The permission is low risk | Uptime and status |

## What plug-in API 1.16 added

Plug-in API 1.16 comes with Starboard 0.23.0. Nothing was taken away: a plug-in made for 1.15 works as before.

| Part | What it is | Used here by |
|---|---|---|
| The `disk.changed` event, with `system:read` | Sent when Starboard's disk pool helper finishes a job, however it was asked for: `action` (`add`, `remove` or `balance`), `state`, `disk`, `erased` (the disks it erased) and `result` | Notifications 1.2.0 |
| `STARBOARD_HOME_ADDRESS` | For a container with `publish` on the `lan` network: its own address on the home network, such as `http://192.0.2.20:8790` | Create your own TV channel 0.1.1 |
| Plain text boxes | A custom setting's `add` box and an item's `attach` form take plain text, not only a web address: check what you are sent | Create your own TV channel |
| Turned on when installed | Starboard turns on a plug-in as soon as it is installed, unless it needs settings first or an app it brings in is on the computer | Every plug-in |

## What plug-in API 1.15 added

Plug-in API 1.15 came with Starboard 0.19.0. Nothing was taken away: a plug-in made for 1.14 works as before.

| Part | What it is | Used here by |
|---|---|---|
| `build` on a container | Its image is built by Starboard from the `Dockerfile` in the plug-in's zip file and tagged `local/<id>:<version>`. It installs only with **Settings**, **Plug-ins**, **Add a plug-in**, **Upload a zip file**, and updates with **Update from a zip file**. A manifest with `build` from an address or a catalogue is refused | None: every plug-in here is published with an image pinned by digest |
| `jellyfin_libraries` and `jellyfin:libraries` | Jellyfin libraries for folders the plug-in fills, which Starboard adds each time the plug-in is turned on, with real-time monitoring turned off unless the plug-in sets `realtime_monitor`. The permission is medium risk | None yet |
| `library:holding` and the volume `media:holding` | The media folder, read and write, at `/media`, so a plug-in can move films and series into its holding folder, `media/.holding/<id>/`, keeping the folders each was in, and put them back. The permission is high risk. A container that mounts it may run as `"user": "media"` | Library clean-up |
| `restore` on a custom setting's item | An action on a row of a custom setting's list, drawn as a **Put back** button and sent as `{"action": "restore", "id"}` | Library clean-up's **Holding folder** |

## What plug-in API 1.14 added

| Part | What it is | Used here by |
|---|---|---|
| `logo` | A small SVG or PNG and its text description, shown in **Settings**, **Plug-ins**, the catalogue and on its cards | Every plug-in: a rounded tile, from `tools/make_logos.py` |
| The card band | Every card starts with a grey band: logo, name, a status chip and when it last changed. A card's answer adds `status`, `status_label` and `updated` | Every plug-in with a card, through `band()` in `_shared/sbplugin.py` |
| `refresh_seconds` | How often a card is asked, 10 to 3600 seconds, in the manifest or in its answer | Watching now, Direct play, Picture shrinker |
| `recommended` | A catalogue entry shown first, with a **Recommended** chip | Direct play, Notifications, Disk forecast |
| A `schedule` setting | Every day, week or month at a time, named by a job's `schedule` | Picture shrinker |
| `jellyfin:metadata` | Jellyfin's metadata folder, mounted as `jellyfin-metadata` | Picture shrinker |
| `update` | A `before` and an `after` step, a health wait with an automatic Roll back, and settings migrations | Every plug-in that works in the background |
| **What is new** before an update | From the new version's `changes` | Every plug-in |

## The rules every plug-in here follows

- **Fewest permissions.** Ask only for what it uses, and say why in its README.
- **Never delete media.** A plug-in with `library:holding` moves items into its holding folder and back. It has no call that deletes a file or a folder, and its tests check that.
- **Pinned images.** Every image is pinned by digest (`@sha256:`) before it is published.
- **Small and quiet.** The smallest memory limit that works (48 to 128 MB for a card plug-in). `when_needed` when Starboard is the only way it is reached. Cards that read a small file rather than doing work when asked.
- **Starboard's API through `starboard()`.** The helper `_shared/sbplugin.py` sends each call to the socket
  `STARBOARD_API_SOCKET` when Starboard gives one, and to `STARBOARD_API` otherwise. A plug-in on its own network,
  such as Disk forecast, can reach Starboard only through that socket, because Starboard runs on the server's own
  network.
- **Safe updates.** A plug-in that works in the background answers `/update/before` by starting nothing new and
  finishing or stopping its work, and `/update/after` by carrying on.
- **Accessible words.** Labels under 60 characters in sentence case, a hint on every switch and choice, a title on
  every card. Starboard's plug-in tester checks them, and every plug-in here passes it.
- **The content rules:** British English, sentence case, no em dashes, no contractions; settings are on or
  turned off.

## Older Starboards

The catalogue keeps each plug-in's version before 1.14, at the commit it was published from. So a Starboard with an older plug-in API is still offered one it can run. Library clean-up has no version before 1.15, so a Starboard with
plug-in API 1.14 or earlier is not offered it. When a newer plug-in API comes, `tools/check_help.py` fails until
these pages are brought up to it.

## Find out more

- [Make a plug-in for the collection](make-a-plug-in-for-the-collection.md)
- [Plug-in manifest reference, in Starboard's help](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
- [Plug-in API reference, in Starboard's help](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
- [API changelog, in Starboard's help](https://themightytrex.github.io/starboard/help/developers/api-changelog.html)
