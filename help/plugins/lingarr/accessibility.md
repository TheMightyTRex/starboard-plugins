# Lingarr: Accessibility

Starboard draws everything Lingarr shows in Starboard with the same parts as the rest of Starboard. That covers its settings, its card, the **Translate now** button and its messages. They follow your **Display** choices: text size, spacing, theme, **High contrast**, underlined links and reduced motion.

## What was checked

- **The plug-in tester:** accessibility passed, checking its settings and card. Starboard runs it before the plug-in is added, every time.
- **Its logo**, two speech bubbles, has the text description "Lingarr logo" where it is shown without its name. Beside its name, screen readers skip it, so the name is read once.
- **Its card** says its status in words with an icon, never by colour alone. A screen reader hears the card's heading, then its status and when it last changed. Nothing on the card interrupts a screen reader when it refreshes.
- **Translate now** says what it did in a message that a screen reader reads out.
- **Starboard's own parts** (settings, buttons, dialogs and cards) are checked with axe, a keyboard walk and the reading order in each Starboard release. Read [How Starboard is tested](https://themightytrex.github.io/starboard/help/accessibility/how-starboard-is-tested.html).

## Translated subtitles

The subtitles Lingarr writes are plain text files that Jellyfin offers like any other. Lingarr keeps the timing of the English file, so captions appear at the same moments.

## Find out more

- [Accessibility in Starboard](https://themightytrex.github.io/starboard/help/accessibility/overview.html)
- [Problems](problems.md)
