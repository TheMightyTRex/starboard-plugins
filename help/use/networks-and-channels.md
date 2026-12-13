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

<!-- picture owed: networks-and-channels-1.png: A setting with its Channel override label and Reset button -->

## Add a network

1. In the list of channels, select **Add a network**.
2. Enter a name and select **Add network**. A station holds up to 12.
3. Open the network to set its branding and animations. Move a channel to it from the channel's page.

Until a second network exists, the network level stays out of the way. Its defaults are in **Station settings**.

## Change a channel

1. Choose a channel in the list. It has four sections: **Line-up and timing**, **Branding and overlays**, **Animations and bumpers** and **Breaks**.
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

<!-- picture owed: networks-and-channels-2.png: A channel's four sections and its timing -->

## Check it

- Each change is kept at once. Select **Reset** on a setting to go back.
- The **Label on each programme** table in **Line-up and timing** sets [New, Repeat or Auto](new-repeat-auto-flag.md).

<!-- picture owed: networks-and-channels-3.png: Add a network -->
