# Radio: Install

Add Radio from Starboard's **Catalogue**, where it is listed under **Home**. Starboard shows what it may do and tests it before anything is added. At the end, Radio is active and plays nothing until you choose a station.

## Set-up wizard

The first time you add Radio, Starboard opens a set-up wizard. Radio's wizard asks for the address of your Radio, whether you cast to speakers, your Jellyfin address and where Radio speakers runs. It tests each answer, and you can skip any step.

- Every step tests itself and says what it found. Continue anyway if a test fails and you know better.
- Skip set-up for now, and come back later with **Run set-up again** on the plug-in page. Your answers are kept.
- Answers are saved for Radio, Radio speakers and Create your own radio station, so you are never asked twice. Keys and passwords are never shared.
- The wizard works with a keyboard and a screen reader. Focus moves to each new step.

## Before you begin

- Starboard with plug-in API 1.16 or later.
- A phone or computer on your home network to listen on.
- For stations with a plain `http://` address inside an `https://` page, or for a Chromecast: the `https://` address you reach Radio at, from your own reverse proxy. Radio does not make its own certificate.
- Your Starboard password. Adding and removing a plug-in ask for it.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Reach your home network and the internet, to search for stations and play them (`network:lan`) | Medium |
| Open its own page on your home network, at a port Starboard chooses (`network:port`) | Medium |

What it runs:

- **main:** a small Python program. It keeps your station list in its own data folder and reads nothing else of yours. It passes a station's audio through to the player.

What it refuses: a station whose address is inside your network, unless you turn on **Stations on your home network**.

Like every plug-in, it runs read only, as a user that is not root, with no extra rights.

## Memory and processor

- **main:** 96 MB of memory and half a processor core at most. It rests when nobody is listening.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Home**, select **Radio**, then **Add**.
3. Read what it may do, enter your Starboard password and select **Add**.
4. On its page, open the player address. If you reach Radio over `https://`, enter that address in **Web address of this plug-in** and select **Save**.

## Remove it

1. On its page, select **Remove**.
2. Enter your Starboard password and select **Remove**.

Your station list is removed with it.

## Find out more

- [Settings](settings.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
