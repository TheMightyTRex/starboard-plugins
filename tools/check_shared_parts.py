#!/usr/bin/env python3
"""Fails when a plug-in's copy of a shared part differs from the one in _shared/, so one part has one source (DASH-872).

Each plug-in that uses a shared part carries a copy beside its app.py, because its image is built from its own folder.
Copy the shared file over the plug-in's: cp _shared/<part>.py <plug-in>/<part>.py. Run: python3 tools/check_shared_parts.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# part: the plug-ins that carry it
PARTS = {name: ["tv-station"] for name in
         ("packchecks", "seeded", "safepath", "breakgrid", "pool", "credits", "trim", "speak")}
for _shared in ("safepath", "speak"):
    PARTS[_shared] = PARTS[_shared] + ["radio-station"]  # the radio station plug-in (DASH-875)


def drifted(root=ROOT, parts=None):
    """["plug-in/part.py", ...] for each copy that is missing or differs from _shared/part.py."""
    bad = []
    for part, users in sorted((PARTS if parts is None else parts).items()):
        shared = open(os.path.join(root, "_shared", part + ".py"), "rb").read()
        for pid in users:
            path = os.path.join(root, pid, part + ".py")
            if not os.path.isfile(path) or open(path, "rb").read() != shared:
                bad.append(f"{pid}/{part}.py")
    return bad


def main():
    bad = drifted()
    for b in bad:
        print(f"{b} is missing or differs from the shared part. Copy it: cp _shared/{os.path.basename(b)} {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
