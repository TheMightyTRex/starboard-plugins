[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# Set up a channel or network

**Set up a channel** takes you from nothing to a channel playing in Jellyfin's Live TV, one question at a time. **Set up a network** makes a network and its channels together. Every step has a recommended answer, so you can select **Continue** all the way through, and you can change everything afterwards in the studio.

## When would you use it

- You have installed the plug-in and want your first channel.
- You want a group of channels that share a name and branding, such as a film channel, a comedy channel and a children's channel.
- You want a channel of one series, one genre, one decade or one actor's films, without opening each section of the studio.

## Where to start

- **Your first channel:** with no channels yet, **Networks and channels** has **Set up your first channel** as its main button. The plug-in's page in Starboard (**Settings**, **Plug-ins**, **Create your own TV channel**) has the same link, which opens the studio at the wizard. It first asks whether you want a channel or a network.
- **Another channel:** select **Set up a channel**, beside **Add a channel** in **Networks and channels**.
- **A network:** select **Set up a network** in the same place.

If something a channel needs is missing, the first step is **Is everything ready?**. It lists Jellyfin added in Starboard, the address Jellyfin reaches the plug-in at, and Jellyfin answering. Each one that is not ready says what to do, some with a link to Starboard's settings. Do it, then select **Check again**.

## Set up a channel

1. **Which network does it join?** Only when the station has more than one network. The station's own network is chosen for you.
2. **What does it show?** Choose one of the 8 kinds, or **Choose it myself**:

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
   | **Choose it myself** | Series, films, collections, playlists, genres and decades you tick in **Choose from your library** |

3. Answer its question: the series, genre, decade or network from your library, or search for an actor or director by name. For **Choose it myself**, select **Choose from your library**, tick what you want, then select **Choose the ticked ones**.
4. **How does it play?** The order, the episodes of a series in a row, and when programmes start. The kind you chose fills these in. **Use the recommended settings for the rest** goes straight to the name.
5. **Which branding does it use?** The network's branding (recommended) or no pack, where the corner logo goes, and the channel's colour.
6. **What plays in its breaks?** **Short breaks** (recommended): a short title clip and Coming up next between programmes. **No breaks**, or **Full breaks**: trailers, coming-up trailers, your own clips and Coming up next, between programmes and inside them.
7. **Which sound and subtitles?** The station's language with forced subtitles only (recommended), with no subtitles, or with subtitles whenever a programme has them.
8. **What should it be called?** The studio suggests a name from your answers. A number is optional: without one, the channel is numbered by its place in the list.
9. **Check your answers** lists each answer with **Change**. Select **Make the channel**.

Branding, breaks, and sound and subtitles each have **Show more settings**. It adds the same settings the studio has for that part: the corner logo's size, place, opacity and overlays; the length of breaks between and inside programmes; and the sound track, subtitles and subtitle language of one rule. A setting there counts only while **Show more settings** is on.

When the channel is made, the page says so and offers **Open the channel in the studio**, **Preview its branding** and **Set up another channel**. The channel shows in Jellyfin's Live TV once Jellyfin reads the guide again, usually within a few minutes.

## Set up a network

1. **What is the network called?** A station holds up to 12 networks, and two cannot share a name. Both are checked on this step.
2. **Which branding do its channels share?** No pack, the example pack or the station's own pack (when the station has them), and where the corner logo goes. Its channels follow this branding.
3. **Which channels does it have?** Select **Add a channel** to answer the channel steps for one channel (all but Branding, which comes from the network), then **Add to the network**. The list has **Change** and **Remove** for each.
4. Or select **Fill it for me**. The studio reads your library once and suggests up to 6 channels from what it has most of, such as Movies, your biggest genres, Kids and Classic TV. Each is one of the kinds, ticked. Untick any you do not want, then select **Add the ticked channels**.
5. **Check your answers**, then **Make the network**.

A network made here has up to 12 channels. Add more in the studio afterwards.

## Nothing is made until the last step

The wizard keeps your answers in the page until you select **Make the channel** or **Make the network**, and in this browser tab, so a reload does not lose them. Then everything is made in one go. If any answer cannot be used, nothing is made, and the wizard goes back to that step with a box at the top that says what to fix, with a link to it.

The wizard makes no videos. Coming-up trailers are made in the quiet hours, as for any channel.

## Related

- [Networks and channels](networks-and-channels.md)
- [Sound and subtitles on a channel](sound-and-subtitles.md)
- [Break grids](break-grids.md)
- [Use a broadcast pack](use-a-broadcast-pack.md)
