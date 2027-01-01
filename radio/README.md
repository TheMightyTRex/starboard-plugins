# Radio

Finds internet radio stations, keeps your own list and plays them in a web page on your home network. A station with a
plain `http://` address plays inside an `https://` page, and a Chromecast can take it, because every station plays
through this plug-in's own address.

A Starboard plug-in by TheMightyTRexUK, MIT licence.

## What it may do

- It reaches your home network and the internet, to find stations and to play them for you.
- It opens its own page on your home network, at a port Starboard chooses: the player.
- It keeps your station list in its own data folder, and gives it to other players as M3U, PLS, Subsonic internet radio and radio channels for Jellyfin Live TV. It reads nothing else of yours.

## Set up

1. Add it in Starboard, under Settings, Plug-ins.
2. Open the player from the plug-in's page in Starboard.
3. For plain `http://` stations in an `https://` page, or for a Chromecast, set **Web address of this plug-in** to the
   `https://` address you reach it at.

Nothing plays until you choose a station. It rests when nobody is listening.

## How it keeps you safe

- A station plays only from your list or a search, never from an address in a request.
- It refuses a station whose address points inside your network (loopback, link-local and private ranges), unless you turn on **Stations on your home network**.
- It allows 8 listeners at once by default.

## Tests

`python3 -m unittest tests.test_radio`
