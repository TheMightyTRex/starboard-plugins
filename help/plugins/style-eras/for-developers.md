# Style eras: For developers

How Style eras is built. It is MIT, by TheMightyTRexUK, and works with plug-in API `>=1.14 <2.0`.

## Its files

- [`starboard-plugin.json`](../../../style-eras/starboard-plugin.json): the 32 styles
- [`eras.json`](../../../style-eras/eras.json): era notes and each era's motion
- [`logo.svg`](../../../style-eras/logo.svg)
- [`CHANGELOG.md`](../../../style-eras/CHANGELOG.md)

## How it works

Each style is one entry in `styles`, with a light and a dark set of colours and the shape fields of API 1.2. These are radius, font, shadow, card, button, tab, header, side menu and chip styles, texture, gradient and glass. Starboard writes the CSS itself and checks contrast. A manifest may carry at most 32 styles, which is why these are not in the Styles plug-in.

## Motion

The styles API has no motion fields. `eras.json` records each era's motion for the gallery and for a future API.
