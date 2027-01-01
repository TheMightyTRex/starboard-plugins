# Create your own radio station: Problems

Find what is wrong with your station, then follow the numbered answer.

```flow
title: Find your answer
start: The station is not working as it should
q: What goes wrong?
  The page says to set the station up -> 1
  No songs were found -> 2
  Nothing plays -> 3
  Radio did not take the station -> 4
  The hour does not come out right -> 5
  The page cannot write to the radio folder -> 6
  A block or show does not play -> 7
1: Set the station up #set-the-station-up
2: Choose the music and scan #choose-the-music-and-scan
3: Check the stream #check-the-stream
4: Check the addresses #check-the-addresses
5: Check the rules #check-the-rules
6: Allow the radio folder #allow-the-radio-folder
7: Check the block #check-the-block
```

## Set the station up

Open the station page, enter a name and select **Set up station**.

## Choose the music and scan

Under **Folders and files**, choose a music folder with songs in it, then select **Scan the music**. The station reads mp3, flac, ogg, opus, m4a, aac, wav and wma files.

## Check the stream

Open the station address on the page in a player. If it does not play, check that songs were found and that the plug-in is turned on in **Settings**, then **Plug-ins**.

## Check the addresses

**Add to Radio** needs **Radio's address** and **Address of this plug-in** set. Radio refuses an address on your home network unless **Stations on your home network** is on in Radio.

## Check the rules

The top of the hour needs a bed, pips or spoken words turned on. Without beds in the beds folder, the gap is filled with the spoken words and the pips only. If a spoken line does not fit, it is left out: the transport line first, then the weather, then the song name, then the time. Choose a longer bed, or a longer **Longest bed**.

## Check the voice, the weather and the transport

If the page says Piper is not ready, check that the `piper` program is in the plug-in and that the voice file you chose ends in `.onnx`. Until then, eSpeak NG speaks. If the weather or the transport is not said, the page and the plug-in's card in Starboard say why, such as a place the weather service does not know, or no way out to the internet. Nothing is said on air about a failure. Both are read again within a few minutes.

## Allow the radio folder

The plug-in writes to the radio folder inside your media folder. If it says it cannot, make the folder yourself, or check that your media folder is not read only.

## Check the block

Blocks use the station's clock, which is the time of the computer the plug-in runs on. Check the days and times, and that the block does not end before a song that started in it. A song that started in the block plays to its end. A show with fewer than 10 matching songs plays the station's own music: use **Check how many songs match**, and tag the songs that have no year.

## Find out more

- [Settings](settings.md)
- [Install](install.md)
