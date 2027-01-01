# Changelog

## Unreleased

### Changed
- **Design system styles (DASH-1004):** Shared design system styles refreshed (the boards, search and reflow fixes of DASH-1004); nothing you use changes on screen except long words and large text wrapping.

### Changed
- **Parts shared with Radio:** the pack checks (sound loudness, zip limits and names), the seeded random numbers and slot sums, the break grid modes, the licence-checked music pool, credits, clip trimming, safe paths and speech now come from the plug-ins' shared parts. Nothing you see changes.

## 1.1.2 (21 December 2026)

### Changed
- **The studio uses more of the design system:** cards, check boxes and the Display preferences panel are the design system's own. So are field labels, lists of settings and error notices, so they match Starboard.
- **Numbered break timeline from the design system:** each piece of a break keeps its number and an edge for its kind. These are now in the design system's colours.
- **Home page on the design system:** the plug-in's home page uses the design system's font, colours and layout. It follows your device's light or dark setting.

## 1.1.1 (21 December 2026)

### Changed
- **One copy of the design system:** the studio uses the plug-ins' shared copy of the design system. So the plug-ins carry one copy instead of two. Nothing changes on screen.

## 1.1.0 (20 December 2026)

### Added
- **Even loudness between programmes and breaks** (issue 346): measured first. As played in stereo, programmes were -25.6 to -29.8 LUFS against the breaks' -23 LUFS (the source tracks themselves -17.7 to -27.3 LUFS across 8 programmes), a jump of up to 7 LU. A converted programme is now made stereo and levelled to -23 LUFS with loudnorm as it plays; a copied programme stays as it is. Cost per channel playing: up to 11% of one core and about 55 MiB.
- **Troubleshoot a channel** (issue 347): a **Troubleshoot** section in each channel with one button, **Run the channel once**. On demand only, the channel's FFmpeg runs for about 6 seconds as the stream would run it now, with its output sent nowhere, and the page shows a summary, the settings that made the command, the programme's media details (read by ffprobe through Jellyfin), FFmpeg's log in the design system's log viewer and the command, with the Jellyfin key hidden. One check runs at a time, and none while the station already plays as many channels as it may. Pictures owed at release: the Troubleshoot section before and after a run.
- **HDR to normal colour** (issue 343): on a channel that converts, an HDR programme (colour transfer smpte2084 or arib-std-b67, from Jellyfin) is tone mapped to BT.709 as it plays, after it is made smaller, with one table lookup per pixel (lutyuv: Hable's curve on the luma, the colour lifted). Measured at 720p on 2 cores with a 1080p HDR10 film: 177% of one core against 179% without, about 8 MiB more. FFmpeg's zscale and tonemap route took 199% and ran at 0.7 times real time, so it was not used. A copied programme stays copied. Pictures owed at release: an HDR programme before and after.
- **Set up a channel or network** (DASH-854, issue 377): one wizard from nothing to a channel playing in Jellyfin's Live TV, or a network with its channels. It replaces Make a channel for me (DASH-843, issue 340), whose 8 presets are its first choice, with **Choose it myself** (the library slide-out) beside them. Then How it plays, Branding, Breaks (none, short or full, each a break grid and lengths), Sound and subtitles (one rule), the name and number, and Check your answers. Branding, Breaks, and Sound and subtitles have **Show more settings** with the studio's own fields. A network has its name, branding and channels, with **Fill it for me** suggesting up to 6 channels from the library. A ready check comes first when Jellyfin or the plug-in's address is missing, and with no channels the studio and the plug-in's page in Starboard offer **Set up your first channel**. Nothing is saved until the last step: one call makes everything with the studio's existing changes, or nothing when any part is wrong. Memory at rest unchanged.
- **Two-part episodes stay together** (DASH-848, issue 345): the parts of one story, known by their names ("(1)" and "(2)", "Part 1" and "Part 2", "Part two", "Pt. 2"), play back to back, even when a channel shuffles. **Two-part episodes** in **Line-up and timing** turns it off. A change starts after the programme on now; an era from before plays as it did.
- **Episodes in a row for each series** (DASH-853, issue 350): **Episodes of a series in a row** in **Line-up and timing** now goes up to 12, and each series can have its own number in the **Each programme** table (**In a row**).
- **Watch your channels in Kodi or TiviMate:** a help page on adding the channel list and the guide to Kodi's PVR IPTV Simple Client and to TiviMate, with where to find both addresses (issue 349; showing the channels as an HDHomeRun tuner for Plex waits for Starboard's media server work). Pictures owed at release: the Jellyfin tuner and guide addresses, the Kodi add-on settings, TiviMate's Add playlist.
- **Sound and subtitles on air** (issue 339): each channel has its own rules, in order, in the studio's new **Sound and subtitles** section. The first rule a programme matches picks its sound track and its subtitles (none, forced, the file's default or any, by language), as Tunarr's stream selection profiles do. Text subtitles are read from Jellyfin for that programme only and picture subtitles are drawn from the file, burned in only on a channel that already converts (a corner logo, the clock, a label or title bars). A copied programme stays copied. The line-up keeps each programme's subtitle tracks from its next read. Pictures owed at release: the Sound and subtitles section with two rules, and a programme with burned-in subtitles.
- **Do not repeat break items too soon** (DASH-845, issue 342): **Do not repeat a break item within** in **Breaks** (3 hours unless you choose 1 hour, 6 hours, 12 hours, 1 day or Off). A short title clip, bumper, trailer or video of your own shown within that time waits while another can play, and the one shown longest ago comes first. It reads the showings the plug-in already counts (`plays.json`, which now keeps the last 4 times of each file), and only those before a programme started, so its breaks never change while it plays.
- **By release date** (DASH-847, issue 344): a third **Order** in **Line-up and timing**. Every film and episode on the channel plays in the order it first came out, across all its collections and series, such as a film universe with its series between the films. The same order every time round.
- **Rules for what a channel shows** (DASH-844, issue 341): in **What it shows**, rules over the fields Jellyfin keeps (kind, content rating, date added, running time, studio, network, actor, director, tag, sound language and picture size), with **Every rule** or **Any rule**. They narrow the ticked series, films, collections, playlists, genres and decades, or choose from the whole library when nothing is ticked. The fields are read once with the line-up and only the usual line-up is kept; there is no search engine. Up to 12 rules a channel.
- **Schedules by date** (DASH-851, issue 348): **By date** in **Schedule**. A channel switches to another week grid every year between two dates (such as Christmas, even over the new year), once between two dates, or on days of the week (such as weekends). Each starts as a copy of the usual week and has its own week grid, set times, draft and Undo; **Which week** says which is being changed. The usual week stays the default. At midnight between two schedules the programme on air plays to its end, so the channel never jumps. Up to 8 a channel.

### Changed
- Matches the design system again: it uses the latest shared styles.
- The studio is built with Node 25 in place of Node 22.

## 1.0.1 (16 December 2026)

### Changed
- Matches the design system again: it uses the latest shared styles, including the keyboard stop on tables that scroll sideways.

## 1.0.0 (14 December 2026, DASH-699, DASH-772 and DASH-773)

The studio replaces the older pages. Nothing you made is lost: it reads and writes the same files.

### Added
- **The studio** at `/t/<token>/studio`: networks and channels with inheritance badges and Reset, the week grid and break grids, broadcast packs, the media library, the 210 designs, a preview of every part, break marks by hand, better trailer clips and YouTube videos through Youtarr. A schema 2 station file with a backup of the old one.
- **Manage channels** (DASH-772): add a channel (name, optional number), put channels in order with Move up and Move down or by dragging (a channel without a number of its own takes its number from its place, starting at the First channel number; a number you set stays), turn each on or off air, rename, number, colour, its own PNG logo, and remove with a confirmation. A search and an All, On air, Off air filter from nine channels.
- **What it shows** (DASH-772): each channel's list of series, films, collections, playlists, genres and decades, in order, with Remove and Undo, a note on any that Jellyfin no longer has, and a library picker (a slide-out with a Kind filter, search, ticks across kinds and Add the ticked ones; what the channel has already cannot be ticked again).
- **Add a pack from a zip** (DASH-773): for the station or one channel, up to 60 MB, up to 150 files, no file over 100 MB, 400 MB unpacked. The check is listed as a table; a zip that fails changes nothing; replacing a pack that is in use asks first. The template, the three placement guides and the example pack download from the same section.
- **210 designs drawn on air**: start bar, during the show, up next, trailer card, waiting screen, short title clip and break bumper, 30 each, from small recipes drawn the same way in the studio preview and in the stream.

### Changed
- The plug-in's page in Starboard is one page, **Studio**, with a link that opens the studio. Starboard draws only what the manifest lists, so no Starboard change is needed.
- The image is built on Alpine 3.25, with the base images pinned by digest, including the studio's build stage.
- Station settings no longer has Go back to the older settings: **Roll back** in Starboard is the way back to an earlier version.

### Removed
- The older pages: Channels, Clips, Guide, Pack, Schedule, Animation, Grids, Files and Styles in Starboard (`channel_rows`), and the web pages for the schedule grid, set times, break grids, files, styles and music, with their one-time explainers. Nothing you made is removed.

### Security
- File paths built from a name that arrives in a request, an upload or a zip are resolved and kept inside the folder they belong to, in one shared check (`safepath.py`); the file name sent with a download is always one of the fixed names. The studio's own code uses the same check.
- Base images are pinned by digest; the Alpine 3.25 base brings its security fixes.
- The Youtarr download key is kept in its own file, readable by the plug-in only, and is never sent back to a page.
- The full security scan of 14 December 2026 (Trivy on the image and the Dockerfile, Gitleaks over the whole history, Bandit on the plug-in's code, ShellCheck, Hadolint, ZAP) found no problem in the image's packages or libraries and no real key. Its findings are fixed: the plug-in said it was 0.21.0 in its start line (it now says 1.0.0), every answer now carries X-Content-Type-Options: nosniff the Server header no longer names the Python version, and the plain home page has a Content-Security-Policy and cannot be framed (ZAP baseline: no warnings left), and the one high Bandit finding is fixed: the short id of a repeating slot is made with SHA-1 marked as not used for security. The Bandit notes about the plug-in's own temporary folder, the saved Jellyfin address and a whole-number query value are reviewed and marked in the code with the reason.
- A channel's logo and a pack zip are read by FFmpeg and the pack check only: a name from a request is cleaned, a file is size-limited before it is read, and a failed pack changes nothing.

### Cost
- Idle memory 30 to 36 MB by the done-check's measure (30, 36 and 32 MB in three runs; it was 40 MB for 0.21.1 in the same measure), and 37 MB after 50 calls to the studio's API. The studio's own files are 218 KB (558 KB with the shared styles and the font; about 45 KB compressed for the script). Drawn designs add measurable work only while a design moves or shows.

## Built for 1.0.0 (TV channel replacement, phase 8, DASH-699; released in 1.0.0)

### Added
- **Play a short sound** for a drawn Short title clip or Break bumper (Logo and words, under the part; off by default). FFmpeg makes it as a sound source: three soft notes that fade away, chosen from the design's number, so no file is kept and nothing is downloaded. Measured at -23.0 LUFS for a six second clip with a peak of -14 dBFS, the channel's usual loudness. The studio preview stays silent (its Web Audio auditions in Broadcast packs are unchanged).

### Not done
- The old Starboard pages (Channels, Clips, Guide, Pack, Schedule, Animation, Grids, Files, Styles) and their `channel_rows` are still in place: removing them changes what Starboard shows for the plug-in and goes with the 1.0.0 release decision.

## Built for 1.0.0 (TV channel replacement, phase 7, DASH-699; released in 1.0.0)

### Added
- **The other 120 designs are drawn on air**: 210 of the 210 designs are drawn exactly in the stream now, 30 for each of the seven parts. The trailer card and the waiting screen are drawn over the card's or the holding slide's own picture (the waiting screen counts down to the programme, or says Back soon, as before). The short title clip and the break bumper are drawn live on a flat colour from the recipe: no file, no cache, no quiet-hours render job, and no sound of their own. A drawn design chosen for one of them takes the place of that part's clips, and the logo is drawn from your own logo (the channel's name when there is none).
- Same rules as phase 6 for every recipe: at most 6 layers, the seven tween properties, words on their own panel (4.5 to 1 measured), a plain fade for reduced motion, and a showing shorter than the design needs (`min_shown`) keeps the plain card or slide. The short title clip and bumper recipes start with a back box over the whole frame.
- The studio preview and the picker draw all 210 as the stream does, and **Preview only** is gone from every design.
- tools/tv_make_recipes.py writes the 120 recipes from tools/tv_recipes (trailer_card.py, waiting.py, station_ident.py, break_bumper.py, full.py).

### Changed
- A countdown or clock on a recipe is drawn for every frame (it was drawn once while at rest, so a clock could stand still for a minute).
- Designs whose names promised what the format cannot draw (rotation, particles, film grain) were redrawn with the allowed movements and renamed to say what is drawn.

## Built for 1.0.0 (TV channel replacement, phase 6 follow-up, DASH-699; released in 1.0.0)

### Changed
- **The preview draws each design's own recipe**: the 90 designs that are drawn on air (Start bar, During the show, Up next) are drawn in the studio preview and in the picker from the same recipe JSON the stream compiles (`recipes/<part>` read; `studio/src/recipe.js` and `recipe.jsx`), not by their closest plain movement. The other 120 designs keep the plain movement and **Preview only**.
- **Dark picture and Light picture** show a drawn design over a dark and a light programme picture. **Showing** sets how long it stays; a showing shorter than the design needs (`min_shown`) keeps the plain movement, as on air, and a note under the picture says so. With Keep still, or a device that asks for less motion, the preview shows the design at rest.
- The note above the parts, the logo and words text and the help say how many designs are drawn on air.

### Not yet
- The preview draws with the default accent colour, not the broadcast pack's.
- The audition video of a plain movement (Animation page) already draws the chosen Start bar design on Straps and the chosen During the show design on Logo, because it uses the channel's chosen designs (checked: the frames differ from the plain ones). It does not draw an Up next design: the clip is 8 seconds and every Up next design needs 14 or more, so it keeps the plain strap.

## Built for 1.0.0 (TV channel replacement, phase 6, DASH-699; released in 1.0.0)

### Added
- **Designs drawn on air**: a recipe (`overlays.py`, one small JSON file each in `recipes/`) says what a design draws and when: layers (box, words, your logo, a solid behind, the programme picture) and tweens of seven properties. It holds no colour, font or logo of its own: colours are names filled from the channel's colour, the words are placeholders and the mark is your own logo. The stream draws each layer once, small and transparent, and lays it over the picture only while it moves or shows; layers that stand still cost one overlay.
- **Start bar, During the show and Up next**: 90 of the 210 designs are drawn exactly in the stream, 30 for each of the three parts. Up next shows from the start of the strap (30 seconds before the end unless set otherwise) and uses the next and the following programme; a design that needs more time than the strap is set to show is not used, and the plain strap shows instead. During the show takes the place of the corner logo, the clock and the label, follows the logo corner chosen for the part (top left, top centre, top right, bottom right) and your Logo and words choices.
- **Rules every recipe passes** (`tests/test_tv_station_p6.py`): at most 6 layers, only the seven properties, tweens that do not overlap or jump, no flashing more than three times a second, and words that reach 4.5 to 1 over a white and a black programme picture because they always sit on their own panel or scrim. Reduced motion is a plain fade.
- A chosen design that is drawn exactly resets its part's plain movements (it does not add to them).

## Built for 1.0.0 (TV channel replacement, phase 5, DASH-699; released in 1.0.0)

### Added
- **A catalogue of 210 designs** (`catalogue.py`, `catalogue.json`): 30 for each of 7 parts of the broadcast (start bar, during the show, up next bar, trailer card, waiting screen, short title clip, break bumper). The names are plain words, with no product or broadcaster names.
- **Animations and bumpers** in the studio: a card for each part with the design in use, where it comes from (pack, network or channel) and **Reset**; **Choose a design** opens a picker (your own video first, then the 30 designs) with **Find a design**; each part has **Logo and words** (the logo and where it goes, which lines of words, your own video and whether words go over it, **Use these for all 7 parts**) and **Plain movement on air** (the comes in, goes out and speed choices, as before).
- **The preview** has all 7 parts and plays the design chosen or being tried, until it is paused. With **Keep still**, or a device that asks for less motion, it shows a still.
- **The closest plain movement on air**: 0 of the 210 designs are drawn exactly in the stream yet. Choosing one sets its part's plain movements (wipe, fade, slide or grow) to its closest one, so the channel changes on air at once; every design says **Preview only** and names that movement. The logo and words choices show in the preview; the stream uses them from phase 6.
- API: reads `catalogue` and `designs/<channel|network>/<id>`; changes `design`, `design_reset`, `look`, `look_reset`, `look_all`.
- Tests: `tests/test_tv_station_p5.py`, `studio/test/designs.test.jsx`, and the picker, logo and words and motion checks in `tools/tv_a11y/studio.mjs`. Help: **Choose a design for each part** in Networks and channels.

### Not yet
- The preview plays each design's closest plain movement, not its own drawing: the drawings come with the recipes of phases 6 and 7.

## Built for 1.0.0 (TV channel replacement, phase 4b, DASH-699; released in 1.0.0)

### Added
- **Break marks on the programme grid** (DASH-539, issue #139): a **Breaks** button for each programme in **Programmes this week** and in **Next 24 hours** opens the breaks of that episode or film. Add a break by a typed time (12:30, or 1:05:00), move it with a typed time, remove it, or take every mark off with **Use the automatic places**; with a pointer, select a place on the programme's bar to add a break or drag one to move it. Marks keep clear of the first and last minute and are at least 2 minutes apart, up to 8; each wrong time says why. Marks are kept with the programme (`breaks.json`, under `manual`) and win over the automatic places; the panel says what the automatic places would be. `marks.py` holds the rules.
- **Better clips for coming-up trailers** (DASH-540, issue #140, `promopick.py`): each programme is checked once, in quiet hours, by two cheap FFmpeg passes at the lowest priority with one thread (the speech band's level each second, sound only; scene changes and black pictures, key frames only) and kept as up to 40 candidate moments (about 700 bytes a programme, `promo-picks.json`). A trailer shows moments with speech or movement right after a scene change, never black, silent, in the titles, credits, recap or the last quarter (Jellyfin's media segments when it has them), spread over the programme. Measured on a 46 minute 1080p episode: 75 processor seconds, at most 78 MB, done once. The music's beat is found once for each music file, so clips are whole bars and every cut is on the beat.
- Trailer sound: the music dips under a clip with speech, stays up under a quiet clip and between clips, and fades out at the end; the voice over is placed over the quietest clips and the programme's own speech is held right down while it speaks, so the two never overlap; the whole trailer is levelled to -23 LUFS like the channel. The existing sound settings keep working.
- **Videos from YouTube as your own short videos** (DASH-544, issue #144, `youtarr.py`): **Add a video from YouTube** in the Media library. Youtarr, a separate app, fetches each address in quiet hours (its download route, a download key, its own subfolder); the plug-in finds the file in Youtarr's video folder (shared with the plug-in, inside the shared media folder), keeps the first 10 to 120 seconds, levels it to -23 LUFS and adds it like an upload. It plays from that copy, never from the site. The key is kept in its own file (readable by the plug-in only) and never sent back to a page. Vimeo addresses, playlists and channels are refused in plain words. A new quiet-hours job, **Fetch adverts from video addresses**.
- API: reads `marks/<channel>/<programme>` and `adverts_web`; changes `marks` (add, move, remove, clear), `youtarr_set`, `web_advert_add`, `web_advert_remove`, `web_advert_again`. The week grid's slots and the guide's rows carry the programme's id and length.
- `tools/tv_done_check.sh`: the plug-in's done-check for the tv-studio phases (all unit tests, front end tests and build, help check, accessibility run, measure).
- Tests: `tests/test_tv_station_p4b.py` (29), `studio/test/marks.test.jsx` (6), and the break marks and YouTube checks in `tools/tv_a11y/studio.mjs`. Help: break marks in Schedule, YouTube in the Media library, how trailer clips are chosen in Settings (two pictures defined, owed).

### Not yet
- Whether a fetched video has since been taken down from YouTube cannot be asked with a Youtarr download key; the plug-in's own copy is kept either way. Youtarr's newer external API could answer it.
- There is no Youtarr plug-in for Starboard yet (DASH-519), so the panel cannot offer to install it: it says how to connect a Youtarr you run.

## Built for 1.0.0 (TV channel replacement, phase 4, DASH-699; released in 1.0.0)

### Added
- The studio's **Broadcast packs** area: a filterable gallery of the plug-in's real packs (your own, the example, a channel's own) and the packs waiting in the hand-off folder; **Choose a pack** for the station, a network or a channel, with where each choice comes from (origin chip) and a named Reset; the pack customiser with four tabs (Theme and background, Logo and overlays, Animations, Audio and files) on the old Style page's own kits; a live WCAG contrast ratio on each colour with a one-press fix; custom background video upload; kit.json in and out; an audition of music moods and logo sounds in the browser (Web Audio, nothing sent to the server).
- Guards on every design before it can be chosen (`guards.py`): flashing (a warning that needs a second yes) and loudness (a sound that cannot reach -23 LUFS stops it); the result is kept beside the pack. Hand-off packs are checked in a candidate folder first and only then put in place.
- The studio's **Media library**: buckets (Short title clips, Very short title clips from the pack, Coming-up trailers, Your own short videos, Public messages, Folders, Music pool); upload by drop or button, assign to the network or one channel, server folder mounting (copied through the same checks as an upload, inside the shared media folder only); one searchable, sortable (name, length, date added, times played, last played, size) and filterable list with first frame, length, played and which channels use each file, with tick-several add or remove; public messages are levelled to -23 LUFS; `plays.py` counts how often each break file shows.
- Folder structure (`folders.py`): a Global folder and one folder for each channel with Breaks, Idents, Bumpers, Holding and Promo, chosen from the shared media folder; made when asked, a renamed channel's folder is copied first and then switched, nothing is moved or deleted, and the migration moves nothing.
- The music pool with inline trim (Trim from and Trim to as plain text driving the sliders), licence and credit, and music credits.
- Carry-overs from phase 3: **Go back to the older settings** in Station settings (with a plain confirmation), **Suggest a week** in the Schedule, and **Use the standard grid again** for break grids.
- API: reads `packs`, `kits`, `kit/<id>`, `media`, `music`, `folders`, `browse/<path>` and `frame?key=`; changes `style`, `music`, `files` (the old pages' own functions), `pack_choose`, `handoff_use`, `handoff_remove`, `example_make`, `guard`, `mount`, `folders_set`, `folders_create`; uploads `studio/api/upload/style|media|music`.
- Tests: `tests/test_tv_station_p4.py`, front end tests in `studio/test/packs.test.jsx`, more checks in `tools/tv_a11y/studio.mjs`. Four help articles in `help/use/` with 12 pictures defined (owed).

## Built for 1.0.0 (TV channel replacement, phase 3, DASH-699; released in 1.0.0)

### Added
- The studio's **Schedule** area, with three views in a WAI-ARIA tab list (arrow keys, Home and End, roving focus): **Week grid** (a real table of half hours by seven days; drag and drop, and the same by keyboard and voice: pick up, place, Escape cancels and returns focus, a live status line; cells are named "Place Harbour lights on Monday at 19:30"; Move earlier, Move later and Remove for each slot; Undo, also Control and Z; start modes first, next not watched or a chosen episode; the New, Repeat or Auto label of each programme; copy a day; a waiting suggestion can be saved or discarded), **Shows at set times** (weekdays, weekends, every day or a specific day; the same slots as the grid) and **Next 24 hours** (the channel's live guide, with the New or Repeat label).
- The Channel editor's **Breaks** section is now the multi-column break grid editor for In between programmes and Breaks inside programmes: up to seven columns, the four ways of choosing a column, every kind of item (Fill the time exactly for your own short videos), a break length for each column, over-length warnings as alerts, where and how many breaks go inside a programme, and a preview: a proportional bar (hidden from screen readers) beside the numbered text legend that says all of it.
- `breakpreview.py`: the preview is worked out with the stream's own rules (`schedule.resolve_column`, `schedule.trim`), not a copy of them. `studio/test/fixtures/break_preview.json` is read by the Python tests and by the front end tests, so what the studio draws is what the stream plays.
- API: reads `schedule/<channel>`, `guide/<channel>`, `breaks/<channel>` and `search/<words>`; changes `grid` (the old grid page's own operations) and `breakgrid` (the old break page's own operation), and the `channel` change takes `place_how`, `breaks_per_30` and `breaks_per_film`. The older pages and the studio read and write the same files.
- Tests: `tests/test_tv_station_p3.py` (13), 14 more front end tests, 60 more checks in `tools/tv_a11y/studio.mjs`. Seven help articles for the studio (phases 2 and 3) in `help/use/`, with 21 pictures defined in `tools/help_screenshots/shots.json` (owed: taken once before the release).

### Not yet
- Undo goes back one step, as the older grid page does (one saved copy). A longer stack needs the grid file to keep a list of steps.
- The week grid does not make a suggested week from here: the older page does.

## Built for 1.0.0 (TV channel replacement, phase 2, DASH-699; released in 1.0.0)

### Added
- The studio at `/t/<token>/studio`: a small Preact front end (`studio/`, built by CI and by `tools/tv_studio_build.sh`; the image holds only `studio.js` and `studio.css`, no Node). Five areas: Networks and channels and Station settings are built; Schedule, Broadcast packs and Media library say they move here in a later phase and link the older pages, which work as before.
- A collapsible workspace tree (a nav, `aria-expanded`, `aria-controls`, `aria-current`, never a menu) and the Channel editor with Line-up and timing (order, start time, New, Repeat or Auto for each programme or series), Branding and overlays, Animations and bumpers (today's choices) and Breaks (today's two choices; the grid editor is phase 3). Each setting shows where it comes from on a chip (Pack default, Station or Network default, Channel override) with a Reset that names the setting.
- The Network defaults editor and "Add a network" (the network level stays out of sight until a second network exists), Station settings (the 26 moved settings, and the 8 that stay in Starboard listed with how to change them), a sticky 16:9 preview made of the design system's preview stage (a still; the corner buttons place the logo), and Display preferences (light, dark, high contrast, text size, spacing, motion, shadows) kept in the browser.
- API reads for the studio: `fields`, `network/<id>`, `settings`, `programmes/<channel>`; the channel read carries its name and timing; one more change, `channel` (order, start_on, break_seconds, mid_break_seconds).
- Tests: 16 front end tests (`node build.mjs --test`), `tests/test_tv_station_studio.py` (API, words, update), `tools/tv_a11y/studio.mjs` (axe in light, dark, two high contrast looks and forced colours at 1280 and 1024 wide, reading order, Tab walk, focus after actions, live regions, Label in Name, unique names, 44px, the narrow notice), `tools/tv_update_check.py` (Starboard's own update keeps the moved settings' stored values).

### Changed
- `ds-tokens.css` and `ds-components.css` are synced from the design system's `tv-additions` branch (preview stage, inheritance row, side tree, desktop notice and the TV parts).
- Dockerfile: a build stage for the studio that is not shipped.

## Built for 1.0.0 (TV channel replacement, phase 1, DASH-699; released in 1.0.0)

### Added
- Networks (the Network tier stays hidden until a second network exists): the station file is now schema 2, with a `networks` list (one network, made from the station, with its default pack and its defaults) and a `network` on every channel. A channel keeps only what it sets, so it follows its network and then its pack.
- A resolver (`inherit.py`) that gives every value a channel is drawn with, and where it came from (channel, network or pack). It gives exactly the values 0.21.0 gave: a golden test checks every channel of eight real-shaped stations (empty, no channels, one, many, own settings, station animation, hand-off pack, example pack) against a copy of the old code, with three sets of Starboard settings (defaults, changed, odd values) and with and without a pack.
- A backup and a way back: at the first start the station file and every schedule grid are copied to `backups/schema1-<date and time>/` before anything changes (nothing is ever deleted by the plug-in). The new file keeps every old key, so 0.21.0 can still read it. `migrate.revert` (the studio API's `revert`) puts the backup back and keeps what it replaced in `backups/schema2-...`. A damaged station file is not touched, and a copy is kept. Stopping half way is safe: the next start finishes it with the same backup.
- Each programme can be marked New, Repeat or Auto (data and logic only; the pages come later): on a grid slot (`set_flag` in the grid's changes, kept as `flag`), and on a channel's automatic line-up (`flags`, by programme or series). Auto follows the premiere date, as before. The guide (`<new/>` and `<previously-shown/>`), the New or Repeat label, the lists and the promo order all use it.
- A JSON API for the later studio (`/t/<token>/studio/api/`): `model`, `channel/<id>` (every value with its origin), `migration`, and one `op` route for setting and resetting values, adding, renaming, removing and choosing networks and packs, moving a channel, flags, going back and bringing the settings up to date again.

### Changed
- 26 settings moved out of Starboard's settings into the station file (the first network's defaults): the 14 `dog_*` (corner logo, straps, cards), the 10 `promo_*` (trailers), Copy plain and Leave out 3D. Only a value that differs from its default is stored. The eight that Starboard needs stay in its settings: station name, language, picture quality, address, channels playing at once, stop after, first channel number, guide days. The first start reads Starboard's old values once and copies them. Until the studio comes (a later phase) they are changed through the API.
- `dog.resolve` now shares its last step (`dog.finish`) with the new resolver; its answers are unchanged.
- Measured (many-channel station, 12 channels, this computer): resident memory after start 35.4 MB to 36.5 MB, start-up processor time 226 ms to 242 ms, one settings read 32 to 65 microseconds, one channel's options 73 to 168 microseconds. Nothing runs in the background that did not before.


## 0.21.2 (never released: its changes are in 1.0.0)

### Security
- File paths built from a name that arrives in a request, an upload or a zip (a channel, kit, pack or music volume, a file added to a kit) are now resolved and kept inside the folder they belong to, in one shared check (safepath.py). A name that tries to leave its folder is refused. Names that were valid before work exactly as they did.
- The file name sent with a download is always one of the fixed names, never text from the request.

## 0.21.1 (9 December 2026)

### Changed
- Safer requests: it refuses a request that is too large or has a bad length, and a sender that stalls cannot hold it up. Its base image is pinned to an exact version.
- Matches the design system again: it uses the latest shared styles (the copy button, 24 pixel tick boxes, a clearer focus ring on tables, controls that stay in proportion at large text, Soft dark and a print rule).

## 0.21.0 (30 November 2026)

### Added
- Packs ready to use (DASH-640, owner, 28 November 2026): a pack another plug-in, such as Online sources, left in the shared tv-pack hand-off folder is listed on Branding under Packs ready to use, with the start of its LICENCE.txt. Turn it on to copy it out of the folder, check it exactly like an upload (the same size, file and zip-bomb limits, loudness step and flash guard) and use it for the station. It leaves the folder only after it is installed, and Remove takes it out without using it.
- The folder is read only when the page is drawn or a button is pressed. Links, files that do not end in .zip, names starting with a dot (half-written files) and files over 60 MB are ignored.
- Needs Starboard 0.41.0 or later (plug-in API 1.25): the manifest asks for the permission handoff:receive and the volume handoff/tv-pack:receive. An older Starboard refuses to install this version.

## 0.20.0 (30 November 2026)

### Added
- The music pool format (DASH-666, owner, 28 November 2026): a pool volume is a zip of pool.json (each track's title, maker, length, tags, licence, exact credit line, source link and hash), LICENCE.txt (each credit word for word) and tracks/<hash>.m4a. pool.py checks it (pool.check), installs it into /data/music-pool with each track kept once by its hash, lists it and removes a volume (never while a channel uses one of its tracks).
- pool.check refuses a track with no credit line, no source link, a licence that is not on the allowed list (the style library's list: MIT, Apache-2.0, BSD, ISC, CC0, Unlicense, CC BY 3.0 and 4.0, OFL), a hash that does not match its file, a length outside 30 to 60 seconds, a credit that is not in LICENCE.txt word for word, or tags outside the fixed words. A volume holds at most 40 tracks and 25 MB; the pool at most 200 tracks and 160 MB.
- tools/build_music_pool.py builds the volumes from a catalogue of downloaded tracks: a part of 30 to 60 seconds, AAC at 128 kbps, brought to -23 LUFS with a true peak at or below -1 dBTP (measured again after encoding), named by hash, with its tags. It leaves out a licence that is not allowed, an unknown licence and a maker whose licence is in doubt, and says why in build-report.json.
- Music for your channel (DASH-667, owner, 28 November 2026): a page of the plug-in's own (music.html, music.js, music.css, at /t/token/music) built from the design system's wizard classes, for a computer screen. Four steps: what the music is for (a short title clip, or coming-up trailers), choose a track (this pack's own music and its suggested tracks first, each with mood, tempo, length, a Loops tag, its credit line and a Play button; then Browse all tracks with filters for mood, tempo and loops, and a count read out), choose the part of the track, and Check your answers.
- The part of a track for a short title clip (trim.py): From and To in minutes and seconds, whole seconds, for every short title clip of the pack or for one. The design's messages in the GOV.UK pattern (an error summary that takes focus, the same words under the field, what to do rather than what went wrong): both given, the form, From and To inside the track, From before To, at least 2 seconds, no longer than the clip. A waveform shows the part (with a text alternative), two sliders and two text fields stay in step, and Play the chosen part plays only that part with the fades.
- It is cut once, when you save: one short FFmpeg job, one thread, lowest priority, audio only, 0.25 s fade in and 0.5 s fade out, the loudness of the part brought to -23 LUFS, as long as the clip, kept in /data/music-pool/cuts named by a hash of everything that went into it. The stream plays that file in place of the sound in the clip. Nothing is cut while a channel plays. A part shorter than the clip fades out and stays quiet, or repeats (a 0.1 s blend at each join) when the clip is at most five times as long as the part. Bumpers stay silent and trailers keep the whole track, as before.
- Coming-up trailers may use tracks from the pool (the whole track, looped as before), up to 10 for a channel, with the channel's own uploads and the pack's music.
- Export with the music I use: a copy of the channel's branding with only the tracks used (at most 20 music files), the chosen part baked into each short title clip's sound (the picture is copied), every credit written word for word into LICENCE.txt and kit.json with the change line, and the suggested tracks listed as not included. A track with no known licence, a licence off the allowed list or no credit line is left out, and the page says which and why. The original pack is not touched.
- Music credits page (at /t/token/music/credits, and as plain text at /music/credits.txt): each track in use once, where it is used, its credit and its change lines, with Copy buttons.
- Pool volumes are added on the page (a zip of up to 60 MB, checked first) and removed there, never while a channel uses one of their tracks.
- A pack's kit.json may carry music (kit 2): its own bed's credit, up to 10 suggested tracks by reference with their credit text, and the uses of an export. pack.json and its schema are unchanged, so every pack stays valid on older plug-ins; a pack that suggests a track the pool does not hold shows it as Not installed. kit.json and LICENCE.txt are now kept when a pack is installed (they were dropped), so the page can read the suggestions.
- A Music group on the Branding page links to the page and the credits.
- tools/tv_a11y.sh now checks the music pages with axe (1280 and 1024 wide, light, dark and forced colours) and walks the chooser by keyboard.

## 0.19.0 (published 30 November 2026, with 0.20.0)

### Added
- Shows at set times (DASH-649, owner, 28 November 2026): a rules list, "Harbour lights, Monday to Friday at 19:00, 2 episodes", on a page of the plug-in's own (times.html, times.js, times.css, at /t/token/times). It adds and removes whole rules: all of a rule or none, and a clash is a sentence naming the show it would run into.
- The rules are read from the week grid (grid.rules, grid.add_rule, grid.remove_rule) and never stored, so there is nothing to migrate: every grid made before shows as rules, and a grid made by hand and a rule are the same slots.
- A row "Shows at set times" on each channel's What plays when card and in What plays when, with the rules in words and a link to the page.
- tools/tv_a11y.sh checks the plug-in's own pages with axe in light, dark and forced colours at 1280 and 1024 wide, and walks Shows at set times by keyboard.
- The page says "This page is for a computer screen. It is not made for phones." on a narrow screen.

### Changed
- What plays when lists Shows at set times first. The week grid is under More: plan every slot on a grid, and works as before.
- The Dockerfile copies styles.py and the new page files. (0.12.0 left styles.py out, which would have stopped the image building. A test now checks every module and page is copied.)

## 0.18.0 (published 30 November 2026, with 0.20.0)

### Changed
- Branding page (DASH-648, owner, 28 November 2026): one choice, Plain, Example TV or My own branding, then the upload and downloads under My own branding, the last check, the logo in the corner with a preview frame link, the coming-up trailers kept and each channel's branding.
- Plain is no station pack, Example TV is the example pack, and My own branding is the uploaded zip, which stays in its folder while another is chosen. The pack file format, its schema and the template are unchanged.
- The Try the example pack row is replaced by the choice. POST /pack with {"action": "toggle", "id": "example"} still answers as before.
- Migration: nothing is moved. A station on the example shows Example TV, one with an uploaded zip shows My own branding, and one with neither shows Plain.
- Not done: the corner, size and clock cannot be changed on this page, because Starboard keeps them as plain settings that a plug-in page cannot write. The preview is a link to one frame the plug-in already draws; it makes no video.

## 0.17.1 (published 30 November 2026, with 0.20.0)

### Changed
- Station and streaming simplified (DASH-647, owner, 28 November 2026): the Station tab leads with Station name, Language, Picture quality, Channels playing at once and Stop a channel when nobody is watching. The rest follow, and each says you can leave it as it is.
- Plainer labels and hints: Picture quality is Lighter (720p) or Sharper (1080p); the Language hint is shorter. Keys, values and defaults are unchanged.
- Not done: folding the other six under More. Starboard draws a plug-in's plain settings in the order given and has no way to fold some of them, so this needs a Starboard change (a show-more switch for settings).

## 0.17.0 (published 30 November 2026, with 0.20.0)

### Changed
- A shorter channel page (DASH-646, owner, 28 November 2026): four cards (Name and number, What it shows, What plays between programmes, What plays when) and a sub menu called More. About 20 rows show on an open channel, down from 76, and the page is about a third as tall.
- More holds Breaks, one by one (the old break rows), Next 24 hours, Corner logo and branding, Animation, Waiting screen and coming-up trailers, and Played on this channel. The sub menu is channel~more, and replaces channel~breaks from 0.12.0.
- Plan the week for me moved to What plays when. Every row keeps its id, so nothing a person saved is touched.

## 0.16.0 (published 30 November 2026, with 0.20.0)

### Added
- Break styles (DASH-644, owner, 28 November 2026): Quiet (1 minute, up to 2), Classic TV (2 minutes, up to 3 and one short video of your own) and Busy (5 minutes, up to 6, a short video of your own and trailers of the channel's films), in styles.py. A style sets only the break values a channel already has, so the plan is made by the code it always used.
- Station break style in What plays between programmes, and a channel's own style in words: Break style on the card says Uses the station style: Classic TV, a style of its own, or Your own settings.
- Use the station style is a choice on the channel. A channel that moves off Your own settings keeps its values, and Your own settings brings them back.
- A new channel uses the station style from the start.

### Changed
- The old break rows are under More about breaks, a sub menu of the channel (id channel~breaks). A partial answer for a channel now covers that sub menu too.
- Migration: a channel saved before 0.12.0 has no style. It uses the station style when it never changed a break setting and has Your own settings when it did. Reading a style writes nothing, and no value changes until you choose a style.
- Tests for the styles, the migration and the sub menu are in tests/test_tv_station_styles.py.
- The break length of Classic TV is 2 minutes, not about 1 minute: Quiet is 1 minute. A decision for the owner: the numbers are in styles.py.

## 0.15.0 (published 30 November 2026, with 0.20.0)

### Changed
- Fewer tabs (DASH-643, owner, 28 November 2026): the settings go from 15 tabs to Channels, What plays between programmes, What plays when, Branding and Station, plus one tab of settings for the logo, title bars and trailers, and Actions.
- Streaming is part of Station. The Guide is a menu in What plays when. Break layouts and File lists are menus in What plays between programmes. Animation is a menu in Branding.
- The plug-in's own pages answer as before at their old paths, and each change made in a menu is answered with the page that holds it. Row ids in a menu have a prefix (layouts~, files~, guide~ and anim~).
- The Logo, title bars and trailers tab is not folded into Branding because Starboard draws a plug-in's plain settings as tabs of their own, and a page of the plug-in's cannot change them. This needs a Starboard change to fold.
- Every setting keeps its key and its saved value, so nothing needs to move. Tests check that no key is lost.

## 0.14.1 (published 30 November 2026, with 0.20.0)

### Changed
- What plays between programmes (DASH-642, owner, 28 November 2026): the page that was Idents, clips and music lists short title clips, clips, music, the waiting screen, then your own short videos, public messages and background loops, in that order.
- The group called Add is gone: each group has its own Add row, with the same row ids, and a one-sentence hint.
- The hint on each upload says what to upload. It no longer says "Choose a file: names are not used here".

### Added
- Use the example files, on a page with nothing added yet: it uses the example branding (short title clips, a logo with music, a Coming up next card) and can be stopped again.
- Advanced is called More here, because the content rules do not allow the word advanced.

## 0.14.0 (published 30 November 2026, with 0.20.0)

### Changed
- Plain words for the television terms (DASH-641, owner, 28 November 2026): Short title clips (idents), Coming-up trailers (promos), Waiting screen (holding slide), Branding (broadcast pack), Title bars (straps), Corner logo (on-screen logo), Public messages (PSAs), Your own short videos (adverts and extra videos), Break layouts (break grids) and Plan the week for me (Create initial schedule).
- The break layouts' items and their Fit choice have plain names too: Fill the time exactly, and Same time every weekday for Stripe.
- Settings keys, saved channels and layouts are unchanged: only the words people read changed.
- The help and README use the same words, and the help checker accepts "waiting screen" as the name of the television picture.

### Added
- A one-time explainer on each page says what a new word means and what TV people call it (explain.py). Dismiss it once and it stays away on every page, and what was dismissed is kept as a short list in the station's state.
- Tests for the words in the manifest (no trade word, no em dash, no contraction) and for the explainers (tests/test_tv_station_words.py).

## 0.13.3 (published 30 November 2026, with 0.20.0)

### Added
- Lottie import (DASH-639): in Import a kit, a Lottie animation (JSON, up to 1 MB) can be a short title clip or a bumper.
- The JSON is checked before anything is drawn: size, no expressions, no links or embedded files, no pictures, text or sound, shapes only, at most 1920 by 1080, 0.5 to 10 seconds, at most 60 frames a second and 60 layers.
- The animation's most used colour becomes the main colour and every other colour the second colour. The channel's name is drawn over a short title clip. rlottie draws the frames and FFmpeg (one thread, lowest priority) encodes them.
- The image now holds Pillow and rlottie-python 1.3.8 (a ready-built wheel only, nothing built; a platform with no wheel says Lottie files are not used in this image). About 8 MB more.
- Measured in the plug-in's image under the container's limits: a 6 second 1920 by 1080 animation took 12 seconds and 222 MB over a colour (see lottie.py for the figures and the pull request for the table).
- Tests: tests/test_tv_station_lottie.py.

## 0.13.2 (28 November 2026)

### Changed
- Turn on and turn off: the text and the help pages now say turn on and turn off. How it works has not changed.

## 0.13.1 (published 30 November 2026, with 0.20.0)

### Added
- Make a style here (DASH-632): on Choose a style for my channel, the first question is now How do you want to start? with Make a style here (recommended) and Import a kit.
- Five style recipes (Clean, Evening, Retro, Bold, Plain). A recipe is data in recipes.py: how the name arrives and what is drawn with it.
- Each style makes 4 short title clips (5 to 6 seconds), 2 bumpers (1.5 seconds, silent), the Coming up next card background and the coming-up trailer background (both pictures), and the on-screen logo, from a name, two colours and an optional logo PNG.
- A picture of a title clip, the card and a bumper is drawn first and changes with every choice. Only then is video made.
- The words are black or white, at least 72 pixels tall, inside the title safe area, and a colour they sit on is made darker or lighter in small steps until they reach 7 to 1. Nothing moves faster than a 0.5 second fade or a 1 second slide, so nothing flashes. A Make the clips with no movement choice holds every clip still.
- One FFmpeg thread with a short look-ahead, one job at a time, the lowest priority, and a stop at once when a channel starts to play.
- The pack carries LICENCE.txt (MIT, the plug-in's own recipes) and a kit.json that names the style.
- The copy of the design system's components (ds-components.css) is current, with its new wizard parts.
- Tests: tests/test_tv_station_recipes.py.

## 0.13.0 (published 30 November 2026, with 0.20.0)

### Added
- Choose a style for my channel (DASH-631): a page of the plug-in's own, for a computer, in Settings. It is a wizard built from the design system's wizard (ds-components.css).
- Import a kit: add Canva, Figma, Descript or other exported videos, pictures and sounds, or a zip of them. Say what each file is, and say where each came from.
- Each file is read with ffprobe, so a picture renamed .mp4 is refused. SVG is refused. Files are copied without their metadata, and nothing in them is run.
- A still picture used as a short title clip becomes a 5 second clip that fades in and out (2 seconds for a bumper), made with one FFmpeg thread at the lowest priority, one job at a time, and never while a channel is watched.
- The branding is checked with the same strict pack checks as an uploaded pack. A zip that is already a pack goes straight to the licence step.
- LICENCE.txt and kit.json are written into the branding. kit.json (a name, two colours and where each file came from) can be added in a zip to fill in the answers. pack.py ignores kit.json, as it does LICENCE.txt.
- Flash guard (DASH-633): a plain warning when a clip made, added or imported flashes more than 3 times in one second, in the whole picture or in one quarter of it. It never stops a clip being used. It reads the first 90 seconds at 16 by 9 pixels, one thread.
- It runs in the pack check, on Add on Idents, clips and music, and in the new page. The existing -23 LUFS step is unchanged and has tests.
- Tests: tests/test_tv_station_flash.py (flash guard, loudness) and tests/test_tv_station_kit.py (import a kit, the page).
- Not done: Make a style here (DASH-632) and Lottie import (DASH-634), which follow. A waiting screen is not a pack part, so a kit cannot hold one.

## 0.9.0 (published 27 November 2026, with 0.9.1)

### Added
- Fit for Adverts (DASH-549): in both grids, Times shown for Adverts can be Fit, which adds whole adverts until the break is full.
- The other items keep their counts and places when Fit adds adverts.
- Fit shows each advert once at most, and the order turns by one each break so every advert goes first over a day.
- Nothing is cut short and nothing runs past the start, and the holding countdown or Back soon takes whatever time is left.
- Break length for each column (DASH-549): each column has Automatic or 2 to 30 minutes, saved as lengths[], and grids saved before are Automatic.
- Between programmes, Automatic is the gap, and a set length limits what plays besides the countdown or the cards.
- Inside programmes, Automatic is the channel's longest break, and a set length replaces it as far as the programme has room.
- A column whose items need more than its break length says so in a sentence that is read out with the change.
- The plan still ends on the start: promos go first, then adverts, then bumpers, and an ident last.
- Tests cover many advert lengths and break lengths, including none, one very long advert and fixed items that overrun (tests/test_tv_station_090.py).
- File lists (DASH-546): a page of the plug-in's own (Settings, File lists) lists every ident, promo clip, advert and PSA.
- You can search by name, and filter by kind, by channel, or by This channel, All channels or Not used by any channel.
- You can also filter by too short or too long, and with or without sound.
- You can sort by name, length, date added or size, either way, with 50 rows a page and never more.
- Ticks last across pages, and Add to or Remove from a channel works on all ticked files in one change.
- Each row says where a file is kept and which channels play it, and a file is never deleted.
- Axe, reading order and keyboard were checked, and the help has pictures.
- Not done: a picture or first frame, which needs thumbnails.
- Not done: times played and last played, as the plug-in does not count plays of a clip yet.
- PSA (DASH-545): the grids have a new item, PSA, with a number of times, beside Bumper, Promo and Adverts.
- A PSA has its own lists, the station's and each channel's, with a PSAs choice for each channel.
- You add a PSA by upload, and the plug-in checks it is a real video with a length and a sound track.
- Not done: a file picker for the server's folders, as the plug-in has only its own data folder and needs a mount (DECISIONS-WAITING).
- Not done: levelling.

### Fixed
- The holding countdown and Back soon count what comes after them (DASH-550).
- In the grids the clock already ran to the programme's start.
- In the classic breaks the countdown reached 0:00 before the ident and the closing bumper.
- Both now carry the time to the start or return, whatever bumper, promo, ident, adverts, other channel promo or Coming soon promo follows.
- The slide ends early by the length of what follows.
- A clip whose length cannot be read now gets the length last seen for it.
- That length is kept in lengths.json, a few hundred bytes, and the log says so once.

## 0.8.0 (published 27 November 2026, with 0.9.1)

### Added
- Break grids (DASH-537): each channel has two grids, In between programmes and Breaks, listed on a new Break grids page in the settings.
- The grids open on the plug-in's own page, also linked from each channel's Breaks card.
- Each grid has a mode: Random, Sequence, Day of week, or Morning, afternoon and evening.
- Random has 1 to 7 columns and picks one at random, and Sequence has 1 to 7 columns used in turn.
- Day of week has Monday to Sunday, and Morning, afternoon and evening has 3 columns.
- Columns a mode does not use are kept, so changing the mode loses nothing.
- The items are Bumper, Promo (a promo, trailer or clip), Adverts (an extra video) and Ident.
- The other items are Other channel promo, Coming soon promo, Holding countdown and Back soon.
- Each item but the last two is shown 1 to 6 times, and none repeats a clip within a break.
- Holding countdown counts to the next programme's start, through any promo or ident after it.
- A column has one holding item at most, and without one, cards or a slate fill the time before the idents.
- Dragging is one of three ways.
- Space or Enter picks an item up, the arrows choose the column and place, and Space or Enter drops it.
- Escape cancels, and a status line says each step.
- Buttons do the same: Add to, Move up, Move down, Move to and Remove.
- The grids have 44 pixel targets, visible focus, reduced motion, forced colours, phone width and 175% text.
- A channel that has not changed its grids plays exactly as before.
- Its settings (Promos and clips in each break, Extra videos, Holding slide) show as the starting grid.
- Nothing is saved until a change is made, and Use the standard order again takes a grid back to that.
- Where breaks go inside a programme (DASH-538): each channel's Breaks card has At silence, At set times or At the end of a scene.
- At silence works as before: Jellyfin's Commercial markers first, else quiet moments with a black picture preferred.
- At the end of a scene snaps each set time to the nearest change of scene.
- The card also has Breaks in each 30 minutes and Breaks in a film, both Automatic as before.
- The search runs once for each programme in the quiet hours.
- It is kept as a short list of candidate places in breaks.json (about 100 bytes).
- Choosing among the places and the number is arithmetic at planning time, so changing a setting needs no new search.
- FFmpeg is never run while a channel streams.
- A break with no place found goes to its set time.
- A programme not searched yet has none until the next quiet hour, except At set times.
- Scene ends are found from the key frames only, which cost a thirtieth of decoding every frame.
- Measured on a made-up 30 minute 640 by 360 programme: At silence took 7.7 processor seconds (10.6 seconds).
- The end of a scene took 2.1 (3.0), once for each programme, and a full decode for scenes took 68.7.
- Manual marks (DASH-539, later) have a place in breaks.json ("manual"), and when a programme has any they are its breaks.
- There is no screen for manual marks yet.

## 0.7.0 (published 27 November 2026, with 0.9.1)

### Added
- Audio description on promos (DASH-509): a setting in Promos that is not active unless you activate it.
- A promo is clips, music and words on screen, so a blind viewer heard only music.
- With it active, a voice says the promo's words in reading order: Coming soon, the title, the episode, the day and time, and the channel.
- It then says the first sentence of the programme's description when the promo is long enough.
- The time is said as a time ("21 o'clock"), in the station's language.
- The voice is mixed into the promo's one sound track, as a channel's stream carries one.
- It starts in the promo's first second and ends before the closing fade.
- The music and the programme's sound fall to about a third while it speaks and rise again after it.
- eSpeak NG makes the voice on your server, in the image, and nothing is sent anywhere.
- There is a voice for each of the ten languages.
- Each promo takes about 0.03 processor seconds and 13 MB of memory (measured in the image), in the quiet hours when it is made.
- The image is about 6 MB larger (68.9 MB to 74.9 MB unpacked on amd64).
- A programme with an audio description sound track plays that track in its clips, in the station's language when there is one.
- The plug-in reads the track's name as the Audio description plug-ins do, such as "English (Audio Description)" or "AD".
- The line-up learns which programmes have one the next time it is read from Jellyfin, by itself each night.
- Activating or deactivating it makes each channel's promos again in the next quiet hours.
- Left as it is, every promo is kept and nothing changes.

## 0.6.0 (21 November 2026)

### Added
- Language is a station setting, English unless changed.
- It offers English, Français (French), Deutsch (German), Español (Spanish), Italiano (Italian), Português (Portuguese), Nederlands (Dutch), Svenska (Swedish), Dansk (Danish) and Norsk bokmål (Norwegian).
- It changes the words on the picture and in the guide, the sound track, and titles and descriptions.
- The words on the picture and in the guide change: the programme's name strap with its series and episode, and Up next at a time.
- They also cover the Coming up next and Later on cards, the day and time, and the New, Repeat and Live label.
- They cover Coming soon on promos, and Back soon and the countdown on the holding slide.
- Day and month names come from the plug-in's own tables, never from the server's locale, and the clock stays 24-hour.
- In English every word is exactly as before.
- The plug-in's own pages stay in English, as Starboard does.
- A programme whose file has more than one sound track plays the first in the station's language, else its default track as before.
- This works for Jellyfin's ISO 639-2 codes, such as fre or fra, ger or deu, on channels and in the clips of promos.
- A line-up read before 0.6.0 knows each track's language from its next read (the nightly refresh, or Read the channels from Jellyfin again).
- Jellyfin keeps one language of titles for each library and cannot be asked for another.
- Its remote search can ask the film database (TMDB) by the item's own provider ids, without changing anything in Jellyfin.
- For a language other than English, the plug-in asks for a film's title and description, and a series' name.
- It asks only for programmes about to be shown.
- That means the next 3 hours of a channel being watched, the guide's days in the nightly refresh, and a promo being made.
- It asks for at most 60 an hour, each once, and keeps them in titles.json in the plug-in's folder per item and language.
- Anything with no answer keeps Jellyfin's own text and is asked for again after 7 days.
- Jellyfin has no remote search for episodes, so an episode's own name and plot stay as Jellyfin has them.
- Setting the library's preferred download language in Jellyfin gives those too.
- A change of language makes each channel's promos again in the next quiet hours, with the new words.
- English promos made before 0.6.0 are kept.

### Fixed
- The line the plug-in writes in its log as it starts said 0.5.6 in 0.5.7, and it now gives the right version.

## 0.5.7 (21 November 2026)

### Fixed
- Moving a programme on the schedule grid with the keyboard (owner, 21 November 2026: "Does focus stay on the show, and does the screen reader announce the new time?"): after Move 15 minutes earlier, Move 15 minutes later or Move to, focus went back to the programme at its old time for a moment before its new time, so a screen reader read out the old time first. The actions now stay open, the button busy, until the move is saved, then focus goes straight to the programme at its new time, and the new time is said. When a move cannot be made, such as one that would run into another programme, focus goes back to the programme where it was and the reason is said once the actions have closed.

## 0.5.6 (20 November 2026)

### Changed
- Busy buttons on the schedule grid (DASH-493, the waiting standard): a button that asks the plug-in, such as Suggest a week, Save the draft or Undo, shows a turning ring before its words while it works, after 150 ms so a quick answer never flashes it. With less motion asked for, the ring fades instead of turning.

## 0.5.5 (19 November 2026)

### Added
- Leave out 3D films (owner, 19 November 2026: "I dont want any 3d films as it plays as 2 images"), Yes unless changed: a film Jellyfin marks as 3D, or whose file name says 3D (3D, SBS, HSBS, HOU and the like), is left out of every channel's line-up when it is read. As some 3D films are named like any film (the owner's Cloudy with a Chance of Meatballs was), a new quiet-hours job, Check films for 3D, also checks each film on the channels once: two frames, at 30% and 60%, compared half against half for two pictures side by side or one over the other, at the lowest priority and never while anyone is watching (it stops at once when someone starts). What it finds is kept in three_d.json, and a channel with a film found to be 3D is read again, so the film is left out. Reading a channel says how many 3D films were left out.

### Fixed
- Read the channels from Jellyfin again (and the nightly refresh) now brings each programme's details up to date even when the line-up has the same programmes: which sound track it plays (the 0.5.4 fix reaches line-ups read before it), its title, episode, plot and pictures. What the timing rests on (each programme's id, length, series and kind) is never changed this way, so the schedule stays exactly as it was. Before, a line-up with the same programmes was kept as it was.

## 0.5.4 (19 November 2026)

### Fixed
- A programme with an external subtitle file showed only the fallback card, the station's and channel's names (owner, 19 November 2026: "Late ink just shows a card with the words T-Rex TV - late ink on it"). The plug-in mapped the programme's sound by Jellyfin's stream Index, which counts external files such as an .srt beside the video (often as 0), so in a file with an embedded subtitle FFmpeg was asked to use a subtitle as sound and stopped ("Encoder not found"), and every try fell back to the card. The sound is now mapped as the default track's place among the file's own sound tracks (0:a:N), for programmes and for clips from Jellyfin. Line-ups read before 0.5.4 use the first sound track until they are read again (the daily refresh, or Read the channels from Jellyfin again).

## 0.5.3 (19 November 2026)

### Fixed
- A broadcast pack's logo was refused as having no transparent parts when the check could not run, because the plug-in was busy (FFmpeg did not start). The check now tries again up to three times, and if it still cannot run it says the logo could not be read at the moment and to upload the pack again in a minute.

## 0.5.2 (19 November 2026)

### Added
- The station's logo on promos (owner, 19 November 2026: "I want the T-Rex TV logo to also show somewhere in the promos"): a promo made with a channel's own pack, or a plain design, shows the station pack's logo/dog.png small in the top right corner (an eighth of the width, inside the title safe area, above the clip area), fading in with the clips. Promos made with the station's own pack carry it already, so they are unchanged. Show the station's logo on promos (Yes unless changed) turns it off. Promos already made keep their look until they are replaced.

## 0.5.1 (19 November 2026)

### Fixed
- A channel's promos are made again when its broadcast pack changes. Each promo now records the design it was made with (the pack, and when it was checked, or the plain colour); one made with a design the channel no longer uses is not shown in any break, and is removed and made again in the next quiet hour. Before, a promo made minutes before a new pack arrived kept the old pack's look for up to two days. Promos made before 0.5.1 are kept.

## 0.5.0 (19 November 2026)

### Added
- Promos and clips in each break (owner, 19 November 2026: "up to 2, 3, 4 or 6 promos and clips per break; the holding slide fills the rest"): a choice on each channel's Breaks card, Up to 3 unless changed. Each promo, trailer and clip plays once at most in a break, in a random order, where a long break repeated the same few until it was full.
- Extra videos (owner: "an additional space to upload custom video to fit in after the promos ... as many additional videos as I want and it plays at random"): upload videos of up to 10 minutes and 90 MB for the station (Idents, clips and music) or for one channel (its Breaks card), as many as you like. One plays at random after the promos in each break when it fits. Extra videos on each channel chooses this channel's, the station's, both or none.

### Changed
- A break between programmes (owner: "New program would play bumper, promos, holding slide, ident"): a bumper, the promos and clips, an extra video, the holding slide (or cards, or a slate), and the ident with its music immediately before the new programme. The closing bumper of 0.4.0 is gone.
- A break inside a programme (owner: "Breaks should play bumper, promos, holding slide, bumper. Not an ident"): a bumper, the promos and clips, an extra video, the holding slide with Back soon for the rest of its time (No words when the slide has none), and a bumper. Without a holding slide it is as long as what plays.

## 0.4.0 (19 November 2026)

### Added
- Bumpers (owner, 19 November 2026: "a very short version of the ident but with no music"): a broadcast pack may have bumpers/bumper01.mp4 and on, 0.5 to 10 seconds, up to 20, in pack.json and pack.schema.json as "bumpers". One opens and one closes every break; any sound in them is not played.
- Breaks inside programmes (owner: "use the video to guess where the break would be"): Breaks inside programmes on a channel's Breaks card, Off unless chosen, or up to 1, 2 or 3 minutes each. A new quiet-hours job, Find breaks inside programmes, looks at the programmes each such channel airs in the next 48 hours, once each: Jellyfin's Commercial media segments first, else FFmpeg listens to the sound alone for silences and checks 3 seconds of a small picture round each of the 12 longest for a black frame. Points between 20% and 85% of the running time, 8 minutes apart, at most 1, 2 or 3 by length, nearest to even spacing. Kept in breaks.json. Each break inside is a bumper, trailers or promos that fit, and a bumper, and is left out when nothing fits; its time comes from the end break, so the schedule never moves. The programme is played in parts, each starting where the last stopped.

### Changed
- A break's order (owner: "It should play at the start and end of the break only. The Ident should just play before the program"): a bumper, trailers, clips and promos, the holding slide (or cards, or a slate), a bumper, then one ident with its music immediately before the next programme. When a break is short the ident comes first, then the bumpers. The logo with music no longer opens the break; it plays before the programme when there are no idents.
- A transition plays at every cut between a programme, or a part of it, and a break.
## 0.3.2 (19 November 2026)

### Added
- Create initial schedule (owner, 19 November 2026): a button on a channel's What it shows card, with the hours to fill (Weekdays 18:00 to 23:00, weekends 12:00 to 23:00 unless changed). It makes a week from the channel's own series and films, in its order and whether watched or not: series one after another on weekdays, each the next episode every day, and films at the weekend. The week is kept as the schedule grid's unsaved suggestion, so a saved grid stays as it is until the new one is saved; the row links to the grid.
- This channel's line-up, a new choice in Suggest a schedule on the grid page, does the same from the grid.

## 0.3.1 (19 November 2026)

### Changed
- Preview a frame of a Coming up next card or a promo is taken 1.5 seconds into the pack's background video, where it took the first frame, so a background that opens with a movement (such as the T-Rex TV pack's bands sweeping off) shows as it rests. Streams are unchanged.

## 0.3.0 (19 November 2026)

### Added
- Animation on and off (owner, 19 November 2026): the Coming up next and Later cards, the straps, the on-screen logo, the clock, the New, Repeat or Live label and the words on the holding slide each come on and go off with None, Fade, Slide from the left, the right or the bottom, Wipe or Grow, at Quick (0.3 seconds), Normal (0.6) or Slow (1). Chosen on the new Animation page for every channel, or on a channel's Animation card. Each thing is drawn on a small layer of its own and moved by FFmpeg's overlay with expressions of t, faded with the fade filter, wiped with a moving crop and grown with a scale, so None draws exactly as before and timing stays inside each thing's own time.
- A Preview for each animation: a few seconds as MP4, drawn with the choices saved, over a made-up picture, in a new tab.
- Broadcast packs: an optional animation part in pack.json and pack.schema.json, in the template, its README and the placement guides. The settings come first when chosen.
- What each channel has played (owner, 19 November 2026): for each episode and film, when it was on and how many seconds were streamed to someone watching, in a small file for each channel (the newest 5,000, written about once a minute while it plays). An episode with 70% or more played counts as watched for From the next episode not watched, with Count what this channel has played as watched (Yes unless changed). Nothing is sent to Jellyfin.
- Played on this channel, a card on each channel: the last 5 programmes, the setting, and Remove to forget the record.

- Promos with the programme's sound (owner, 19 November 2026): each clip plays with its own sound, brought to -23 LUFS, and the music falls to 20% under it (Music under the programme's sound: 10%, 20%, 30% or 50%), at full before the first clip and after the last. Use the programme's sound in promos (Yes unless changed) turns it off; a programme with no sound FFmpeg can read gets the music alone.
- Promo length: As the pack says, or 10, 15, 20, 30, 45 or 60 seconds. Clips in each promo: by its length (about one every 5 seconds) or 2 to 6, from different parts of the programme, moved a little for each promo so two seldom show the same moments.
- Background loops for promos: upload videos of 2 to 60 seconds, or pictures, up to 90 MB and 20 of each, for the station in Idents, clips and music and for one channel on its Holding slide and promos card. Each promo chooses one at random from the channel's, the station's and its pack's promo background. Music or a loop alone is enough for plain promos.

### Changed
- Promos take their clips from 12% to 78% of the programme, as many as their length needs, where they took three from fixed places.
- From the next episode not watched starts at the first episode, in the channel's order, that is neither played in Jellyfin nor watched on the channel, where it took the first not played in Jellyfin's order before.

## 0.2.1 (19 November 2026)

### Added
- Choose the hours a suggestion fills: Suggest a schedule asks for the hours to fill on weekdays and at the weekend, such as 18:00 to 23:00, and fills them one programme after another, leaving out one that would run past the end. The hours are remembered for each channel.

### Changed
- Longer holding slides: a holding slide's video may be up to 120 seconds and 90 MB. Starboard 0.24.1 or later takes files that big; an older Starboard stops at 60 MB.

## 0.2.0 (19 November 2026)

Parts marked Starboard 0.23.0 need Starboard 0.23.0 (plug-in API 1.16); with an older Starboard those pages are as in 0.1.1.

### Added
- Choose from your library (Starboard 0.23.0): a slide-out on a channel's What it shows card lists every series, film, collection, playlist, genre and decade in Jellyfin, a page at a time, with search and a filter for each kind; tick several and add them at once. Those already on the channel show as added.
- A holding slide: upload a picture, or a video of up to 60 seconds, for the station or for one channel, with a countdown to the next programme and its name, Back soon, or no words. It loops at the end of each break, after the promos, until the next programme starts, drawn with FFmpeg like the cards and timed to the second.
- Music for promos: upload MP3, M4A, OGG or FLAC music for the station or for one channel, checked with FFmpeg and levelled to -23 LUFS, listed and removed. Promos use it with the pack's music, or in its place, as Music the promos use says. A channel with music but no pack promo gets plain promos on its colour.
- Jellyfin's guide: the Guide page says when Jellyfin last read the guide and how many programmes it had, and Refresh Jellyfin's guide in Actions asks it to read it again.
- Suggest a schedule asks what to make the week from: Watch history, General watch history, All TV, All films or TV and Films, remembered for each channel. suggest.py takes --from too.
- A logo shows on its row as a small picture, with words, once uploaded; so does the station pack's on-screen logo.

### Changed
- Channels in cards (Starboard 0.23.0): each channel is a card in the list, and an opened channel has a card each for its name and number, what it shows, its breaks, its on-screen logo and branding, its holding slide and promos, and today and tomorrow, each saying what it is for.
- Changes save in place (Starboard 0.23.0): a change answers with that channel only, so the page keeps the open channel, where you were and focus, and says what was saved beside it, such as Corner: Bottom left.
- Renaming the station renames its tuner in Jellyfin's Live TV.
- Idents and clips is now Idents, clips and music, with the station's holding slide and music for promos.

### Fixed
- The schedule grid opens (Starboard 0.23.0): Open the schedule grid uses the address Starboard was opened with, at the plug-in's port, so it opens from a server name or another address, not only the home network address the plug-in knows. With no channels, the grid page says to add one in place of failing to draw.

## 0.1.1 (19 November 2026)

### Changed
- Its address for Jellyfin fills in by itself: with Starboard 0.23.0 and later, Starboard gives it its address on your home network, so Jellyfin's Live TV works without opening its page first. The setting is only for a different address.

### Fixed
- Channel names and numbers are accepted: with Starboard 0.23.0 and later, Add a channel, Rename and Change number take plain text, not only web addresses.

## 0.1.0 (17 and 18 November 2026)

Named Create your own TV channel (18 November 2026); its id and folder stay tv-station.

### Added
- Your own channels: name the station and each channel, with its number, logo and colour, and fill it from series, films, collections, playlists, genres or decades, in order or shuffled, with episodes of a series in a row.
- In Jellyfin's Live TV, first: numbered from 1 in your order, with a 7-day guide of titles, episode names, synopses, pictures and New or Repeat. Tuning in joins part way through, as on television.
- Breaks: idents, Jellyfin's trailers, your own clips, and Coming up next and Later cards with the programme's picture, title, date and time and a short synopsis.
- On-screen logo: the channel's logo or name in a corner you choose, with its size, opacity, a clock, a New, Repeat or Live label and a backing plate, for the station or each channel, with a preview.
- Light: nothing runs until someone chooses a channel, viewers of a channel share one stream, and it stops 30 seconds after the last one leaves.
- Broadcast pack: your own branding from a zip made from the template: the on-screen logo, the logo with its music as a sting, idents in a random order, transitions with transparency at each cut between programme and break, and Coming up next and promo backgrounds with the words drawn where pack.json says. Every file is checked before it is used. The station has one, and each channel can have its own.
- Schedule grid: a week for each channel in 15 minute steps; drag films and series onto it, or use buttons and the keyboard; copy a day; stripe a series across weekdays; choose where a series starts; suggest a week from watch history (suggest.py, also a script). Empty times keep the automatic line-up. Works in a desktop browser.
- Try the example pack: Example TV, made in code by example_pack.py, and offered as a download.
- Promos: made in quiet hours from short clips of a programme coming up, a music bed from the pack and its day and time from the schedule, kept and replaced as the settings say, and shown on the other channels too.
- Downloads: the template, with pack.json, pack.schema.json and a README, and placement guides for the Coming up next card, the promo and the on-screen logo.

### Changed
- The on-screen logo's distance from the side is a share of the picture's width, so Inside the safe area is inside the title safe area at the sides too.
- The stream carries on from the end of what it sent, so nothing is sent twice or passed over between pieces, and every looped input stops a second after its piece.
