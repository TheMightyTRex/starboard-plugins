# Calibre-Web: Settings

Calibre-Web has no settings in Starboard to change. Starboard sets it up when it first starts. You set everything else in the app itself, on its own page. Open it with **Open Calibre-Web** on its page.

## Its first sign-in

On its page, **Its first sign-in** has **Show the password…**. It asks for your Starboard password and shows the password Starboard made for `admin` once. Afterwards the page says when it was shown. Read [Install](install.md).

## Buttons

Calibre-Web's page, in **Settings**, then **Watch and listen**, then **Calibre-Web**, has these buttons:

- **Open Calibre-Web** opens its own page in a new tab. It is there while it is active.
- **Turn on** starts it, and Starboard chooses a free port for its page. **Turn off** stops it and keeps its folder.
- **Try again** starts it again when it did not start.
- **Check for an update** is there when this Starboard is newer than the version was made for.
- **Remove Calibre-Web** stops it and takes it away. You choose where its folder goes; nothing is deleted.

## Things to note

- Calibre-Web can read only the `books` and `books-library` folders of your media folder, as `/media/books` and `/media/books-library`, and only to read.
- Uploading books and changing their details in Calibre-Web are off: Starboard gives it the folders read only. Add books to your books folder, then run [Calibre library maker](../calibre-library/install.md) again.
- Your phone's reading app can use OPDS at `/opds` on its page, with the `admin` sign-in.
- Calibre-Web keeps its users and choices in its own folder in Starboard's data, `data/plugins/calibre-web`.
- Its settings are kept when you update or turn it off, and when you remove it they stay in its folder.

## Read on your phone

KOReader and Calibre-Web-Companion for Android, and Readest for iPhone and iPad, work with Calibre-Web. The list with links is under **Read on your phone** on this plug-in's page in Starboard, and in the plug-in's overview. KOReader needs the address of Calibre-Web followed by `/opds`.

## Find out more

- [Install](install.md)
- [Your books](your-books.md)
- [Dashboard card](dashboard-card.md)
- [Problems](problems.md)
