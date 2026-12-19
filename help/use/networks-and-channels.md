[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Networks and channels

A station can have several networks, and a network holds the defaults for a group of channels. Each channel follows its network until it sets something of its own. This is how a children's channel can have branding of its own while the others share one.

## When would you use it

- You have channels that should match, and you want to change them together.
- One channel needs to differ from the rest, and you want the rest to stay as they are.

## How a value is chosen

Every setting is shown with where its value comes from, on a small label:

| Label | Meaning |
|---|---|
| **Channel override** | The channel sets this itself. **Reset** puts it back to what its network gives |
| **Network default** | The channel follows its network |
| **Station default** | The same, when the station has only one network. The defaults are in **Station settings** |
| **Pack default** | Nothing sets it, so the broadcast pack decides |

**Reset** names the setting it resets, for example **Reset size**, and only shows where the level you are editing has a value of its own.

![The Size setting in a channel's Branding and overlays page, with its Channel override label and its Reset button outlined](../images/tv-station/networks-and-channels-1.png)

## Add a channel

1. Open **Networks and channels**. Select **Add a channel**.
2. Enter the channel's name (up to 40 characters). You can also enter a number, a whole number from 1 to 9999. Leave it empty to number the channel by its place in the list.
3. Select **Add channel**. The studio opens the new channel on **What it shows**, where you choose what it plays.

If the number is already used, the form says which channel has it and keeps focus on the number.

## Make a channel for me

**Make a channel for me** builds a whole channel from your library in a few steps. It only fills in what the channel shows and how it plays it, so you can change everything afterwards, as on any other channel.

1. Open **Networks and channels**. Select **Make a channel for me**, beside **Add a channel**.
2. Choose the kind of channel, then select **Continue**:

   | Kind | What it makes |
   |---|---|
   | **24/7 shuffle** | One series, shuffled, around the clock, back to back |
   | **Movie channel** | Films only, shuffled, on the half hour. All films, or one genre |
   | **Binge** | One series in order, 4 episodes at a time, back to back |
   | **Genre** | Films and series of one genre, shuffled, 2 episodes of a series at a time |
   | **Actor or director** | Everything with one actor or director, by release date |
   | **Decade** | Films and series from one decade, shuffled |
   | **Network** | Series from one television network, shuffled, 2 episodes at a time |
   | **Classic TV day** | Older series in turn, one episode of each, on the half hour |

3. Answer its question: the series, genre, decade or network from your library, or search for an actor or director by name.
4. Check the **Channel name** the studio suggests, and give it a number if you want one. Select **Continue**.
5. **Check your answers** lists each answer with **Change**, and says what the channel will be. Select **Make the channel**.

The studio opens the new channel on **What it shows**. Nothing is made until you select **Make the channel**. If an answer is missing, a box at the top says what to fix, with a link to it.

## Put channels in order and turn them on or off

The list is in order, with each channel's number and how many sources it shows.

- Select **Move up** or **Move down** on a channel, which names it, or drag its handle. The order is saved at once, and a line under the heading says where the channel is now and what its number is.
- A channel without a number of its own takes its number from its place, starting at **First channel number** in **Station settings**. Moving a channel renumbers the ones after it. A number you set stays where it is.
- Use the **On air** switch to turn a channel on or off. An off channel keeps everything and stays out of Jellyfin's guide.
- From nine channels, a search box and the filters **All**, **On air** and **Off air** appear. While a filter is on, **Move up** and **Move down** are off, and a line says why.

![The list of channels, with the On air switch, Move up and Move down of Films outlined](../images/tv-station/networks-and-channels-4.png)

![The same list of channels in the dark theme, with the On air switch, Move up and Move down of Films outlined](../images/tv-station/networks-and-channels-4-dark.png)

## Basics: name, number, colour, logo and remove

Open a channel and choose **Basics**.

1. **Name** and **Number** are saved when you leave the field or press **Enter**. An empty name or a number another channel has is refused in words.
2. **On air** is the same switch as in the list.
3. **Colour** is one of ten, each with its name. It shows on the channel's cards, its made logo and its plain coming-up trailers.
4. **The channel's own logo** is a PNG with a clear background, up to 2 MB. Select **Choose a file**, then **Upload and use this logo**. It takes the place of the pack's logo. **Remove the channel's own logo** goes back to the pack's.
5. **Remove this channel** asks first, names the channel on its button and says it cannot be undone. **Keep it** or **Escape** leaves it as it was. To keep it for later, turn it off instead.

![A channel's Basics, with Name (step 1), the Colour choices (step 3) and Remove Comedy (step 5) outlined](../images/tv-station/networks-and-channels-5.png)

## What it shows

Choose **What it shows** for a channel. It lists the series, films, collections, playlists, genres and decades the channel plays, in order.

1. Select **Choose from your library**. A panel opens from the right.
2. Choose a **Kind**, or search by name. Tick as many as you like, across kinds. Things the channel has already say **Already shown** and cannot be ticked again.
3. Select **Add the ticked ones**. Focus goes back to **Choose from your library**, and a notice says what was added.
4. In the list, use **Move up** and **Move down** to change the order, or **Remove** to take one out. **Remove** is one press, and the notice has **Undo**.

A source Jellyfin no longer has says **Not found in the library**. If Jellyfin does not answer, the panel says so and offers **Try again**.

### Rules

**Rules**, under the list, narrow what the channel shows by what Jellyfin keeps for each film and episode. For example, a channel of Tom Hanks films under two hours, or of programmes added in the last 30 days. With nothing ticked in the list, the rules choose from your whole library (its first 5,000 films and episodes).

1. Under **Add a rule**, choose what the rule is **About**, how to **Compare**, and the value. The value's own hint says what to enter.
2. Select **Add the rule**. The rule shows in the list in words, and a line says how many rules the channel has.
3. With two rules or more, choose whether a programme must match **Every rule** or **Any rule**.
4. Select **Remove** beside a rule to take it out. Focus moves to the next rule.

| About | Compare | The value |
|---|---|---|
| **Kind** | is | Film or Episode |
| **Content rating** | is, is not | Such as PG or 12A. Separate several with commas |
| **Added to the library** | in the last, more than | A number of days |
| **Running time** | under, at least | A number of minutes |
| **Studio** | is, is not | Such as Pixar |
| **Network** | is, is not | A series' network, such as BBC One. A film has none |
| **Actor**, **Director** | is, is not | A name as Jellyfin has it |
| **Tag** | is, is not | A tag from Jellyfin, such as Christmas |
| **Sound language** | is, is not | A language code, such as en, fr or jpn |
| **Picture size** | at least, under | 480p, 720p, 1080p or 4K |

An episode takes its series' content rating, network, cast and tags where it has none of its own. The plug-in reads the fields a rule needs once, with the line-up, when the channel changes and once a night. It keeps only what the line-up always kept, and searches for nothing while a channel plays. A channel holds up to 12 rules. A change starts after the programme on now.

![The library picker with two series ticked, with the ticked Series number 1 (step 2) and Add the 2 ticked (step 3) outlined](../images/tv-station/networks-and-channels-6.png)

## Line-up and timing

Choose **Line-up and timing** for a channel. It says how the channel plays what it shows. A change starts after the programme on now, so nobody watching notices a jump.

| Setting | What it does |
|---|---|
| **Order** | **In order** plays each series' episodes in turn with the other series and films. **Shuffled** plays them in a new order each time round. **By release date** plays every film and episode the channel shows in the order they first came out, across all its collections and series, such as a film universe with its series between the films |
| **Programmes start** | Back to back, or on the quarter, half or whole hour, with a break filling the time to it |
| **Episodes of a series in a row** | How many episodes of one series play before the next series or film, from 1 to 12. It is 1 to start with |
| **Two-part episodes** | **Keep them together** plays the parts of one story back to back, even when the channel shuffles. **Play each on its own** treats each part as any other episode |

**By release date** reads each programme's premiere date from Jellyfin. An episode without one keeps its place after the episode before it, and a film with only a year goes at the end of that year. **Episodes of a series in a row** and **Two-part episodes** do not apply to it, because the dates set the order.

The plug-in knows two parts of one story by their names: **The Best of Both Worlds (1)** and **(2)**, **Part 1** and **Part 2**, **Part one** and **Part two**, or **Pt. 2**. The parts must be in the same series, and either share the rest of their name or be the next episode.

### Each programme

The **Each programme** table lists every series and film the channel shows.

- **Label** sets [New, Repeat or Auto](new-repeat-auto-flag.md).
- **In a row** gives a series its own number of episodes in a row, such as 4 for a series you want to binge and 1 for the rest. **Channel setting** follows **Episodes of a series in a row**. A film has no **In a row**.

## Add a network

1. In the list of channels, select **Add a network**.
2. Enter a name and select **Add network**. A station holds up to 12.
3. Open the network to set its branding and animations. Move a channel to it from the channel's page.

Until a second network exists, the network level stays out of the way. Its defaults are in **Station settings**.

## Change a channel

1. Choose a channel in the list. It has six sections: **Basics**, **What it shows**, **Line-up and timing**, **Branding and overlays**, **Animations and bumpers** and **Breaks**.
2. Change a setting. It is saved at once and the message at the foot says so.
3. In **Branding and overlays** and **Animations and bumpers**, the preview beside the settings shows the result. The corner buttons move the logo, and the buttons under the picture show each of the 7 parts of the broadcast.

## Choose a design for each part

**Animations and bumpers** has a card for each of the 7 parts: the start bar, during the show, the up next bar, the trailer card, the waiting screen, the short title clip and the break bumper.

1. Select **Choose a design** on a part. A window opens with your own video first, then 30 designs.
2. Move through the designs with the arrow keys or the pointer. Each one plays in the window and in the preview. Enter a word in **Find a design** to narrow the list.
3. Select **Use this design**, or **Cancel** to keep what you had.

Every design is drawn on air exactly as the picker shows it: each says **Drawn on air**. The Start bar, During the show and Up next designs are drawn over the programme. The Trailer card and the Waiting screen designs are drawn over the card's or the holding slide's own picture, and the Waiting screen counts down to the programme or says Back soon, as before. The Short title clip and Break bumper designs are drawn live on a flat colour, for about six and five seconds, with no file kept. They are silent unless you turn on **Play a short sound** under **Logo and words** for the part. Choosing a design clears the part's plain movement, because the design has its own. Your logo and your colour fill the design in (the channel name stands in when there is no logo), and words always sit on their own panel so they can be read over any picture. A card or slide that is shorter than the design needs keeps the plain card or slide. To change the plain movement by hand, open **Plain movement on air** under the part.

The preview draws a design that is drawn on air from the same recipe the stream uses. **Dark picture** and **Light picture** show it over a dark and a light programme picture (the clips and bumpers have their own flat colour), and **Showing** sets how long the part is shown. A few designs need a longer showing than the one chosen, such as a long turn of the logo. For a showing shorter than that, the stream uses the plain movement, and the preview says so under the picture and shows that movement instead.

**Logo and words** under each part sets whether the channel logo shows and where, and which lines of words show. For your own video, it also sets which video and whether the words go over it. **Use these for all 7 parts** copies the choices to every part. These show in the preview. On air they apply to the designs that are drawn on air. **Play a short sound** is off to start with. Turn it on for a Short title clip or a Break bumper and FFmpeg makes three soft notes that fade away, at the channel's usual loudness. The preview stays silent.

With **Keep still** in **Display preferences**, or a device set to reduce motion, nothing moves: the preview shows the design at rest, the last frame.

![A channel's Line-up and timing page, with the list of the channel's six sections at the left outlined (step 1)](../images/tv-station/networks-and-channels-2.png)

## Check it

- Each change is kept at once. Select **Reset** on a setting to go back.
- The **Each programme** table in **Line-up and timing** sets [New, Repeat or Auto](new-repeat-auto-flag.md) and how many episodes of a series play in a row.

![Add a network, with the Network name field filled in and Add network outlined (step 2)](../images/tv-station/networks-and-channels-3.png)
