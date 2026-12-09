#!/usr/bin/env python3
"""Rehearses the real update of the TV channel plug-in from the version before (the manifest on a git ref, default origin/main)
to this tree's manifest, with Starboard's own update code, and proves that Starboard keeps the stored values of the settings
the manifest no longer lists (the 26 that moved into the plug-in's station file), so the plug-in's first start can read them.
(DASH-699, phase 1 risk: "Starboard might drop a removed manifest setting's stored value before the plug-in's first start".)

  python3 tools/tv_update_check.py --starboard ~/src/starboard [--from origin/main]

--starboard is a checkout of Starboard (main). Nothing is installed or started: a throw-away data folder is used.
The real-update steps for a live server are in tools/TV_UPDATE_TEST_PLAN.md.
"""
import argparse
import copy
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ap = argparse.ArgumentParser()
ap.add_argument("--starboard", required=True)
ap.add_argument("--from", dest="ref", default="origin/main")
args = ap.parse_args()
sys.path.insert(0, os.path.abspath(args.starboard))
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from starboard import plugin_life, plugin_update, plugins_admin as pa  # noqa: E402
import migrate  # noqa: E402
import model  # noqa: E402
from tv_fixtures import CHANGED_SETTINGS, fixtures  # noqa: E402

old = json.loads(subprocess.check_output(["git", "-C", ROOT, "show", f"{args.ref}:tv-station/starboard-plugin.json"]))
new = json.load(open(os.path.join(ROOT, "tv-station", "starboard-plugin.json")))
if tuple(map(int, new["version"].split("."))) <= tuple(map(int, old["version"].split("."))):
    new["version"] = "99.0.0"  # this tree is not released yet: tried as a newer version
old_keys, new_keys = {s["key"] for s in old["settings"]}, {s["key"] for s in new["settings"]}
removed = sorted(old_keys - new_keys)
problems = []

with tempfile.TemporaryDirectory() as data:
    where = pa.folder(data, "tv-station")
    os.makedirs(where, mode=0o700, exist_ok=True)
    pa._write(os.path.join(where, "manifest.json"), old)
    pa._write(os.path.join(where, "settings.json"), {k: v for k, v in CHANGED_SETTINGS.items() if k in old_keys})
    pa._write(os.path.join(where, "state.json"), {"state": "disabled"})
    before = pa._read(os.path.join(where, "settings.json"))
    try:
        plugin_life.update(data, "tv-station", new, data)
    except Exception as e:  # noqa: BLE001
        print("update raised:", type(e).__name__, str(e)[:300])
        sys.exit(2)
    after = pa._read(os.path.join(where, "settings.json"))
    lost = [k for k in removed if k in before and k not in after]
    changed = [k for k in removed if k in before and k in after and before[k] != after[k]]
    print(f"manifest settings removed by this tree: {len(removed)}; stored values kept by Starboard's update: {len(removed) - len(lost)}; lost: {lost or 'none'}")
    if lost or changed:
        problems.append(f"Starboard dropped or changed {lost + changed} on update")
    # The plug-in's first start: reads those values from where Starboard keeps them (run/settings.json is a copy of settings.json).
    plug = os.path.join(data, "plug-data")
    os.makedirs(plug)
    station = copy.deepcopy(fixtures()["one channel"])
    json.dump(station, open(os.path.join(plug, "station.json"), "w"))
    got = migrate.run(plug, after, time.time())
    s = json.load(open(os.path.join(plug, "station.json")))
    net = model.networks(s)[0]
    want = {k: v for k, v in CHANGED_SETTINGS.items() if k in ("dog_corner", "dog_size", "promo_keep", "promos", "copy_plain")}
    for k, v in want.items():
        if model.network_values(s, net).get(k) != v:
            problems.append(f"the first start did not carry {k}: {model.network_values(s, net).get(k)!r} instead of {v!r}")
    print("first start:", got.get("state"), "; carried", len(model.network_values(s, net)), "network values")
    # Roll back: Starboard keeps the old manifest and settings in previous/, so the old version gets its own values again.
    prev = pa._read(os.path.join(where, "previous", "settings.json"))
    if prev != before:
        problems.append("previous/settings.json is not the settings from before the update")
    else:
        print("roll back: the settings from before are kept in previous/ unchanged")

print("PROBLEMS:" if problems else "OK: Starboard keeps removed settings' stored values through an update", *problems, sep="\n  " if problems else " ")
sys.exit(1 if problems else 0)
