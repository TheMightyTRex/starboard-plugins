# Kavita: Settings

Kavita has no settings in Starboard. Everything else is set in the app itself, on its own page.

## Buttons that run in Kavita

From version 1.2.0, Kavita's page, in **Settings**, then **Watch and listen**, then **Kavita**, has these buttons under **Actions**:

- **Scan the libraries now** asks Kavita to scan every library for new and changed files. Starboard says when Kavita has started.
- **Clean up covers and the cache** runs Kavita's own clean-up of old covers, its cache and old backups.

They work after you make the first account in Kavita. Starboard reads Kavita's key from Kavita's folder each time,
uses it only for these buttons, and never shows it or hands it to the plug-in. Each button can run 6 times an hour.
What they did is listed under **What it asked other apps to do** on the same page.

Its page also shows its state, its versions, **Its web page** with **Open Kavita**, and what it may do.

## Things to note

- Kavita reads `books` and `comics` in your media folder, read only, so it never changes or deletes a file.
- Its accounts and settings are kept in its own folder, `data/plugins/kavita`. Its settings file there, `appsettings.json`, is written once before Kavita first starts, with a sign-in key made for this install, and never written over afterwards.
- Starboard chooses its port, 5000 when it is free, and shows it in **Its web page**.
- The main install can also add Kavita, in **Install apps**, **Ebooks**. Use one or the other.
- Everything it keeps stays when you update or turn it off, and when you remove it, it stays in its folder.

## Read on your phone

KOReader and Kover for Android, and Sutra and Komic for iPhone and iPad, work with Kavita. Each needs your Kavita address and your **Auth key**, which Kavita shows under your user settings, on the **3rd Party Clients** tab. The list with links is under **Read on your phone** on Kavita's page in Starboard, and in the plug-in's overview.

## Find out more

- [Install](install.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
