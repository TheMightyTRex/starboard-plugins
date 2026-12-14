[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Choose music for your channel

[Create your own TV channel](../../tv-station/README.md) can put music on a channel's short title clips, and add tracks to its coming-up trailers. You choose a track from the pack's own music, from its suggested tracks, or from the music pool, and for a short title clip you choose which part of the track plays. Every track keeps its credit and its licence, and you can copy the credits or export a pack that carries them.

This page is for a computer. It is not made for phones.

## When would you use it

- A short title clip has a tune you do not want, and you would like a different one for a channel.
- You want a part of a longer track to play under a 5 second clip, such as the first bar of a chorus.
- You want a new track in the coming-up trailers of one channel.
- You need the credit lines for the music in use, to show them where people can find them.
- You want to share a pack that carries only the music you use.

## Before you start

- You have added Create your own TV channel in Starboard, with at least one channel.
- To change the sound of a short title clip, the channel's branding must have short title clips. A pack from [Use branding](use-a-broadcast-pack.md) does. Plain branding has none, and you can still choose music for the trailers.
- For tracks other than the pack's own, add at least one music volume. A volume is a zip of tracks, each with its credit and licence. It is checked when you add it. The plug-in keeps each track once, however many volumes hold it.

## Add a music volume

1. In the studio, open **Media library**, then **Music pool**.
2. Under **Music volumes**, choose a volume zip of up to 60 MB, and select **Add the volume**.
3. The plug-in checks every track before it keeps any. It refuses a track with no credit line, no source link or a licence that is not on the allowed list: MIT, Apache 2.0, BSD, ISC, CC0, Unlicense, CC BY 3.0 and 4.0, and OFL. When it refuses, it says which track and why, and nothing is added.
4. When it passes, the page says how many new tracks were added. A track already in the pool is not added again.

The pool holds up to 200 tracks and 160 MB. To remove a volume, select **Remove** beside it. A volume cannot be removed while a channel uses one of its tracks. The page names the channel, so you can choose other music for it first.

## Choose music for a short title clip

1. Open **Music for your channel**, and choose the channel.
2. In step 1, **What is the music for?**, choose **A short title clip**, and select **Continue**.
3. In step 2, **Choose a track**, the pack's own music comes first, then the tracks it suggests. Each shows its mood, tempo and length, whether it loops, and the credit line it needs. Select **Play** to hear it, and choose one.
4. To choose from every track in the pool, select **Browse all tracks**. Filter by mood, by tempo, or to the tracks that loop. The page says how many tracks match. Select **Continue**.
5. In step 3, **Choose the part of the track**, enter **From** and **To** as minutes and seconds, such as 0:12. The two sliders move one second with the arrow keys, and stay in step with the two fields. Select **Play the chosen part** to hear only that part, with the fades it will have. Select **Use the whole clip length** to start again from the clip's own length.
6. In step 4, **Check your answers**, read each answer and the credit line the track needs, including the line that says what you changed. Select **Change** beside an answer to go back to it. Select **Save the changes**.

The part is cut once, when you save, and kept. It has a quarter of a second of fade in and half a second of fade out, and it plays at the same loudness as the rest of the channel. Nothing is cut while someone watches.

To use one track for every short title clip in the pack, leave **Which short title clips** as **Every short title clip in the pack**. To give one clip its own part, choose that clip in step 3. A clip's own choice wins over the one for every clip.

To go back to the sound inside the clip, select **Clear** under **Music in use on this channel**.

### What each message means

When something needs to change, a box headed **There is a problem** opens at the top of the step, and the same words appear under the field. Select a message in the box to go to its field.

| Message | What to do |
|---|---|
| Enter a From time, or Enter a To time | Fill in the empty field |
| Enter From as minutes and seconds, for example 0:12 | Write the time with a colon, such as 0:12 or 1:05 |
| From must be before the end of the track | Choose a time earlier than the length the message gives |
| To must be the end of the track or earlier | Choose a time no later than the length the message gives |
| To must be after From | Make To later than From |
| The part must be at least 2 seconds long | Make To at least 2 seconds after From |
| The part must be no longer than the clip | Make To no more than the clip's length after From |

### When the part is shorter than the clip

When the part is shorter than the clip, you choose what happens at its end. **Fade out and stay quiet** fades the part out and lets the clip finish in silence. **Repeat the part** plays it again until the clip ends, with a short blend at each join. Repeat is offered only when the clip is at most five times as long as the part. For a longer clip, choose a longer part.

## Use a track in the coming-up trailers

1. In step 1, choose **Coming-up trailers**.
2. Choose a track in step 2, and select **Continue**, then **Use for the trailers**.

The whole track plays under a trailer, over and over, as the pack's own music does. A channel can use up to 10 pool tracks. Select **Remove** under **Music in use on this channel** to stop using one.

Bumpers, the very short title clips, stay silent.

## Your own music

Music you uploaded before, for the station or for a channel, is listed with the tags **My music** and **For your own use only**. You can use it for the trailers and for short title clips. It has no credit and no licence, so it is never put in an export.

## Copy the credits

Many licences, such as Creative Commons Attribution, ask you to show the credit where people can find it. A credit shown only inside a pack is not found while someone watches.

1. In the studio, open **Media library**, then **Music pool**, and find **Music credits**.
2. Each track in use is listed once, with where it is used, its credit line and what you changed.
3. Select **Copy** beside a track, or **Copy all the credits**, and paste them into your channel's description or a page you share. **Open as plain text** shows the same lines as a text file.

## Export with the music I use

This makes a copy of a channel's branding that carries only the tracks you use.

1. In the studio, open **Media library**, then **Music pool**, and choose the channel under **Music for the channel**.
2. Under **Export with the music I use**, select **Make the pack with my music**.
3. When it is ready, select **Download** to get the zip.

In the copy:

- Each track used for the trailers is added under the pack's music, up to 20 music files in all.
- The part you chose for a short title clip is built into that clip's sound. The picture is not changed.
- LICENCE.txt carries each track's credit line word for word, with the line that says what you changed. A track the pack only suggests is listed as not included.
- kit.json records the choices, so another copy of this plug-in can show them again.

A track is left out of the copy, and the page says which and why, when it is your own upload, its licence is not on the allowed list, or it has no credit line. The branding in the plug-in is not changed.

## Check it worked

- The row under **Music in use on this channel** names the track and the part.
- Open the channel in Jellyfin's Live TV and wait for a short title clip. It plays the part you chose.
- **Music credits** lists the track with where it is used.

## Related

- [Use branding](use-a-broadcast-pack.md)
- [Make branding](make-a-broadcast-pack.md)
- [Create your own TV channel](../../tv-station/README.md)
