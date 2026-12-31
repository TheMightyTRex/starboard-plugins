# Radio speakers

Sends a station from the Radio plug-in to a Chromecast, a Sonos or another DLNA speaker on your home network. The
speaker fetches the station itself from Radio, so this plug-in carries no sound and rests when nobody uses it.

A Starboard plug-in by TheMightyTRexUK, MIT licence. Needs the Radio plug-in.

## What it may do

- It reaches your home network, to talk to the speakers you add and to read Radio's station list.
- It opens its own page on your home network, at a port Starboard chooses: the speakers page.
- It keeps your speaker list in its own data folder. It reads nothing else of yours.

## Set up

1. Add Radio, then add this plug-in, under Settings, Plug-ins.
2. Set **Radio's address**. A Chromecast needs an `https://` address, which is Radio's **Web address** setting.
3. Open the speakers page, add each speaker by its IP address (find it in your router's list of devices), choose a
   station and select Play.

## What it cannot do

- It does not search for speakers. A plug-in cannot listen on your network for them, so you add each by address.
- It does not do AirPlay or rooms that play in step. Music Assistant does; set its address and this plug-in links to it.
- Sonos with an `https://` station address is unverified.

## How it keeps you safe

- A speaker address must be inside your home network. A name, the internet and this plug-in itself are refused.
- A speaker is told to play only a station from Radio's own list, never an address from a request.
- A device's control address on any other computer than the speaker is refused.

## Tests

`python3 -m unittest tests.test_radio_speakers`
