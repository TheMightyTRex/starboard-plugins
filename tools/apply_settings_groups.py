#!/usr/bin/env python3
"""Writes each plug-in's Settings group (tools/settings_groups.json) into its manifest as settings_group (Starboard plug-in
API 1.39, DASH-781), and raises its starboard_api floor to >=1.39, which the field needs.

Starboard refuses a manifest field it does not know, and the catalogue reads each manifest from main. So run this only at
the first plug-in release after a Starboard with plug-in API 1.39 is out, with each plug-in's next version. Run it after
tools/make_examples.py, which writes the example manifests again.

    python3 tools/apply_settings_groups.py           list what would change
    python3 tools/apply_settings_groups.py --write   change the manifests
"""
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
MAP = os.path.join(ROOT, "tools", "settings_groups.json")
GROUPS = ("setup", "find", "watch", "apps", "people", "look", "health", "adv")  # Starboard's web/settings-registry.json, in order
FLOOR = (1, 39)


def groups():
    with open(MAP, encoding="utf-8") as f:
        return json.load(f)["groups"]


def raised(api):
    """starboard_api with its floor at 1.39 or above: ">=1.14 <2.0" becomes ">=1.39 <2.0"; ">=1.40 <2.0" stays."""
    m = re.match(r"^>=(\d+)\.(\d+)(.*)$", api)
    if not m or (int(m.group(1)), int(m.group(2))) >= FLOOR:
        return api
    return f">={FLOOR[0]}.{FLOOR[1]}{m.group(3)}"


def applied(manifest, group):
    """The manifest with settings_group after settings (or at the end), in the order the file already has."""
    out = {}
    for k, v in manifest.items():
        if k == "settings_group":
            continue
        out[k] = raised(v) if k == "starboard_api" else v
        if k == "settings":
            out["settings_group"] = group
    out.setdefault("settings_group", group)
    return out


def main(write):
    changed = []
    for pid, group in groups().items():
        path = os.path.join(ROOT, pid, "starboard-plugin.json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        new = applied(m, group)
        if new != m:
            changed.append(pid)
            if write:
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(new, f, indent=1, ensure_ascii=False)
                    f.write("\n")
    print(f"{'Changed' if write else 'Would change'} {len(changed)}: {', '.join(changed) or 'none'}")


if __name__ == "__main__":
    main("--write" in sys.argv[1:])
