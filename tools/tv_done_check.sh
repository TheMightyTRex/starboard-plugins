#!/usr/bin/env bash
# The TV channel plug-in's done-check (DASH-699): the plug-in repository's equivalent of Starboard's tools/done-check.sh, for the tv-studio
# phases. Runs every unit test of the repository, the studio's front end tests and build, the help check, the accessibility run (axe in four
# themes and forced colours, reading order, Tab walk, focus after actions, live regions) and the memory and size measure, then prints a table
# and ends TV DONE-CHECK PASSED or FAILED. Run it through /mnt/pool/build-cache/heavy-run-wt2, with its own ports:
#   TV_A11Y_PORT=18897 TV_MEASURE_PORT=18898 /mnt/pool/build-cache/heavy-run-wt2 tools/tv_done_check.sh
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
out="${DONE_OUT:-$(mktemp -d)}"
mkdir -p "$out"
declare -a rows
step() {
  local name="$1"; shift
  local log="$out/${name// /-}.log" t0=$SECONDS
  if "$@" > "$log" 2>&1; then rows+=("PASS|$name|$((SECONDS - t0)) s|$(tail -n 1 "$log" | cut -c1-90)"); else rows+=("FAIL|$name|$((SECONDS - t0)) s|$(tail -n 1 "$log" | cut -c1-90)"); fi
}
step "unit tests" nice python3 -m unittest discover -s tests -p "test_*.py"
step "front end tests" tools/tv_studio_build.sh test
step "studio build" tools/tv_studio_build.sh build
step "help check" python3 tools/check_help.py
step "accessibility" env TV_A11Y_PORT="${TV_A11Y_PORT:-18897}" tools/tv_a11y.sh
step "measure" python3 tools/tv_measure.py "${TV_MEASURE_PORT:-18898}"
printf '\n| Result | Step | Time | Last line |\n|---|---|---|---|\n'
failed=0
for r in "${rows[@]}"; do IFS='|' read -r res name t last <<< "$r"; printf '| %s | %s | %s | %s |\n' "$res" "$name" "$t" "${last//|//}"; [ "$res" = PASS ] || failed=1; done
echo "Logs: $out"
if [ "$failed" = 0 ]; then echo "TV DONE-CHECK PASSED"; else echo "TV DONE-CHECK FAILED"; exit 1; fi
