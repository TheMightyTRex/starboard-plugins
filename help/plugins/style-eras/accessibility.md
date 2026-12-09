# Style eras: Accessibility

Starboard checks every style in light and dark before it can be added, and Style eras was also checked in the browser.

## What was checked

- Text on every surface is at least 4.5 to 1, and edges, controls and the focus ring at least 3 to 1 (WCAG 2.2 AA).
- Buttons and fields stay 44 pixels high in every style, because a style cannot make them smaller.
- The focus ring shows in every style, in light and dark.
- Text at 175 percent does not scroll sideways.
- The styles add no movement. Reduced motion, high contrast and underlined links in **Display** always win.
- An automated check (axe) found no problems on a sample page in any of the 18 styles in light and dark.

## Not checked

A screen reader was not used on every style. Some retro styles use a monospace font or heavy frames, which some people find harder to read: choose **Large and clear** in the Styles plug-in, or a larger text size.
