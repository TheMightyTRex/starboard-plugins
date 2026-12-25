[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Use branding

Branding gives the channels in [Create your own TV channel](../../tv-station/README.md) your own branding. That covers the logo in the corner of the picture, the logo with its music, short title clips, very short title clips and transitions. It also covers the Coming up next card and coming-up trailers with their music.

This page says how to add one to the station or to one channel, replace it, remove it, and try the example pack. To make one, use [Make branding](make-a-broadcast-pack.md).

## When would you use it

- You want every channel to share one broadcaster's branding, with one logo and set of short title clips.
- You want one channel, such as a children's channel, to have branding of its own.
- You want to find out what a pack does before you make one.

## Before you start

- You have added Create your own TV channel in Starboard, with at least one channel. Open its studio from **Settings**, then **Watch and listen**, then **Create your own TV channel**, then **Open the studio**.
- A pack is one zip of up to 60 MB, made from the template. Nothing in a pack is ever run. FFmpeg only reads its pictures and sounds.
- Everything on this page is in the studio's **Broadcast packs**.

## Try the example pack

The example pack, Example TV, is a made-up channel that the plug-in draws in code. It has a logo, the logo with music, 3 short title clips and a Coming up next card. It also has a coming-up trailer with 2 music beds, and 3 transitions. It holds nothing of anyone else's.

1. Open **Broadcast packs**. Under **Make a pack**, select **Make the example pack**.
2. The first time, the plug-in makes it at the lowest priority. This takes about 2 minutes while no channel is playing. The text says it is being made. Open **Broadcast packs** again when it is done.
3. Under **Choose a pack**, choose **Example TV** for the station, or for one channel. A channel that follows the station uses it too.
4. Watch a channel in Jellyfin's Live TV, or open its **Animations and bumpers** to check the preview.

![A made-up landscape with the Example TV logo in the corner of the picture](../images/tv-station/dog-default.jpg)

![A Coming up next card from the Example TV pack: the programme's title, episode, Today at 21:00 and a synopsis, with its picture in a yellow frame](../images/tv-station/card-pack.jpg)

To stop using it, choose another pack, or **None chosen**, under **Choose a pack**.

To start your own pack from it, select **Download the example pack** under **Add a pack from a zip**. Unzip it, change its files, and add it as your own.

## Add a pack from a zip

1. Open **Broadcast packs** and find **Add a pack from a zip**.
2. Under **Add it for**, choose **The station**, or one channel. The station's pack is used by every channel that has none of its own.
3. Select **Choose a file**, choose the zip, then select **Upload and check**.
4. The pack is checked before anything changes. The result is a table.

   **Passed** rows are in order, **Warning** rows say what to check, and **Problem** rows stop the pack being added. A pack that does not pass changes nothing, and the pack in use stays. [What each problem means](make-a-broadcast-pack.md#what-each-problem-means) says how to put each right.
5. When it passes, a notice says it was added and for whom. Its own logo, colours and parts are in use at once.

If the station or the channel already has a pack, the studio asks before it replaces it, naming the pack. The old files are deleted when the new pack passes, and cannot be brought back.

Coming-up trailers made with the old pack stop showing at once. The plug-in makes them again with the new pack in the next quiet hour.

## Give one channel its own pack

1. Under **Add a pack from a zip**, choose the channel under **Add it for**, and add the zip the same way.
2. The channel now uses its own pack. In **Choose a pack**, a channel has three choices: the station's pack, its own pack, or no pack. **No pack** is for a channel with no branding. It shows its own logo or name in the corner, plain Coming up next cards, and plain coming-up trailers when there is music for them.

A channel's own logo, set in its **Basics**, takes the place of the pack's logo. The channel keeps the rest of the pack.

## Music a pack suggests

A pack can suggest tracks from the music pool besides its own music. They are not inside the pack. The pack lists each track and the credit it needs, so the credit is known even when the track is not installed.

In [Choose music for your channel](choose-music-for-your-channel.md), the pack's own music comes first, followed by its suggestions. A suggestion whose track is not in your pool says **Not installed**. Add the music volume that holds it, and it can be chosen.

To share a pack with the music you chose, use **Export with the music I use** in the **Music pool** of the **Media library**.

## Replace a pack

Add the new zip in the same place, with **Add it for** set to the same station or channel, and confirm **Replace**. The plug-in checks the new pack first. It takes the old one's place only when it passes, so a pack with a problem never leaves the channels with nothing.

To change one file, such as a new short title clip, change it in your copy of the pack's folder. Then zip the folder again and add it.

## Stop using a pack

- **The station's pack:** under **Choose a pack**, choose **None chosen** for the station. Channels left on the station's pack then have no pack.
- **A channel's own pack:** under **Choose a pack**, choose **The station's pack** for the channel.
- **For one channel only:** choose **No pack** for the channel.

## What changes on the channels

| From the pack | Where it shows |
|---|---|
| `logo/dog.png` | In the corner of the picture, at the size and in the corner the settings say |
| Short title clips | One immediately before each programme, in a random order |
| Very short title clips | One opens every break, and one closes each break inside a programme |
| The logo with music | Before a programme, when the pack has no short title clips |
| Transitions | At each cut between a programme and a break |
| The Coming up next background | The Coming up next and Later cards, with the programme's picture and words drawn in |
| The coming-up trailer background and music | The coming-up trailers made in quiet hours |
| `animation` in `pack.json` | How the cards, title bars, logo, clock, label and waiting screen words come on and go off, unless the **Animation** settings choose |

![Three pieces from the Example TV pack: a short title clip, the logo with music, and a wipe transition part way across a made-up landscape](../images/tv-station/pack-pieces.jpg)

## Things to note

- Making the example pack takes up to about 500 MB of memory for about 2 minutes, at the lowest priority. It is made once and kept.
- A pack's files stay in the plug-in's folder, in `packs`. Removing the plug-in keeps them with its other files.
- Starboard takes uploads of up to 60 MB, so keep the zip under that: use stills for backgrounds, or shorter loops.

## Find out more

- [Choose music for your channel](choose-music-for-your-channel.md)
- [Make branding](make-a-broadcast-pack.md)
- [Create your own TV channel: Settings](../plugins/tv-station/settings.md)
- [Create your own TV channel: Problems](../plugins/tv-station/problems.md)
