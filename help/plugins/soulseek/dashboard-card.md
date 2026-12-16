# Soulseek: Dashboard card

Soulseek adds 1 card you can put on your dashboard. It starts with a band: Soulseek's logo and name and a status in words. A footer says when it last changed.

## Soulseek

Shows whether slskd is signed in to Soulseek, and how many downloads and uploads are going.

- **How often it updates:** every minute while the dashboard is open. Nothing is asked while the browser tab is hidden.
- **Example:** Signed in as example_user. 2 downloads, 0 uploads.

![The Soulseek card in the light theme: the band with Soulseek's logo and Signed in, and the sentence under it](../../images/soulseek/dashboard-card-2-light.png)

## What the status says

| Status | Means |
|---|---|
| **Signed in** | slskd is signed in to Soulseek and nothing is downloading. |
| **Downloading** | At least one download is going. |
| **Not signed in** | slskd is running but Soulseek has not accepted the sign-in. Check the name and the password. |
| **Starting** | slskd is starting or not answering. It can take a minute after a start. |
| **Needs setting up** | No name or password is saved, or **I understand how Soulseek works** is off. |
| **Problem** | slskd answered with an error. The card says why. |

## Add it to your dashboard

1. Select **Edit dashboard**.
2. In **Add a card**, choose **Soulseek (Soulseek)**.
3. Select **Save**.

![Edit dashboard, with Soulseek (Soulseek) chosen in Add a card (step 2) and Save (step 3) outlined](../../images/soulseek/dashboard-card-1-add.png)

Soulseek's plug-in must be added and active first. Read [Install](install.md).

## Find out more

- [Use and change the dashboard, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/use-the-dashboard.html)
- [Settings](settings.md)
- [Problems](problems.md)
