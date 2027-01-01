# Starboard plug-ins

Add more to [Starboard](https://github.com/TheMightyTRex/starboard), the lightweight, accessible dashboard for home
media servers. Every plug-in here has passed Starboard's plug-in tester, accessibility included, and runs in a
locked-down container that can only reach what it says it needs.

**Help:** the [plug-ins help centre](https://themightytrex.github.io/starboard-plugins/help/) has a page for every plug-in. It says what the plug-in does and what it may change. It covers its settings, its dashboard card, updates, accessibility and fixes for problems.

**Store:** browse every plug-in in the [Stallboard store](https://themightytrex.github.io/stallboard/), with what each one does, the Starboard version it needs and its memory use.

**Support:** ask on the [Starboard Discord support server](https://discord.gg/xN9bf2H4vv), which has a forum for plug-in support and one for plug-in ideas.

## Add a plug-in

1. In Starboard, go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Find the plug-in and select **Install…**. Read what it may do, enter your Starboard password and select **Install**.
3. Select **Turn on** when you are ready.

That is all most people need. Starboard keeps each plug-in up to date from the catalogue, and you can roll one back
from its page. Other ways to add one are under [Advanced](#advanced).

## Recommended

Starboard shows these first in the Catalogue, with a Recommended chip. It never adds them by itself.

- **[Direct play](https://themightytrex.github.io/starboard-plugins/help/plugins/direct-play/index.html):** films and series play directly on your devices, with no converting
  as they play.
- **[Disk forecast](https://themightytrex.github.io/starboard-plugins/help/plugins/disk-forecast/index.html):** when each disk will be full.
- **[Notifications](https://themightytrex.github.io/starboard-plugins/help/plugins/notifications/index.html):** Starboard's alerts on your phone, by email or chat.

## All the plug-ins

### Jellyfin

| Plug-in | What it does |
|---|---|
| [Create your own TV channel](https://themightytrex.github.io/starboard-plugins/help/plugins/tv-station/index.html) | Your own TV channels in Jellyfin's Live TV, made from your films and series. Add your own broadcast pack with an on-screen logo, idents, transitions, Coming up next cards and promos. Nothing streams until a channel is chosen. |
| [Convert](https://themightytrex.github.io/starboard-plugins/help/plugins/convert/index.html) | Re-encodes films and series to HEVC or AV1 at night, one file at a time, and keeps a new file only when it saves at least 20% and passes a VMAF picture check. Originals go to the holding folder and can be put back. Off until you turn it on. |
| [Direct play](https://themightytrex.github.io/starboard-plugins/help/plugins/direct-play/index.html) | Makes your films and series play directly on the devices you choose, so Jellyfin does not convert them as they play. It works on one file at a time, in the hours you choose. |
| [Library clean-up](https://themightytrex.github.io/starboard-plugins/help/plugins/library-cleanup/index.html) | Moves films and series everyone has watched, or nobody has watched for a long time, to the holding folder, so your disks do not fill up. It never deletes, and each can be put back. Needs Starboard 0.19.0. |
| [Library health](https://themightytrex.github.io/starboard-plugins/help/plugins/library-health/index.html) | Films and series in Jellyfin with no poster, no description or no year, so you can fix them. |
| [Most watched](https://themightytrex.github.io/starboard-plugins/help/plugins/most-watched/index.html) | The films and series most people watched in Jellyfin in the last week. |
| [Picture shrinker](https://themightytrex.github.io/starboard-plugins/help/plugins/picture-shrinker/index.html) | Shrinks the posters and photos of people Jellyfin keeps, so they take less space. You choose: keep a backup of each original, or shrink without a backup. Each picture is checked before it replaces the one Jellyfin saved. |
| [Watch statistics](https://themightytrex.github.io/starboard-plugins/help/plugins/watch-stats/index.html) | What was watched, by whom and when, and the top titles, from Jellyfin's Playback Reporting, with no second database. |
| [Watching now](https://themightytrex.github.io/starboard-plugins/help/plugins/watching-now/index.html) | Who is watching what in Jellyfin right now, with how far through they are. |

### Downloads

| Plug-in | What it does |
|---|---|
| [Download summary](https://themightytrex.github.io/starboard-plugins/help/plugins/download-summary/index.html) | How much has downloaded today and this week, from the download queue in Starboard. |
| [VPN check](https://themightytrex.github.io/starboard-plugins/help/plugins/vpn-check/index.html) | Shows the address and country your downloads use through the VPN, and warns if it is your home address. |
| [AudioBookBay (cached)](https://themightytrex.github.io/starboard-plugins/help/plugins/audiobookbay/index.html) | Optional. A searchable copy of AudioBookBay's listings, read gently every few days through your VPN, with a Discover page for audiobooks. Keeps no account, no password and no files. |
| [Soulseek](https://themightytrex.github.io/starboard-plugins/help/plugins/soulseek/index.html) | Soulseek through slskd, inside your VPN, for Reelix: music, books and audiobooks. Your own Soulseek account, nothing shared unless you choose. |

### System

| Plug-in | What it does |
|---|---|
| [Disk forecast](https://themightytrex.github.io/starboard-plugins/help/plugins/disk-forecast/index.html) | When each disk fills at the rate it has been filling over the last month. |
| [Backups watch](https://themightytrex.github.io/starboard-plugins/help/plugins/backups-watch/index.html) | The last run, size and failures of your Backrest or Kopia backups on a card, and an alert when one is overdue. Needs Starboard with plug-in API 1.17. |
| [UPS and power](https://themightytrex.github.io/starboard-plugins/help/plugins/ups-power/index.html) | Load, battery and time left of your UPS on a card, and an alert when the mains power is lost, read from NUT or PeaNUT. Needs Starboard with plug-in API 1.24. |
| [Notifications](https://themightytrex.github.io/starboard-plugins/help/plugins/notifications/index.html) | Sends Starboard's events to email, Telegram, Discord, Signal, Pushover, ntfy or a webhook, in plain words, and a weekly New this week. |

### Network

| Plug-in | What it does |
|---|---|
| [Ad blocking](https://themightytrex.github.io/starboard-plugins/help/plugins/dns-blocking/index.html) | How many adverts and trackers Pi-hole or AdGuard Home blocked today. |
| [Line speed](https://themightytrex.github.io/starboard-plugins/help/plugins/line-speed/index.html) | Tests your internet download speed once a night, at 04:00 unless you choose another hour, and keeps a week of results. |
| [Uptime and status](https://themightytrex.github.io/starboard-plugins/help/plugins/outside-services/index.html) | Checks your router, NAS, websites and more by address, port, ping, DNS or heartbeat. It keeps 90 days of response times, and has certificates, maintenance windows and a status page. Takes over Outside services, and needs Starboard with plug-in API 1.17. |
| [Remote access](https://themightytrex.github.io/starboard-plugins/help/plugins/remote-access/index.html) | Starboard, Jellyfin and Audiobookshelf away from home through Tailscale or Cloudflare Tunnel, with no port opened on your router. |
| [Single sign-on](https://themightytrex.github.io/starboard-plugins/help/plugins/single-sign-on/index.html) | One sign-in for your apps and the people who use them. This first version holds the on and off switch and the Tailscale name the provider will live at, and has no provider yet. Needs Starboard with plug-in API 1.21. |

### Home

| Plug-in | What it does |
|---|---|
| [Home Assistant](https://themightytrex.github.io/starboard-plugins/help/plugins/home-assistant/index.html) | Your house in one sentence on the dashboard: the things you choose from Home Assistant. |
| [Immich](https://themightytrex.github.io/starboard-plugins/help/plugins/immich/index.html) | Photo and video counts, storage used and the job queue of your Immich server on cards. Needs Starboard with plug-in API 1.17. |
| [Philips Hue](https://themightytrex.github.io/starboard-plugins/help/plugins/philips-hue/index.html) | Your Hue lights by room, zone and type: on and off, brightness, colour, scenes and schedules, through the Hue bridge on your home network. Nothing goes to the Hue cloud. Needs Starboard 0.23.0. |

### Accessibility

| Plug-in | What it does |
|---|---|
| [Audio description](https://themightytrex.github.io/starboard-plugins/help/plugins/audio-description/index.html) | Finds films and series in Jellyfin that have a described sound track for blind and partially sighted people, and tags them. Plays it for people who choose it. Prefers releases with one. |
| [Audio description tracks](https://themightytrex.github.io/starboard-plugins/help/plugins/audio-description-tracks/index.html) | Adds a description track you already have, such as one from AudioVault, to its film or episode in Jellyfin, after checking that the lengths match. |

### Appearance

| Plug-in | What it does |
|---|---|
| [Styles](https://themightytrex.github.io/starboard-plugins/help/plugins/styles/index.html) | 22 accessible styles for Display: 17 change every part of Starboard (cards, buttons, tabs, menus), checked for contrast. Dusk, Liquid glass, Brutal, Bento, Almanac, Garden, Terminal, Riso, Vantage, Newsprint and Piste are new designs in 1.6.0. |

## Apps you can add

Whole apps kept out of the main install. Each opens on its own page on your home network, from **Open** on its
plug-in page. They run in the same locked-down containers as every plug-in: read only, never as root and only with
their own folders. Removing one keeps its data.

| App | What it does | Memory at rest | Folders it reads or changes |
|---|---|---|---|
| [Audiobook server](https://themightytrex.github.io/starboard-plugins/help/plugins/audiobook-server/index.html) | Audiobook server shares your audiobooks folder as an OPDS catalogue, so a listening app on your home network can browse, search and play them. It only reads the folder. | about 16 MB | `media/audiobooks`, read only |
| [Create your own radio station](https://themightytrex.github.io/starboard-plugins/help/plugins/radio-station/index.html) | A radio station of your own from your music, with jingles and a top of the hour with a bed, pips and the time. It plays only while someone listens. |
| [Radio speakers](https://themightytrex.github.io/starboard-plugins/help/plugins/radio-speakers/index.html) | Plays a Radio station on a Chromecast, a Sonos or another DLNA speaker you add by its IP address. |
| [Radio](https://themightytrex.github.io/starboard-plugins/help/plugins/radio/index.html) | Radio finds internet radio stations, keeps your list and plays them in a web page, even stations with a plain http:// address. |
| [Calibre-Web](https://themightytrex.github.io/starboard-plugins/help/plugins/calibre-web/index.html) | Calibre-Web, a browser page for a Calibre library: read, search and send books to an e-reader. It reads your books and never changes them, and Starboard sets it up for you. | about 172 MB | `media/books` and `media/books-library`, read only |
| [Calibre library maker](https://themightytrex.github.io/starboard-plugins/help/plugins/calibre-library/index.html) | Makes a Calibre library from the books in your books folder, in a new folder beside it, so Calibre-Web has something to open. Your own books are never changed. Rests when not used. | nothing at rest | `media/books` read only, `media/books-library` read and write |
| [Checkrr](https://themightytrex.github.io/starboard-plugins/help/plugins/checkrr/index.html) | Checkrr checks your films and series for damaged files each Sunday night and lists them. It only reports: it never deletes, moves or replaces a file, and reads your media read only. | about 19 MB | `media/movies` and `media/tv`, read only |
| [Jellystat](https://themightytrex.github.io/starboard-plugins/help/plugins/jellystat/index.html) | Jellystat, the full watch statistics app for Jellyfin, with its own PostgreSQL database, kept apart from the main install. Opens on its own web page. | about 126 MB | its own only |
| [Kavita](https://themightytrex.github.io/starboard-plugins/help/plugins/kavita/index.html) | Kavita, a reader for comics, manga and books in the browser and in e-reader apps (OPDS). It reads your books and comics folders and never changes them. | about 339 MB | `media/books` and `media/comics`, read only |
| [Lingarr](https://themightytrex.github.io/starboard-plugins/help/plugins/lingarr/index.html) | Lingarr translates the English subtitles of your films and series into the language you choose, with a translation engine on this server. No subtitle text leaves your server. | about 267 MB | `media/movies` and `media/tv`, adds a translated subtitle |
| [Maintainerr](https://themightytrex.github.io/starboard-plugins/help/plugins/maintainerr/index.html) | Maintainerr, clean-up rules for Jellyfin, such as films everyone has watched. It changes nothing until you give it keys and a rule that removes. | about 140 MB | its own only |
| [Navidrome](https://themightytrex.github.io/starboard-plugins/help/plugins/navidrome/index.html) | Navidrome, a music server for Subsonic apps on phones and in the car. It reads your music folder and never changes it. | about 20 MB | `media/music`, read only |
| [Posterizarr](https://themightytrex.github.io/starboard-plugins/help/plugins/posterizarr/index.html) | Posterizarr makes posters, backgrounds and title cards for every Jellyfin library, with the style you choose. It is off until you turn on Make posters. | about 186 MB | None: it sends artwork to Jellyfin |
| [Seerr](https://themightytrex.github.io/starboard-plugins/help/plugins/seerr/index.html) | Seerr, a requests page for Jellyfin users. Reelix already has requests in Starboard, so most people do not need it. | about 183 MB | its own only |
| [Tdarr](https://themightytrex.github.io/starboard-plugins/help/plugins/tdarr/index.html) | Tdarr converts films and series to save space, in Starboard's quiet hours. It can copy the Tdarr you already have, with its libraries and history. | about 59 MB | `media/movies` and `media/tv`, read and write |
| [Themearr](https://themightytrex.github.io/starboard-plugins/help/plugins/themearr/index.html) | Themearr puts a theme tune, theme.mp3, in the folder of each film Reelix has, and Jellyfin plays it on the film's page. It needs a RapidAPI key to fetch the tunes. | about 48 MB | `media/movies`, adds `theme.mp3` |
| [Uptime Kuma](https://themightytrex.github.io/starboard-plugins/help/plugins/uptime-kuma/index.html) | Uptime Kuma, status checks for websites and services, with alerts and status pages. Starboard already watches your apps; this is for more. | about 116 MB | its own only |
| [Wizarr](https://themightytrex.github.io/starboard-plugins/help/plugins/wizarr/index.html) | Wizarr, invitation links for Jellyfin: send someone a link and they make their own Jellyfin account, with the libraries you choose. | about 127 MB | its own only |

## Advanced

### Add a plug-in from elsewhere

- **By address:** in **Settings**, **Plug-ins**, under **Add one from elsewhere**, paste the address into **The
  plug-in's manifest address**, such as `https://raw.githubusercontent.com/TheMightyTRex/starboard-plugins/main/disk-forecast/starboard-plugin.json`.
- **From a file:** download [the plug-in's ZIP file from the zips folder](zips/), unzip it and run `python3 install.py` inside. Or choose its `starboard-plugin.json` under **Or its manifest file**.

### Starboard versions

Most plug-ins here need plug-in API 1.14 (Starboard 0.18.0 or newer). Some need newer: Library clean-up 1.15, Notifications and Philips Hue 1.16, and Backups watch, Immich and Uptime and status 1.17. Calibre-Web needs 1.20, Single sign-on 1.21, UPS and power 1.24 and Create your own TV channel 1.25. An older Starboard is offered the version before from the
catalogue, and says so when a plug-in needs a newer one.

### How plug-ins are published

- A plug-in is published when every image it runs is pinned by digest (`@sha256:`), so Starboard downloads exactly
  what was built and tested. Until then the catalogue marks it 'Coming soon'.
- The small example plug-ins share one image, `ghcr.io/themightytrex/starboard-plugin-examples` (Python's standard
  library only, about 14 MB of memory each while running), so Starboard downloads it once.
- Images are built for amd64, arm64 and arm/v7, except Remote access (amd64 and arm64: cloudflared has no 32-bit Arm
  build).
- Each logo is `logo.svg` in the plug-in's folder, drawn by `tools/make_logos.py`: an original symbol on a rounded tile.
- **Published by itself:** after an image is built on main, the Publish built images workflow pins each image to its digest. It pins only images built from the files there now. It uses `tools/publish_images.py`, which reads the commit each image was built from. It remakes the catalogue and zips, runs the checks and opens a pull request.

  Merging it publishes the plug-in;
  nothing reaches the catalogue before. A new plug-in's image workflow goes in that workflow's list (a test checks).
- `tools/make_examples.py` writes `catalogue.json` and the example plug-ins; `tools/make_zips.py` makes the zips;
  `tools/app_check.py` runs an app plug-in as Starboard would and measures it at rest.
- Dozzle is not here: it would need every app's details from Docker, passwords included, so it cannot be a safe
  plug-in. Starboard's **System**, **Logs** does its job.

### Make your own

Each plug-in is a folder with a `starboard-plugin.json`. Start with the
[developers' pages](https://themightytrex.github.io/starboard-plugins/help/areas/dev.html), test it in Starboard's
**Settings**, **Plug-ins**, **Test a plug-in**, then run `python3 tools/make_zips.py`. The tests run with
`python3 -m unittest discover -s tests`.

### Where a plug-in's settings go

Starboard puts a plug-in's settings in the Settings group of the job they do, named in the manifest's `settings_group`
(plug-in API 1.39). The rule for a new plug-in setting:

1. Put it in the group of the job it does for the person. With no `settings_group`, it goes in Apps and plug-ins.
2. If Starboard already has that setting, such as download hours, alerts, people or sign-in, use Starboard's.
3. It shows once, with a **Plug-in** tag, and the Settings search finds it.
4. It is never a new tab or menu item.
5. A setting people rarely change has `"advanced": true`.

Each plug-in's group is in `tools/settings_groups.json`. `tools/apply_settings_groups.py --write` puts it in the
manifests at the first release after a Starboard with plug-in API 1.39 is out.

## Licence

Each plug-in has its own licence file. All are MIT, by TheMightyTRexUK.
