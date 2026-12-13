#!/usr/bin/env python3
"""Fails when a plug-in's own sbplugin.py differs from _shared/sbplugin.py, so no copy falls behind again (Picture
shrinker and Remote access did, and missed the Starboard socket and the update steps).

A plug-in that must keep its own copy goes in ALLOWED with the reason. Run: python3 tools/check_sbplugin_sync.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {}  # plug-in id: why its copy may differ. Empty: every copy is the shared one.


def drifted(root=ROOT, allowed=None):
    """The ids of plug-ins whose sbplugin.py is not the shared one, and the allowed ids that no longer need it."""
    allowed = ALLOWED if allowed is None else allowed
    shared = open(os.path.join(root, "_shared", "sbplugin.py"), "rb").read()
    bad, stale = [], []
    for pid in sorted(os.listdir(root)):
        path = os.path.join(root, pid, "sbplugin.py")
        if pid.startswith("_") or not os.path.isfile(path):
            continue
        same = open(path, "rb").read() == shared
        if not same and pid not in allowed:
            bad.append(pid)
        if same and pid in allowed:
            stale.append(pid)
    return bad, stale


def main():
    bad, stale = drifted()
    for pid in bad:
        print(f"{pid}/sbplugin.py differs from _shared/sbplugin.py. Copy the shared file over it: cp _shared/sbplugin.py {pid}/sbplugin.py")
    for pid in stale:
        print(f"{pid} is allowed to differ in tools/check_sbplugin_sync.py but matches the shared file. Remove it from ALLOWED.")
    return 1 if bad or stale else 0


if __name__ == "__main__":
    sys.exit(main())
