[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Sound and subtitles on a channel

Each channel can have its own rules for the sound track and the subtitles. The rules are tried in order, and the first one a programme matches decides what it plays with. Open a channel in the studio, then **Sound and subtitles**.

## When would you use it

- An anime channel plays the Japanese sound with English subtitles, and falls back to the English sound when a programme has no subtitles.
- A film channel shows only the forced subtitles, the few lines a film shows for speech in another language.
- A channel for a viewer who is deaf or hard of hearing always shows subtitles in the station's language.

## Add a rule

1. Open the channel, then **Sound and subtitles**.
2. Select **Add a rule**.
3. Choose its **Sound**: the station's language, any language, or one language.
4. Choose its **Subtitles**: **No subtitles**, **Forced only**, **The file's default** or **Any**.
5. Unless it has no subtitles, choose its **Subtitle language**.

Each change is saved at once. Use **Move up** and **Move down** to put the rules in order, and the bin to remove one. A channel has up to 8 rules.

![A channel's Sound and subtitles page with two rules, with the Sound (step 3), Subtitles (step 4) and Subtitle language (step 5) of rule 1, set to Japanese, Any and English, outlined](../images/tv-station/sound-and-subtitles-1.png)

![The same two rules, with Add a rule outlined, and Move up, Move down and the bin of rule 2 outlined](../images/tv-station/sound-and-subtitles-2.png)

## How a programme is matched

The rules are tried from the first. A rule matches a programme when both of these are true:

- The file has a sound track in the rule's sound language. **Any language** always matches, and so does a file with only one sound track, as there is nothing to choose.
- The file has a subtitle track that fits: in the rule's subtitle language, and forced or marked default when the rule asks for that. A rule with **No subtitles** needs no subtitle track.

The first rule that matches picks the sound track and the subtitles. A programme no rule matches plays as it always has: its sound track in the station's language, else its default track, with no subtitles.

For example, with these two rules:

| Rule | Sound | Subtitles | Subtitle language |
|---|---|---|---|
| 1 | Japanese | Any | English |
| 2 | The station's language | No subtitles | Not used |

A programme with Japanese sound and English subtitles plays in Japanese with English subtitles. A programme with no English subtitles falls to rule 2 and plays in the station's language.

## When subtitles show

Subtitles are drawn into the picture. So they show only on a channel that already converts its programmes: one with a corner logo, the clock, a label or title bars.

A channel with nothing drawn on it plays its programmes as they are, with no converting. That stays the same with subtitles too, so it never costs your server more. The page says so when this is the case. The sound track rules work either way.

![The Sound and subtitles page of a channel with nothing drawn on it, with the notice Subtitles do not show on this channel yet outlined](../images/tv-station/sound-and-subtitles-3.png)

- **Text subtitles** (SubRip, ASS and WebVTT, inside the file or in a file beside it) are read from Jellyfin as the programme starts. They are drawn in the channel's font. That font has Latin letters only, so subtitles in other alphabets are best as pictures.
- **Picture subtitles** (Blu-ray and DVD) are drawn from inside the file. A picture subtitle file beside the video cannot be used, and a rule that would need one passes to the next rule.

Jellyfin knows a programme's subtitles after its next read, each night at 04:40 or with **Read the channels from Jellyfin again** in Starboard.

## What it costs

Measured on the plug-in's own image, at 720p, with a corner logo, while a 1080p programme plays (the container has 2 cores):

| Programme | Processor, share of one core | FFmpeg's memory at most |
|---|---|---|
| Copied, nothing drawn | 7% | 42 MiB |
| Converting with a corner logo | 172% to 175% | 232 MiB |
| The same, with text subtitles | 179% | 236 MiB |
| A Blu-ray film with a corner logo | 170% | 207 MiB |
| The same, with picture subtitles | 194% | 234 MiB |

Text subtitles add about 5% of one core, and picture subtitles about 24%, only while someone watches. Nothing runs while nobody watches, and the plug-in itself stays at 36 MiB at rest.

## Even loudness between programmes and breaks

Trailers, short title clips, music and the waiting screen all play at -23 LUFS, the broadcast loudness. Programmes do not. On a real library, played in stereo by the channel, a series episode measured -29.8 LUFS and a film -25.6 LUFS. So a break came on up to 7 LU louder than the programme around it.

So a channel that converts its programmes (a corner logo, the clock, a label or title bars) also levels their sound. It uses FFmpeg's loudnorm to reach -23 LUFS as they play. A programme that is copied as it is keeps its own sound, unchanged.

 For each channel playing, levelling costs up to about 11% of one core and about 55 MiB more memory. It runs only while someone watches.

To check a channel levels its sound, open it in the studio, then **Troubleshoot**, and select **Run the channel once**. **Converting** says **Yes**, and while a programme plays, the command FFmpeg ran has loudnorm in it.

![A channel's Troubleshoot page with Run the channel once outlined (step 1)](../images/tv-station/even-loudness-3.png)

![The Settings list with Converting, Yes, outlined (step 2)](../images/tv-station/even-loudness-2.png)

![The command FFmpeg ran, with the whole command, including loudnorm, outlined (step 1)](../images/tv-station/even-loudness-1.png)

## Check it

Open the channel in Jellyfin's Live TV. A programme that matches a rule with subtitles shows them along the foot of the picture, under the corner logo and title bars.

## Related

- [Networks and channels](networks-and-channels.md)
- [Station settings](station-settings.md)
- [Create your own TV channel: Settings](../plugins/tv-station/settings.md)
