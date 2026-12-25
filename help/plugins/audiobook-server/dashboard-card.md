# Audiobook server: Dashboard card

Audiobook server adds 1 card you can put on your dashboard. It starts with a band: its logo and name and a status in words. A footer says when it last changed.

## Audiobooks

Shows how many audiobooks the catalogue lists, and how many authors.

- **How often it updates:** every 30 minutes while the dashboard is open. Nothing is asked while the browser tab is hidden.
- **Example:** 214 audiobooks. 214 books by 96 authors.

**Scan now**, on its page, reads the folder again. A message says it started.

## What the status says

| Status | Means |
|---|---|
| **OK** | The catalogue is ready. |
| **Waiting** | It started moments ago and is reading the folder. The band says "Starting". |
| **Warning** | There is no `audiobooks` folder in your media folder, or the last scan stopped. The band says "No folder" or the card says why. |

## Add it to your dashboard

1. Select **Edit dashboard**.
2. In **Add a card**, choose **Audiobooks (Audiobook server)**.
3. Select **Save**.

Audiobook server must be added and active first. Read [Install](install.md).

## Find out more

- [Use and change the dashboard, in Starboard's help](https://themightytrex.github.io/starboard/help/topics/use-the-dashboard.html)
- [Settings](settings.md)
- [Problems](problems.md)
