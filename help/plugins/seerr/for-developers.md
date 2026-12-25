# Seerr: For developers

How Seerr is built, for anyone who wants to change it or make one like it. It is MIT, by TheMightyTRexUK, and works with plug-in API `>=1.14 <2.0`.

## Its files

- [`starboard-plugin.json`](../../../seerr/starboard-plugin.json)
- [`install.py`](../../../seerr/install.py)
- [`logo.svg`](../../../seerr/logo.svg)
- [`tests/test_app_plugins.py`](../../../tests/test_app_plugins.py), the checks it shares with the other app plug-ins

## How it works

- It has no code of its own: Starboard runs the app's own image, pinned by digest, with the limits in `resources`.
- Its container is on the `lan` network with `publish` set. With `network:port`, Starboard opens its page on the home network. Starboard tries the `host_port` port first. When that port is in use, Starboard takes the next free one and shows it on the page.
- It has no `settings`, `cards`, `actions` or `health`, so Starboard waits for its container to start after an update.
- It runs read only, as a user that is not root, with no extra rights. What it writes goes in its own folder, `data/plugins/seerr`.
- It runs as `1000:1000`, the user its image expects, and keeps its data in `/app/config`, its folder in Starboard's data. Its memory limit is 512 MB, more than the other small app plug-ins.
- It lists `needs: ["jellyfin"]` but asks for no `jellyfin:key`: people sign in to Seerr with their Jellyfin account.

## Containers

| Container | Network | Folders | Runs as | Starts | Limits |
|---|---|---|---|---|---|
| `app` | `lan` | `data:/app/config` | `1000:1000` | `always` | 512 MB, 0.5 core, 128 processes |

Each image is pinned by digest in the manifest:

- `app`: `ghcr.io/seerr-team/seerr@sha256:aadee014b40e28cf9aa4928bc9d1183a6eb08f8c44d543cddc9efdcb16549be2`

## Find out more

- [The plug-in collection's developer pages](../../developers/plug-in-api.md)
- [Plug-in manifest reference](https://themightytrex.github.io/starboard/help/developers/plugin-manifest-reference.html)
- [Plug-in API reference](https://themightytrex.github.io/starboard/help/developers/plugin-api-reference.html)
