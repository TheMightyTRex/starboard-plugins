# Create your own radio station: Install

Add Create your own radio station from Starboard's **Catalogue**, where it is listed under **Home**. It needs the Radio plug-in. Starboard shows what it may do and tests it before anything is added. At the end, it is active and plays nothing until someone listens.

## Set-up wizard

The first time you add Create your own radio station, Starboard opens a set-up wizard. The wizard sets up Radio first if it was never set up, then asks for the station name, slogan, music folders, jingles, speech, weather and a Transport for London key. It builds the station from your answers and can add it to Radio.

- Every step tests itself and says what it found. Continue anyway if a test fails and you know better.
- Skip set-up for now, and come back later with **Run set-up again** on the plug-in page. Your answers are kept.
- Answers are saved for Radio and the station, so you are never asked twice. Keys and passwords are never shared.
- The wizard works with a keyboard and a screen reader. Focus moves to each new step.

## Before you begin

- The Radio plug-in, added and turned on.
- Starboard with plug-in API 1.16 or later.
- Music in the music folder inside your media folder, and a radio folder (it is made if it is not there) for the station's own files.
- Your Starboard password. Adding and removing a plug-in ask for it.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Reach your home network and the internet, to give Radio the station's address and, when you turn them on, to read the weather from Open-Meteo and the transport status from Transport for London (`network:lan`) | Medium |
| Open its own page and the station's stream on your home network, at a port Starboard chooses (`network:port`) | Medium |

What it runs:

- **main:** a small Python program with FFmpeg and a speech program. It reads your music folder (read only) and writes only to its own data folder and the radio folder. FFmpeg and the speech program run only while someone listens, and briefly to read tags.

What it refuses: a folder or file outside the music and radio folders.

Like every plug-in, it runs as a user that is not root, with no extra rights.

## Memory and processor

- **main:** 512 MB of memory and one processor core at most. It rests when nobody is listening.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Home**, select **Create your own radio station**, then **Add**.
3. Read what it may do, enter your Starboard password and select **Add**.
4. On its page, set **Address of this plug-in** and **Radio's address**, then select **Save**.
5. Open the station page and follow [Set up your station](settings.md#set-up-your-station).

## Remove it

1. On its page, select **Remove**.
2. Enter your Starboard password and select **Remove**.

The station's settings are removed with it. The files in the radio folder stay.

## Find out more

- [Settings](settings.md)
- [Problems](problems.md)
