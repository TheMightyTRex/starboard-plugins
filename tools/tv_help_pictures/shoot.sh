#!/usr/bin/env bash
# Retakes the TV channel studio's help pictures (help/images/tv-station/studio-*.png) from the made-up example server
# tools/tv_a11y/serve.py, marked up with Starboard's annotate.js (red outline, curved arrow, step badge):
#   tools/tv_help_pictures/shoot.sh [starboard checkout]      (default: STARBOARD_DIR, then ~/src/starboard)
# TV_PICS_PORT picks the port (18900). SCRIPT picks another script (default shoot.mjs); OUT picks the folder (default help/images/tv-station).
# Playwright runs in the same image as tools/help-screenshots.sh. Open every picture before committing.
set -euo pipefail
cd "$(dirname "$0")/../.."
sb="$(cd "${1:-${STARBOARD_DIR:-$HOME/src/starboard}}" && pwd)"
PORT="${TV_PICS_PORT:-18900}"
cache="${PLAYWRIGHT_NPM_CACHE:-/mnt/pool/build-cache/npm-playwright-1.63}"
[ -d "$cache/node_modules/playwright" ] || cache=""
SCRIPT="${SCRIPT:-shoot.mjs}"
OUT="$(mkdir -p "${OUT:-help/images/tv-station}" && cd "${OUT:-help/images/tv-station}" && pwd)"
work=/tmp/tv-help-pictures   # a fixed folder, so the path the media page shows is the same every time
rm -rf "$work" && mkdir -p "$work"
trap 'kill "$server" 2>/dev/null || true; rm -rf "$work"' EXIT
[ -f tv-station/studio-dist/studio.js ] || tools/tv_studio_build.sh build >/dev/null
python3 tools/tv_a11y/serve.py "$PORT" "$work/data" > "$work/server.log" 2>&1 &
server=$!
for _ in $(seq 1 30); do grep -q READY "$work/server.log" 2>/dev/null && break; sleep 1; done
grep -q READY "$work/server.log" || { cat "$work/server.log"; echo "The made-up plug-in did not start" >&2; exit 1; }
TOKEN="$(grep '^token ' "$work/server.log" | cut -d' ' -f2)"
# The two HDR frames (hdr-to-normal-colour-1.png), made with the plug-in's own tone map.
command -v ffmpeg >/dev/null && python3 tools/tv_help_pictures/hdr_frames.py "$work/hdr" >/dev/null
docker run --rm --memory 3g --memory-swap 3g --cpus 2 --network host -u "$(id -u):$(id -g)" -e HOME=/tmp \
  -e BASE="http://127.0.0.1:$PORT" -e TOKEN="$TOKEN" -e OUT=/out -e ONLY="${ONLY:-}" -e DEBUG_FAIL="${DEBUG_FAIL:-}" -e PACKZIP=/work/data/work/pack.zip \
  -v "$work:/work" -v "$OUT:/out" -v "$sb/tools/screenshots/annotate.js:/shots/annotate.js:ro" -v "$PWD/tools/tv_help_pictures:/j:ro" \
  ${cache:+-v "$cache:/cache:ro"} "mcr.microsoft.com/playwright:v1.63.0-noble" \
  sh -c "mkdir -p /tmp/s && cp /j/*.mjs /shots/annotate.js /tmp/s/ && cd /tmp/s && if [ -d /cache/node_modules/playwright ]; then ln -s /cache/node_modules node_modules; else npm init -y >/dev/null && npm i --silent playwright@1.63.0 >/dev/null; fi && node $SCRIPT"
{ command -v pngquant >/dev/null && pngquant --force --ext .png --quality 70-90 "$OUT"/*-[0-9].png "$OUT"/*-dark.png; } 2>/dev/null || true
echo "Written to $OUT. Open each picture before committing."
