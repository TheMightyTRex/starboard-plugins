[Help centre](../README.md) · Use it · how-to
<!-- help: use / tv -->

# The Media library

The Media library holds the files your channels use in breaks, and the music pool. Open **Media library** from the top of the studio.

## When would you use it

- You want to add your own short videos, short title clips or public messages.
- You want a file to play on every channel, or on one channel only.
- You have a folder of videos on the server and want to use them.

## The buckets

Choose a bucket from the list at the top. Each shows how many files it holds.

- **Short title clips.** The clips with your station name that play in breaks.
- **Very short title clips.** These come with the broadcast pack, so choose them in **Broadcast packs**.
- **Coming-up trailers.** The clips the coming-up trailers are made from.
- **Your own short videos.** Short videos of your own that can play in a break.
- **Public messages.** Short messages with sound.
- **Music pool.** Music for the title clips and trailers. [Trim music for a short title clip](trim-music-in-the-studio.md) says more.

## Add files

1. Choose who the new files are for in **Assign new files to**: **Network-wide**, or one channel.
2. Drop video files on the box, or select **Choose files**. Selecting works with the keyboard and with voice, and dropping is never the only way.
3. The page says what was added, one file at a time. A file that is too long or has no picture is refused, with the reason.

![A page of the Media library, with Assign new files to (step 1) and Choose files (step 2) outlined](../images/tv-station/media-library-1.png)

## Use a folder on the server

A folder inside the shared media folder can be added in one go. Enter a **Folder label** and the **Server folder path**, then select **Mount folder**. Up to 20 video files are copied in, each through the same checks as an upload.

The folder is never changed, and nothing outside the shared folder is read. If no folder is shared with the plug-in, the page says so. Share one in Starboard, in the settings for this plug-in.

![The server folder fields of the Media library, Folder label, Server folder path and Mount folder, outlined, with example values entered](../images/tv-station/media-library-2.png)

## Add a video from YouTube

In **Your own short videos**, **Add a video from YouTube** takes the address of one YouTube video. Youtarr, a separate app on your server, fetches it in quiet hours. The plug-in then keeps the first part you choose, levels its sound and adds it to your own short videos. It plays from that copy, never from YouTube.

1. Install Youtarr and make a download key in Youtarr, in **Settings**, **API Keys**. Share Youtarr's video folder with this plug-in in Starboard.
2. Select **Connect Youtarr**. Enter Youtarr's address, the download key and Youtarr's video folder, then select **Save the connection**. The key is kept in the plug-in's folder and is never shown again.
3. Enter the **YouTube address**, choose **Keep the first** and who it is **For**, then select **Add the address**.
4. The list says where each one is: waiting for the next quiet hour, being fetched, ready, or not fetched and why. **Ask again** tries once more.

Use only videos you have the right to show. YouTube's terms allow a download only where YouTube offers one or the owner gives permission. Vimeo addresses cannot be added, because Youtarr fetches YouTube only. **Take off the list** keeps the short video made from the address.

![Add a video from YouTube, with the YouTube address field and Add the address (step 3) outlined, and the list of addresses, one ready and one waiting for the next quiet hour (step 4), outlined](../images/tv-station/media-library-4.png)

## Assign files to channels

Search and filter the list by channel, use, length and sound. Tick files, choose **Assign the chosen files to**, then select **Add** or **Remove**. Removing takes a file off that list only. The file stays in the plug-in's folder.

![The list of files with two files ticked, the first file's row outlined, and Add 2 chosen to network-wide outlined](../images/tv-station/media-library-3.png)

## Check it

Add one file to one channel. The row says which channel holds it.
