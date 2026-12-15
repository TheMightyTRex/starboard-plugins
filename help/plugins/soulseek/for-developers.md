# Soulseek: For developers

How Soulseek is built, for anyone who wants to change it or make one like it. It is MIT, by TheMightyTRexUK, and works with plug-in API `>=1.15 <2.0`. slskd itself is AGPL-3.0 and runs unmodified, pinned by digest.

## Its files

- [`starboard-plugin.json`](../../../soulseek/starboard-plugin.json)
- [`app.py`](../../../soulseek/app.py)
- [`sbplugin.py`](../../../soulseek/sbplugin.py)
- [`Dockerfile`](../../../soulseek/Dockerfile)
- [`install.py`](../../../soulseek/install.py)
- [`logo.svg`](../../../soulseek/logo.svg)
- [`CHANGELOG.md`](../../../soulseek/CHANGELOG.md)
- [`tests/test_soulseek.py`](../../../tests/test_soulseek.py)

## How it works

- Two containers share the VPN's network (`network: vpn`): `main`, the helper Starboard talks to, and `app`, slskd. Starboard reaches `main` through Gluetun at port 5039 and publishes slskd's port 5030 on Gluetun.
- Starboard can fill `env` only with fixed text and its own `{secret:...}` values, so it cannot pass your Soulseek password to slskd. The helper does: it signs in to slskd's web API as a user Starboard made for it and sends your settings as YAML with `PUT /api/v0/options/yaml`, only when they changed.
- slskd needs a folder where it can run its bundled programs: `tmpfs: ["/run"]` is the one place Starboard allows that, and `DOTNET_BUNDLE_EXTRACT_BASE_DIR` points there.
- slskd keeps an SQLite database, which fails on a pooled (FUSE) disk, so `data:/app` must be on a normal disk. Starboard's data folder is.

## Find out more

- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
- [Settings](settings.md)
