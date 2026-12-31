# Radio speakers: Problems

Find what is wrong with Radio speakers, then follow the numbered answer.

```flow
title: Find your answer
start: A speaker does not play
q: What does it say?
  Radio's address is not set -> 1
  Radio did not answer -> 2
  A Chromecast needs an https:// address -> 3
  The speaker did not answer -> 4
  That address is not inside your home network -> 5
  The speaker refused -> 6
1: Set Radio's address #set-radios-address
2: Check Radio #check-radio
3: Use Radio's https address #use-radios-https-address
4: Check the speaker #check-the-speaker
5: Use the speaker's IP address #use-the-speakers-ip-address
6: Try the speaker's own app #try-the-speakers-own-app
```

## Set Radio's address

Go to **Settings**, then **Plug-ins**, then **Radio speakers**. Enter the address of Radio in **Radio's address** and select **Save**.

## Check Radio

Open Radio's address in a browser. If it does not open, turn on Radio in **Settings**, then **Plug-ins**, then **Radio**. Radio speakers reads the list of stations from it.

## Use Radio's https address

A Chromecast plays only from an `https://` address. In Radio, set **Web address of this plug-in** to the `https://` address you reach Radio at. Enter the same address in **Radio's address** here.

## Check the speaker

Check it is on, on the same network as Starboard, and that the IP address is the one your router shows now. A router can give a speaker a new address. Remove the speaker and add it again with the new address, or give it a fixed address in your router.

## Use the speaker's IP address

A speaker address is numbers such as `192.168.1.40`, never a name, and always inside your home network.

## Try the speaker's own app

A DLNA speaker can refuse an address it does not know how to play, and some Sonos set-ups refuse an `https://` station address. Try an `http://` address for Radio, or play the station from the speaker's own app. AirPlay and rooms that play in step need Music Assistant.

## Find out more

- [Settings](settings.md)
- [Install](install.md)
