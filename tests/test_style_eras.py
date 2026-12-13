"""Style eras (DASH-713): 32 styles inspired by desktop, phone and games console systems. Schema, contrast in light and dark, 44px rule (a style cannot change it),
no banned words or company names, no motion fields and a reduced-motion safe stylesheet, every era documented, small."""
import json
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FOLDER = os.path.join(ROOT, "style-eras")
M = json.load(open(os.path.join(FOLDER, "starboard-plugin.json"), encoding="utf-8"))
ERAS = json.load(open(os.path.join(FOLDER, "eras.json"), encoding="utf-8"))["eras"]
COLOURS = ["bg", "header", "surface", "surface_raised", "surface_sunken", "text", "text_muted", "border", "divider", "accent", "accent_text", "accent_soft", "focus"]
PAIRS = [("text", ("bg", "header", "surface", "surface_raised", "surface_sunken", "accent_soft"), 4.5), ("text_muted", ("bg", "surface", "surface_raised"), 4.5),
         ("accent", ("bg", "surface", "surface_raised", "accent_soft"), 4.5), ("accent_text", ("accent",), 4.5),
         ("border", ("bg", "surface", "surface_raised"), 3.0), ("focus", ("bg", "surface", "surface_raised"), 3.0)]
BANNED = [r"\b(see|sees|seeing|seen|look|looks|looking|looked|above|below|please|just|simply|easy|easily|easier|advanced|click|enable|disable|toggle)\b", "—",
          r"\b(can't|won't|don't|doesn't|isn't|aren't|it's|that's|you're|let's)\b", r"!"]
COMPANY = re.compile(r"\b(apple|google|microsoft|windows|mac|macos|macintosh|android|ios|iphone|ipad|material|aqua|fluent|metro|luna|aero|vista|xp|pixel|chicago|segoe|roboto|helvetica)\b", re.I)


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def ratio(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def starboard_checker():
    """Starboard's own checker, when a checkout is near (STARBOARD_SRC, or ~/src/starboard with plugin_styles.py); None otherwise."""
    for p in (os.environ.get("STARBOARD_SRC"), os.path.expanduser("~/src/starboard")):
        if p and os.path.isfile(os.path.join(p, "starboard", "plugin_styles.py")):
            sys.path.insert(0, p)
            from starboard import plugin_styles
            return plugin_styles
    return None


class StyleEras(unittest.TestCase):
    def test_thirty_two_styles_six_families_and_the_api_limit(self):
        self.assertEqual(len(M["styles"]), 32)
        self.assertLessEqual(len(M["styles"]), 32)  # Starboard's manifest schema limit
        ids = [s["id"] for s in M["styles"]]
        self.assertEqual(len(set(ids)), 32)
        self.assertEqual(sorted({ERAS[i]["family"] for i in ids}), ["Apple", "Game consoles", "Google", "Home computers", "Microsoft", "Phones"])
        for want in ("workbench", "amiga3", "gem", "dos", "c64", "be", "system7", "phone", "gb", "nes", "snes", "switch", "mega", "swirl"):
            self.assertTrue([i for i in ids if i.startswith(f"era-{want}-")], want)

    def test_manifest_basics(self):
        self.assertEqual(M["permissions"], ["appearance:styles"])
        self.assertEqual(M["containers"], [])
        self.assertEqual(M["id"], "style-eras")
        for s in M["styles"]:
            self.assertLessEqual(len(s["name"]), 30, s["id"])
            self.assertLessEqual(len(s["description"]), 120, s["id"])
            self.assertRegex(s["name"], r"\((19|20)\d\d style\)$", s["id"])  # named by year, never by a company's product

    def test_no_motion_fields_in_a_style(self):
        for s in M["styles"]:
            self.assertFalse([k for k in s if re.search(r"motion|transition|animation|ease|duration", k)], s["id"])

    def test_contrast_in_light_and_dark(self):
        for s in M["styles"]:
            for mode in ("light", "dark"):
                c = s[mode]
                for k in COLOURS:
                    self.assertRegex(c[k], r"^#[0-9a-fA-F]{6}$", f"{s['id']} {mode} {k}")
                for fg, backs, need in PAIRS:
                    for bk in backs:
                        self.assertGreaterEqual(ratio(c[fg], c[bk]), need, f"{s['id']} {mode} {fg} on {bk}")
                self.assertGreaterEqual(ratio(c["logo_star"], c["header"]), 3.0, f"{s['id']} {mode} logo star")
                self.assertGreaterEqual(ratio(c["logo_tile"], c["header"]), 3.0, f"{s['id']} {mode} logo tile")
                self.assertLess(lum(s["dark"]["bg"]), 0.1, s["id"])  # the dark set is dark; a retro light set may be a deep blue or green screen
                self.assertGreater(lum(s["light"]["bg"]), lum(s["dark"]["bg"]), s["id"])

    def test_passes_starboards_own_check_and_css_has_no_motion(self):
        ps = starboard_checker()
        if not ps:
            self.skipTest("Starboard's source is not here")
        for s in M["styles"]:
            errors = [i for i in ps.check_style(s, s["id"]) if i["severity"] == "error"]
            self.assertEqual(errors, [], s["id"])
        css = ps.css(M["id"], M["styles"])
        self.assertNotRegex(css, r"transition|animation|@keyframes")  # nothing to stop for reduced motion
        self.assertLessEqual(len(css.encode()), 110000)  # about 3 KB a style; Starboard writes one sheet for every enabled style plug-in

    def test_words(self):
        text = json.dumps([(s["name"], s["description"]) for s in M["styles"]], ensure_ascii=False) + json.dumps(M["description"])
        for rx in BANNED:
            self.assertIsNone(re.search(rx, text, re.I), rx)
        # a name is neutral (traits and year); only a description may name the system that inspired it, after "Inspired by" (David, 9 December 2026)
        names = json.dumps([s["name"] for s in M["styles"]]) + json.dumps(M["name"])
        self.assertIsNone(COMPANY.search(names), "no company or product names in a style name")
        for s in M["styles"]:
            self.assertTrue(s["description"].startswith("Inspired by "), s["id"])

    def test_every_era_is_documented_with_honest_motion(self):
        self.assertEqual(set(ERAS), {s["id"] for s in M["styles"]})
        for i, e in ERAS.items():
            for k in ("family", "era", "years", "inspired_by", "approximated", "motion"):
                self.assertTrue(e.get(k), f"{i} {k}")
            mo = e["motion"]
            self.assertIn(mo["confidence"], ("published", "approximate", "recalled"), i)
            self.assertTrue(mo["note"] and mo["signature"], i)
            self.assertIsInstance(mo["duration_ms"], int)
            self.assertLessEqual(mo["duration_ms"], 600, i)  # no slow movement
            text = json.dumps(e)
            for rx in BANNED[:1] + BANNED[2:]:
                self.assertIsNone(re.search(rx, text, re.I), f"{i} {rx}")

    def test_small(self):
        self.assertLess(len(open(os.path.join(FOLDER, "starboard-plugin.json"), "rb").read()), 60000)
        for s in M["styles"]:
            self.assertLess(len(json.dumps(s, separators=(",", ":"))), 1500, s["id"])


if __name__ == "__main__":
    unittest.main()
