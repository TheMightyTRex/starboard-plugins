# Radio speakers: Install

Add Radio speakers from Starboard's **Catalogue**, where it is listed under **Home**. It needs the Radio plug-in. Starboard shows what it may do and tests it before anything is added. At the end, it is active and plays nothing until you choose **Play**.

## Set-up wizard

The first time you add Radio speakers, Starboard opens a set-up wizard. The wizard finds Radio, finds this plug-in's own address, tells Radio where the speakers are and offers to set up Radio first if it was never set up.

- Every step tests itself and says what it found. Continue anyway if a test fails and you know better.
- Skip set-up for now, and come back later with **Run set-up again** on the plug-in page. Your answers are kept.
- Answers are saved for Radio and Radio speakers, so you are never asked twice. Keys and passwords are never shared.
- The wizard works with a keyboard and a screen reader. Focus moves to each new step.

## Before you begin

- The Radio plug-in, added and turned on, with at least one station in its list.
- Starboard with plug-in API 1.16 or later.
- A Chromecast, a Sonos or another DLNA speaker on the same home network, and its IP address (find it in your router's list of devices).
- For a Chromecast: the `https://` address you reach Radio at. A Chromecast plays only from an `https://` address.
- Your Starboard password. Adding and removing a plug-in ask for it.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Reach your home network, to talk to the speakers you add and to read Radio's list (`network:lan`) | Medium |
| Open its own page on your home network, at a port Starboard chooses (`network:port`) | Medium |

What it runs:

- **main:** a small Python program. It keeps your speaker list in its own data folder and reads nothing else of yours. It carries no sound: a speaker fetches the station from Radio itself.

What it refuses: a speaker address outside your home network, a name instead of an address, and a station that is not in Radio's list.

Like every plug-in, it runs read only, as a user that is not root, with no extra rights.

## What it cannot do

It does not search for speakers: a plug-in cannot listen on your network for them, so you add each by its IP address. It does not do AirPlay or rooms that play in step. Music Assistant does, and this plug-in links to it if you enter its address.

## Memory and processor

- **main:** 64 MB of memory and half a processor core at most. It rests when nobody uses it.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Home**, select **Radio speakers**, then **Add**.
3. Read what it may do, enter your Starboard password and select **Add**.
4. On its page, enter **Radio's address** and select **Save**.
5. Open the speakers page, add each speaker and select **Play**.

## Remove it

1. On its page, select **Remove**.
2. Enter your Starboard password and select **Remove**.

Your speaker list is removed with it. Radio is not changed.

## Find out more

- [Settings](settings.md)
- [Problems](problems.md)
