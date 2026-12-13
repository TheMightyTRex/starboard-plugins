#!/usr/bin/env python3
"""Writes tv-station/recipes/*.json from tools/tv_recipes/ (one module for each part), checks each against the rules and the
contrast measure, and puts each design's one line (what it really draws) into tv-station/catalogue.json.
  python3 tools/tv_make_recipes.py          write and check
"""
import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, "tv_recipes"))
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import overlays  # noqa: E402

PARTS = ["start_bar", "during_show", "up_next", "trailer_card", "waiting", "station_ident", "break_bumper"]
ONLY = [a for a in sys.argv[1:] if a in PARTS] or PARTS  # tv_make_recipes.py start_bar


def main():
    out_dir = os.path.join(ROOT, "tv-station", "recipes")
    os.makedirs(out_dir, exist_ok=True)
    cat_path = os.path.join(ROOT, "tv-station", "catalogue.json")
    cat = json.load(open(cat_path, encoding="utf-8"))
    by = {d["id"]: d for d in cat["designs"]}
    bad, n = [], 0
    for part in ONLY:
        if not os.path.exists(os.path.join(HERE, "tv_recipes", part + ".py")):
            continue
        mod = importlib.import_module(part)
        for r in mod.make():
            bad += [f"{r['id']}: {p}" for p in overlays.check(r)]
            c, _ = overlays.contrast_problems(r)
            bad += c
            with open(os.path.join(out_dir, r["id"] + ".json"), "w", encoding="utf-8") as fh:
                json.dump(r, fh, indent=1)
                fh.write("\n")
            if r["id"] in by:
                by[r["id"]]["about"] = mod.ABOUT[r["id"]]
                by[r["id"]]["name"] = r["name"]  # the name says what is drawn
            n += 1
    with open(cat_path, "w", encoding="utf-8") as fh:
        json.dump(cat, fh, indent=0, ensure_ascii=False)
        fh.write("\n")
    print(f"{n} recipes written")
    for b in bad:
        print("PROBLEM", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
