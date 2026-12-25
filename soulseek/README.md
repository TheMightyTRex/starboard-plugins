# Soulseek

Soulseek through slskd, inside your VPN. Reelix gets music, books and audiobooks from it. Your own Soulseek account, nothing shared unless you choose, saves to media/music/slskd.

A Starboard plug-in by TheMightyTRexUK, MIT licence. slskd is AGPL-3.0 and runs unmodified.

## What it may do

- It runs inside your VPN connection and opens slskd's page on port 5030 of your server.
- It uses `media/music` (it saves to `media/music/slskd`, or a folder you choose inside `media/music`) and its own folder in Starboard's data.
- It runs two small containers: a helper (48 MB at most) and slskd (256 MB at most). Measured at rest and not signed in, slskd uses about 93 MB.
- Starboard warns that it shares files with other people over the internet.

## You need

- Your own free Soulseek account: a name and a password. The plug-in never makes one and never asks for your password anywhere but its own settings. The password is kept only in slskd's settings file in this plug-in's folder.
- Your VPN (Gluetun) from Starboard's Install apps.

## What it does not do

- It does not change Reelix. **Use it in Reelix** shows the address, port, key and folders to enter in Reelix.
- It does not share anything unless you choose up to three folders inside `media/music`. The downloads folder is never shared.
- It does not forward a port, so some people cannot connect to you. Searching and downloading still work.

## On the dashboard

- **Soulseek**: a status card.

## Settings

- **I understand how Soulseek works**, **Soulseek name**, **Soulseek password**, **What you share**, up to three folders to share, **Downloads folder**, **Use it in Reelix**.
- **Speed limits:** **Upload limit** and **Download limit** in KiB a second (0 means no limit), and **People who can download from you at once**.
- **Scan shared folders again** asks slskd to read the shared folders anew, so files you added show to other people.

## Add it

Needs Starboard with plug-in API 1.15 or later. In Starboard, go to **Settings**, then **Plug-ins**, then **Catalogue**, and find it under Downloads, or paste this into **Add one from elsewhere**:

`https://raw.githubusercontent.com/TheMightyTRex/starboard-plugins/main/soulseek/starboard-plugin.json`

Or run `python3 install.py` in this folder.

## Help

[Soulseek in the plug-ins help centre](https://themightytrex.github.io/starboard-plugins/help/plugins/soulseek/index.html)
