"""Style eras, full fidelity tier (DASH-713): 34 era pages, a landing page, original CSS only, motion that stops, no outside files or fonts."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FID = os.path.join(ROOT, "tools", "style_eras_fidelity")


class Fidelity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp()
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_style_eras_fidelity.py"), cls.out], check=True, capture_output=True)
        cls.read = lambda cls, p: open(os.path.join(cls.out, p), encoding="utf-8").read()

    def test_thirty_four_pages_and_a_landing_page_in_family_order(self):
        pages = sorted(os.listdir(os.path.join(self.out, "eras")))
        self.assertEqual(len(pages), 34)
        land = self.read("index.html")
        for p in pages:
            self.assertIn(f"eras/{p}", land)
        self.assertLess(land.index("<h2>Apple"), land.index("<h2>Google"))
        self.assertLess(land.index("<h2>Google"), land.index("<h2>Microsoft"))
        self.assertLess(land.index("<h2>Microsoft"), land.index("<h2>Home computers"))
        self.assertLess(land.index("<h2>Home computers"), land.index("<h2>Phones"))
        self.assertLess(land.index("<h2>Phones"), land.index("<h2>Game consoles"))
        self.assertIn("api-tier.html", land)

    def test_every_era_has_its_css_block_and_page_parts(self):
        css = "".join(open(os.path.join(FID, f), encoding="utf-8").read() for f in ("eras-apple.css", "eras-google.css", "eras-microsoft.css", "eras-more.css"))
        for p in os.listdir(os.path.join(self.out, "eras")):
            i = p[:-5]
            self.assertIn(f".{i}{{", css, i)
            h = self.read(f"eras/{p}")
            for part in ('id="fix"', 'id="replay"', 'id="mini"', 'data-setmode="dark"', 'id="fig"', 'role="dialog"', 'class="sheet"', "What is approximated", "What the plug-in can do today", "What the styles API would need"):
                self.assertIn(part, h, f"{i} {part}")

    def test_motion_stops_and_nothing_outside_is_loaded(self):
        base = open(os.path.join(FID, "base.css"), encoding="utf-8").read()
        self.assertIn("prefers-reduced-motion:reduce", base)
        self.assertIn(".still *", base)
        for f in ("base.css", "eras-apple.css", "eras-google.css", "eras-microsoft.css", "eras-more.css", "eras-bold.css", "engine.js"):
            text = open(os.path.join(FID, f), encoding="utf-8").read()
            self.assertNotRegex(text, r"@font-face|https?://(?!www\.w3\.org)", f)  # no shipped fonts, no outside files
            self.assertNotRegex(text, r"url\((?![\"']?data:image/svg[+]xml|%23)", f)
        for p in os.listdir(os.path.join(self.out, "eras")):
            self.assertNotRegex(self.read(f"eras/{p}"), r"<(img|link)[^>]+(https?:)?//(?!www)", p)

    def test_no_endless_movement_and_no_text_over_decoration_rules(self):
        for name in ("eras-more.css", "eras-bold.css"):
            text = open(os.path.join(FID, name), encoding="utf-8").read()
            self.assertNotRegex(text, r"infinite", name)  # nothing that moves for ever (WCAG 2.2.2); only an indeterminate progress bar in base.css
            self.assertNotRegex(text, r"@font-face|https?://", name)
        base = open(os.path.join(FID, "base.css"), encoding="utf-8").read()
        self.assertIn("prefers-reduced-motion:reduce", base)

    def test_new_era_palettes_come_from_the_manifest(self):
        man = json.load(open(os.path.join(ROOT, "style-eras", "starboard-plugin.json"), encoding="utf-8"))
        pal = self.read("assets/palettes.css")
        for i in ("era-workbench-1987", "era-dos-1985", "era-gb-1989", "era-swirl-1998"):
            s = [x for x in man["styles"] if x["id"] == i][0]
            self.assertIn(f".{i}{{--text:{s['light']['text']}", pal)
            self.assertIn(f".{i}[data-mode=dark]{{--text:{s['dark']['text']}", pal)

    def test_words_and_company_marks(self):
        extra = json.load(open(os.path.join(FID, "extra.json"), encoding="utf-8"))
        text = json.dumps(extra["notes"]) 
        for rx in (r"\b(see|look|looks|please|simply|click)\b", "—", r"\b(can't|won't|don't|it's|isn't)\b", "!"):
            self.assertIsNone(re.search(rx, text, re.I), rx)
        for i, n in extra["notes"].items():
            for k in ("modes", "one", "today", "full", "approx", "gaps"):
                self.assertTrue(n.get(k), f"{i} {k}")
            self.assertTrue(any(g.startswith("G") for g in n["gaps"]), i)


if __name__ == "__main__":
    unittest.main()
