#!/usr/bin/env bash
# Builds the TV channel studio (tv-station/studio/) with Node in a throw-away container, so this computer needs no Node.
#   tools/tv_studio_build.sh            builds to tv-station/studio-dist/
#   tools/tv_studio_build.sh test       runs the front end tests (output: tv-station/studio/.test-build/rendered.html)
# The image never holds Node: tv-station/Dockerfile builds the same files in a stage that is not shipped.
set -euo pipefail
cd "$(dirname "$0")/../tv-station/studio"
what="${1:-build}"
case "$what" in build) cmd="node build.mjs" ;; test) cmd="node build.mjs --test" ;; *) echo "build or test" >&2; exit 2 ;; esac
docker run --rm --memory 1g --cpus 2 -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD/..:/w" -w /w/studio node:22-slim sh -c "npm ci --ignore-scripts --no-audit --no-fund --loglevel=error && $cmd"
