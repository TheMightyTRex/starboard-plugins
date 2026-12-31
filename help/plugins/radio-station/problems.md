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
1: Set the station up #set-the-station-up
2: Choose the music and scan #choose-the-music-and-scan
3: Check the stream #check-the-stream
4: Check the addresses #check-the-addresses
5: Check the rules #check-the-rules
6: Allow the radio folder #allow-the-radio-folder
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

The top of the hour needs a bed, pips or spoken words turned on. Without beds in the beds folder, the gap is filled with the spoken words and the pips only. If a spoken line does not fit, it is left out: the song name first, then the time. Choose a longer bed, or a longer **Longest bed**.

## Allow the radio folder

The plug-in writes to the radio folder inside your media folder. If it says it cannot, make the folder yourself, or check that your media folder is not read only.

## Find out more

- [Settings](settings.md)
- [Install](install.md)
