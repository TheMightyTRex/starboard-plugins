[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Watch your channels in Kodi or TiviMate

Your channels play in Jellyfin's Live TV, and they can play in other apps too. Any app that reads a channel list (M3U) and a guide (XMLTV) can show them. This page covers two of the most used: Kodi, with its **PVR IPTV Simple Client**, and TiviMate on Android TV.

## When would you use it

- Someone in your home watches television in Kodi or TiviMate, not in Jellyfin.
- You want your channels beside the free channels you already have in one of those apps.

## Before you start

- The channels must be on in Starboard, and Jellyfin's Live TV must show them. That way you know the plug-in works.
- The app must be on your home network. The addresses use your server's address on your home network, so they do not work away from home.
- Each channel someone watches uses your server, in any app. People watching the same channel share one stream, and **Channels playing at once** in Station settings still sets the most at once.

The pictures on this page show this plug-in's own pages. Kodi and TiviMate have their own screens, so the steps for them are in words.

![The Kept in Starboard list in Station settings, with Channels playing at once outlined (step 1)](../images/tv-station/watch-in-kodi-and-tivimate-1.png)

![The Kept in Starboard list in Station settings, with Days in Jellyfin's guide outlined (step 2)](../images/tv-station/watch-in-kodi-and-tivimate-2.png)

![Networks and channels, with the channel order and its Move up and Move down buttons outlined (step 3)](../images/tv-station/watch-in-kodi-and-tivimate-3.png)

## Find the two addresses

The plug-in gives Jellyfin its two addresses when the channels are added, so Jellyfin is the easiest place to find them.

1. In Jellyfin, open **Dashboard**, then **Live TV**.
2. Under **Tuner devices**, open the tuner named after your station. Copy its address: it ends in `channels.m3u`. This is the channel list.
3. Under **TV guide data providers**, open the XMLTV provider. Copy its address: it ends in `guide.xml`. This is the guide.

Both addresses have the same start, with your station's private key in the middle, such as `http://192.168.1.20:8080/t/your-key/channels.m3u` and `http://192.168.1.20:8080/t/your-key/guide.xml`.

Treat the addresses like a password. Anyone on your home network who has them can watch your channels. Never post them in a forum or a screenshot.

## Kodi

1. In Kodi, open **Add-ons**, then **Install from repository**, **PVR clients**, and install **PVR IPTV Simple Client**.
2. Open it from **My add-ons**, **PVR clients**, and select **Configure**. Kodi 20 and later ask first: select **Add add-on configuration**.
3. Under **General**, set **Location** to **Remote path (Internet address)**, and paste the channel list address into **M3U play list URL**.
4. Under **EPG**, set **Location** to **Remote path (Internet address)**, and paste the guide address into **XMLTV URL**.
5. Leave **Channel logos** as it is: the channel list carries each channel's logo.
6. Select **OK**. If the channels do not show after a minute, restart Kodi.

Your channels show in **TV**, in your station's group, with the numbers you gave them in the studio.

## TiviMate

1. In TiviMate, open **Settings**, then **Playlists**, and select **Add playlist**.
2. Choose **Enter URL** and paste the channel list address. Select **Next**.
3. TiviMate asks for a guide. Choose **Add EPG** and paste the guide address.
4. Give the playlist your station's name and select **Done**.

Your channels show in **TV**, in your station's group. TiviMate reads the guide again by itself. To read it at once, open **Settings**, **EPG**, then **Update EPG**.

## Check it

Open a channel in the app. After a few seconds the programme the guide says is on starts playing, part way through if it started earlier. The guide shows the same programmes as Jellyfin's Live TV.

## If something is wrong

- **The app says the list is empty or will not load.** Check the app is on your home network, and that the address starts the same as the one Jellyfin uses. A channel that is off in the studio is not in the list.
- **The guide is empty.** The guide covers the days set in **Days in Jellyfin's guide**. Ask the app to update its guide, then wait a minute.
- **A channel will not start.** The station may already be playing as many channels as **Channels playing at once** allows. Stop one, or raise the number in Station settings.

## Plex and HDHomeRun

Plex reads live television only from a tuner such as an HDHomeRun. Showing your channels as one is planned with Starboard's media server work, and is not part of the plug-in yet.

## Related

- [Station settings](station-settings.md)
- [Networks and channels](networks-and-channels.md)
- [Create your own TV channel: Settings](../plugins/tv-station/settings.md)
