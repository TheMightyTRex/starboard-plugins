# Audiobook server: Install

Add Audiobook server from Starboard's **Catalogue**, where it is listed under **Books**. Starboard shows what it may do and tests it before anything is added. At the end, it is active and lists your audiobooks within a minute.

## Before you begin

- Starboard with plug-in API 1.16 or later.
- Audiobooks in the `audiobooks` folder of your media folder, one folder for each author.
- A listening app that reads OPDS catalogues, on a phone or computer on your home network.
- Your Starboard password. Adding and removing a plug-in ask for it.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Reach other computers on your home network, and the internet (`network:lan`) | Medium |
| Open its own web page on your home network, at a port Starboard chooses (`network:port`) | Medium |

What it runs:

- **main:** the catalogue. It reads `media/audiobooks`, read only, and its own folder in Starboard's data (`data/plugins/audiobook-server`). Its catalogue is on your home network at port 8097 when that port is free, or the next free one.

What it changes: nothing. It never changes, adds or removes a file in your media folder.

**No password is asked for yet.** Anyone on your home network can browse and play your audiobooks through it. Passwords and listening progress come in a later version, so do not make its port reachable from the internet.

Like every plug-in, it runs read only, as a user that is not root, with no extra rights. Its image is pinned by digest, so what you approved is what runs.

## Memory and processor

- **main:** 64 MB of memory and 0.25 of a processor core at most.

Measured, as Starboard runs it (22 December 2026), with 446 books by 109 authors: about 16 MiB at rest, and no processor at rest. A scan reads every folder name once an hour.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Books**, select **Audiobook server**, then **Add**.
3. Read what it may do, enter your Starboard password and select **Add**.
4. When it says it is added, go to its page and copy the address under **Address for your listening app**.
5. In your listening app, add an OPDS catalogue with that address.

## Remove it

1. On its page, select **Remove**.
2. Enter your Starboard password and select **Remove**.

Your audiobooks are not touched. Its own folder is kept until you delete it.

## Find out more

- [Settings](settings.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
