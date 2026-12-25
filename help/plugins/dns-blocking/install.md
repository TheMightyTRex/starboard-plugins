# Ad blocking: Install

Add Ad blocking from Starboard's **Catalogue**, where it is listed under **Network**. Starboard shows what it may do and tests it before anything is added. At the end, Ad blocking is active and its card is ready for your dashboard.

## Before you begin

- Starboard with plug-in API 1.14 or later. An older Starboard is offered an earlier version: read [Updates](updates.md).
- Your Starboard password. Adding and removing a plug-in ask for it.
- Pi-hole 6 or AdGuard Home running on your home network, with its address and password. For AdGuard Home, its user name too.

## What it may do

Starboard lists these before you add it, each with its risk.

| Permission | Risk |
|---|---|
| Reach other computers on your home network, and the internet (`network:lan`) | Medium |

What it runs:

- **main:** reaches your home network and the internet, and this computer as `host.docker.internal`.

Like every plug-in, it runs read only, as a user that is not root, with no extra rights. Its image is pinned by digest, so what you approved is what runs.

## Memory and processor

- **main:** 48 MB of memory and 0.1 of a processor core at most.

These figures are the most it may use.

## Add it

1. Go to **Settings**, then **Plug-ins**, then **Catalogue**.
2. Under **Network**, find **Ad blocking** and select **Install…**.
3. A slide-out opens with what it can read, change and reach. Read it all.
4. Enter your Starboard password and select **Install Ad blocking**. To stop, select **Cancel**: nothing is installed.
5. Ad blocking's own page opens under **Settings**, then **Apps and plug-ins**, and Starboard turns it on. Under **General**, its **State** says **Active**. If it needs settings first, it says what to enter: save them, then select **Turn on**.

### Add it by its address

On the **Catalogue** page, go to **Add one from elsewhere**. Paste this into **The plug-in's manifest address**. Then select **What it does** and carry on from step 3:

```text
https://raw.githubusercontent.com/TheMightyTRex/starboard-plugins/main/dns-blocking/starboard-plugin.json
```

Or run its installer, `install.py` in its folder, on any computer with Python, and give your Starboard's address.

## Set it up

1. Go to **Settings**, then **Apps and plug-ins**, then **Ad blocking**.
2. In **Which one**, choose **Pi-hole** or **AdGuard Home**.
3. In **Its address**, enter the address you open it at, such as `http://192.0.2.2`.
4. For AdGuard Home only, enter its **User name**.
5. Enter its **Password**.
6. Select **Save**.
7. Add the **Blocked today** card to your dashboard. Read [Dashboard card](dashboard-card.md).

Within a minute the card shows today's number and the status **Protected**.

## Remove it

1. Go to **Settings**, then **Apps and plug-ins**, then **Ad blocking**.
2. Under **Remove**, select **Remove Ad blocking**.
3. Choose where its folder goes. **Keep it with Starboard's data** puts it in `data/plugins/.removed`. **Move it to the holding folder** lists it in **System**, **Clean up**, where you can put it back or delete it for good.
4. Enter your Starboard password and select **Remove**.

Its containers stop and go, and its API key stops working. Nothing is deleted.

To stop it for a while instead, select **Turn off** on its page: its settings and folder are kept.

## Find out more

- [What Ad blocking does](../../../dns-blocking/README.md)
- [Settings](settings.md)
- [Problems](problems.md)
- [Add a plug-in, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/add-a-plugin.html)
- [What a plug-in can change, in Starboard's help](https://themightytrex.github.io/starboard/help/basics/what-plugins-can-change.html)
