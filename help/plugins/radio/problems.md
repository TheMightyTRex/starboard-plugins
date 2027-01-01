# Radio: Problems

Find what is wrong with Radio, then follow the numbered answer.

```flow
title: Find your answer
start: Radio is not working as it should
q: What goes wrong?
  A station does not play -> q2
  The player page does not open -> 1
  A search finds nothing -> 2
  A phone app shows no stations -> 7
  Jellyfin shows no radio channels -> 8
q2: What does it say?
  Stations with http:// do not play in my page -> 3
  The station answered an error -> 4
  The address is inside your network -> 5
  Too many people are listening -> 6
1: Check Radio is running #check-radio-is-running
2: Try another search #try-another-search
3: Set the web address #set-the-web-address
4: Try the station again later #try-the-station-again-later
5: Turn on stations on your home network #turn-on-stations-on-your-home-network
6: Raise the most listeners #raise-the-most-listeners
7: Check the app and the list #a-phone-app-shows-no-stations
8: Check the tuner address #jellyfin-shows-no-radio-channels
```

## Check Radio is running

1. Go to **Settings**, then **Plug-ins**, then **Radio**.
2. If it says it did not start, select **Start**. If it needs an update, select **Update**.
3. Open the player address again.

## Try another search

Radio Browser lists only stations that passed their last check. Search by a shorter name, or by a tag such as `jazz`. If the directory cannot be reached, Radio says so, and trying again later works.

## Set the web address

A browser blocks a plain `http://` station inside an `https://` page. Radio plays every station through its own address, so set **Web address of this plug-in** to the `https://` address you reach Radio at, open the player at that address, and play the station again. A Chromecast also needs the `https://` address.

## Try the station again later

The station sent an error, such as 404, or did not answer. Stations go off the air. Choose another, or enter its address again if it has moved.

## Turn on stations on your home network

Radio refuses a station whose address is inside your network, so a station list cannot be used to reach your other services. If the station is your own, such as an Icecast server at home, turn on **Stations on your home network** and select **Save**.

## Raise the most listeners

Each listener holds one connection to a station. Raise **Most listeners at once**, up to 32, or wait until someone stops.

## A phone app shows no stations

The app needs this plug-in's address as its server, and your list needs at least one station. Radio answers only the internet radio part of Subsonic, so an app that needs music from the same server shows none. If the app needs `https://`, set **Web address of this plug-in** first.

## Jellyfin shows no radio channels

Check the tuner is an **M3U Tuner** whose address ends in `/livetv.m3u` and that Jellyfin can reach it: open the same address from the Jellyfin server and a list should appear. If Jellyfin reaches this plug-in at another address than your browser, set **Address Jellyfin uses to reach this plug-in**. Then refresh the guide data in Jellyfin.

## Find out more

- [Settings](settings.md)
- [Install](install.md)
