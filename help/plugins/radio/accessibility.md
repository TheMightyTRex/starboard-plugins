# Radio: Accessibility

Radio's player page uses the design system's colours, focus ring and light and dark themes. Its settings and card are drawn by Starboard with the same parts as the rest of Starboard.

## What it does for you

- **Nothing plays until you choose a station.** It never starts sound by itself.
- **A spoken status.** What is happening (searching, starting, playing, the song title, an error) is said in one status line that a screen reader reads out without moving your place.
- **Every button names its station,** such as **Play Jazz FM** and **Remove Jazz FM**.
- **Large controls.** Buttons and fields are at least 44 pixels high.
- **The keyboard.** Everything works with Tab, Enter and Space, and the player's own controls work with the keyboard.
- **The lock page and media keys** show the station and song title, and play and pause work from them.
- **Its logo,** a radio with a dial and an aerial, has the text description "Radio logo".

## Checked

- **Version 0.6.0** was checked with axe in Light, Dark, High contrast and High contrast dark, on a wide screen, at 375 pixels and at 175 percent text, with no problems found and no sideways scrolling.
- **The keyboard:** Tab follows the reading order, every control shows a focus ring, **Move up** and **Move down** keep focus on the button, and after **Remove** or **Clear the list** focus lands on a control that is still there.
- **Spoken status:** adding or removing a favourite, moving one, clearing the list and reading the directory are each announced. **Favourite** says whether it is pressed.
- A screen reader check is still to do.

## Find out more

- [Accessibility in Starboard](https://themightytrex.github.io/starboard/help/accessibility/overview.html)
- [Problems](problems.md)
