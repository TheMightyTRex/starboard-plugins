# Soulseek: Accessibility

Starboard draws everything Soulseek shows in Starboard: its settings, buttons, card and messages, with the same parts as the rest of Starboard. They follow your **Display** choices: text size, spacing, theme, **High contrast**, underlined links and reduced motion.

## What was checked

- **The plug-in tester:** accessibility passed, checking settings, the card and the action. Starboard runs it before the plug-in is added, every time.
- **Its logo,** two arrows passing files in opposite directions, has the text description "Soulseek logo" where it is shown without its name. Beside its name, screen readers skip it, so the name is read once.
- **Its card** says its status in words with an icon, never by colour alone. A screen reader hears the card's heading, then its status and when it last changed. Nothing on the card interrupts a screen reader when it refreshes.
- **Use it in Reelix** is a list of plain lines, one value each, that a screen reader reads as text and that can be selected and copied.
- **slskd's own web page** is not part of this plug-in and was not checked here. You do not need it: set up and day to day use are in Starboard and Reelix.
- **Starboard's own parts** (settings, buttons, dialogs and cards) are checked with axe, a keyboard walk and the reading order in each Starboard release. Read [How Starboard is tested](https://themightytrex.github.io/starboard/help/accessibility/how-starboard-is-tested.html).

## Find out more

- [Accessibility in Starboard](https://themightytrex.github.io/starboard/help/accessibility/overview.html)
- [Problems](problems.md)
