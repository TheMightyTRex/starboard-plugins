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

Subtitles are drawn into the picture, so they show only on a channel that already converts its programmes: one with a corner logo, the clock, a label or title bars. A channel with nothing drawn on it plays its programmes as they are, with no converting, and that stays the same with subtitles too, so it never costs your server more. The page says so when this is the case. The sound track rules work either way.

- **Text subtitles** (SubRip, ASS and WebVTT, inside the file or in a file beside it) are read from Jellyfin as the programme starts, and drawn in the channel's font. That font has Latin letters only, so subtitles in other alphabets are best as pictures.
- **Picture subtitles** (Blu-ray and DVD) are drawn from inside the file. A picture subtitle file beside the video cannot be used, and a rule that would need one passes to the next rule.

Jellyfin knows a programme's subtitles after its next read, each night at 04:40 or with **Read the channels from Jellyfin again** in Starboard.

## What it costs

Measured at 720p on a 1080p programme, with a corner logo, on the plug-in's 2 cores: the [pull request for this change](https://github.com/TheMightyTRex/starboard-plugins/issues/339) has the figures. Text subtitles add a little processor work, and picture subtitles a little more, only while someone watches. Nothing runs while nobody watches.

## Check it

Open the channel in Jellyfin's Live TV. A programme that matches a rule with subtitles shows them along the foot of the picture, under the corner logo and title bars.

## Related

- [Networks and channels](networks-and-channels.md)
- [Station settings](station-settings.md)
- [Create your own TV channel: Settings](../plugins/tv-station/settings.md)
