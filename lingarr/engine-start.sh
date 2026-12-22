#!/bin/bash
# Lingarr plug-in: starts LibreTranslate with English and the one language chosen in Starboard, and starts it
# again when that choice changes. Before a language is chosen it starts nothing. Starboard writes this file into the
# engine's own folder (files in the manifest) and the manifest's entrypoint runs it in the official LibreTranslate image.
cd /app || exit 1
lang() {
  /app/venv/bin/python -c 'import json
l = json.load(open("/run/starboard/settings.json")).get("language") or ""
print(l if l in ("fr", "de", "es", "it", "nl", "pt", "pl") else "")' 2>/dev/null
}
while true; do
  L=$(lang)
  if [ -z "$L" ]; then sleep 60; continue; fi
  LT_LOAD_ONLY="en,$L" ./scripts/entrypoint.sh &
  P=$!
  while kill -0 "$P" 2>/dev/null && [ "$(lang)" = "$L" ]; do sleep 60; done
  kill "$P" 2>/dev/null
  wait "$P"
done
