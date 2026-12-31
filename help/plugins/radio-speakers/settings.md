# Radio speakers: Settings

Radio speakers' settings are on its page in Settings. Starboard draws them and keeps them. Speakers are added on the speakers page.

## Radio

| Setting | What it does | Default |
|---|---|---|
| **Radio's address** | The address of the Radio plug-in, such as `https://radio.example.com` or `http://192.168.1.20:8798`. A speaker fetches each station from it, so it must be an address the speaker can reach. A Chromecast needs an `https://` address. | Empty |

## AirPlay and rooms

| Setting | What it does | Default |
|---|---|---|
| **Music Assistant's address** | Optional. Such as `http://192.168.1.20:8095`. Music Assistant does AirPlay and rooms that play in step, which this plug-in does not. The speakers page links to it. | Empty |

## The speakers page

Open the address on the plug-in's page. To add a speaker, enter a name, choose its kind and enter its IP address.

| Kind | What to enter | Notes |
|---|---|---|
| **Chromecast or Google Cast** | The IP address, such as `192.168.1.40` | Needs Radio's `https://` address |
| **Sonos** | The IP address | Works with a plain `http://` address too |
| **Other DLNA speaker** | The address of its description file, such as `http://192.168.1.50:49152/description.xml` | Find it in the speaker's own help |

Choose a station, then select **Play** by a speaker. **Stop** ends it. Enter a number from 0 to 100 and select **Set volume** to change the volume.

## Find out more

- [Install](install.md)
- [Problems](problems.md)
