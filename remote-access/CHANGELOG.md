# Changelog

## 1.1.7 (20 December 2026)

### Changed
- **Clearer help:** the Tailscale name setting says the name ends in `.ts.net`.

### Security
- **Newer base images:** Tailscale 1.106.5 in place of 1.104.4, and Cloudflare Tunnel (cloudflared) 2026.12.0 in place of 2026.10.1, with their security fixes.

## 1.1.6 (9 December 2026)

### Changed
- **Safe to update:** an update waits for a connection test or a restart that is running, and the card builds its status the same way as the other plug-ins. Reaches Starboard through its socket when Starboard gives one.
- **Safer requests:** it refuses a request that is too large or has a bad length, and a sender that stalls cannot hold it up.

## 1.1.5 (26 November 2026)

### Changed
- Plainer wording in the text and help pages. How it works has not changed.

## 1.1.4 (18 November 2026)

### Changed
- **Clearer messages with what to do:** when it cannot reach Starboard it says so and to update Starboard, then Start again; an app it could not check says Not checked instead of saying it is missing; a missing app says to add it in Settings, Apps.
- **Your Tailscale name:** it checks whether Starboard opens at the name, says when it works, and otherwise gives the steps to add it to STARBOARD_ALLOWED_HOSTS.

## 1.1.3 (17 November 2026)

### Changed
- **Clearer words:** **Cloudflare tunnel token** is now **Cloudflare Tunnel token**, and its messages say "the server" instead of "this computer".
- **Logo description:** where its logo stands on its own, a screen reader says "Remote access logo", the plug-in's name, instead of a description of the symbol.

## 1.1.2 (17 November 2026)

### Changed
- **Shared helper:** its shared code sends Jellyfin's key the way Jellyfin 12 asks for it. Remote access does not ask Jellyfin anything, so it works as before.

## 1.1.1 (16 November 2026)

### Changed
- **Lighter at rest:** it wakes about once a minute while nothing asks it anything, not twice a second.
- **Starts faster:** its image comes with Python's modules already compiled, so a start takes about a quarter of the processor time.

## 1.1.0 (15 November 2026)

### Added
- **A logo** in Settings, Plug-ins, in the Catalogue and on its dashboard cards.
- **Its card says how things are:** a status and when it last changed, in the grey band at the top of the card.

### Changed
- Needs Starboard with plug-in API 1.14 or later. A Starboard with an older plug-in API keeps version 1.0.0.

## 1.0.0 (13 November 2026)

### Added
- **Tailscale** in userspace networking, with an auth key or a sign-in link
- **Cloudflare Tunnel** with a tunnel token, stopped if a route leads anywhere but Starboard, Jellyfin or Audiobookshelf, or to Starboard without Cloudflare Access
- **Addresses away from home** for each shared app, with Test; download apps are never shared
