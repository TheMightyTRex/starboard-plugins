"""The style library (DASH-622, DASH-659): empty until the owner has read a style; allowed licences only, credit lines, checksums."""
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import check_style_library as c  # noqa: E402


class Library(unittest.TestCase):
    def test_the_real_index_is_fine_and_empty(self):
        self.assertEqual(c.problems(), [])
        self.assertEqual(json.load(open(c.ROOT + "/index.json"))["styles"], [])

    def make(self, licence_text="MIT, by Sam", **change):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        os.makedirs(d + "/packs")
        os.makedirs(d + "/previews")
        with zipfile.ZipFile(d + "/packs/one.zip", "w") as z:
            z.writestr("pack.json", "{}")
            z.writestr("LICENCE.txt", licence_text)
        open(d + "/previews/one.png", "wb").write(b"x")
        data = open(d + "/packs/one.zip", "rb").read()
        s = {"id": "one", "kind": "pack", "name": "One", "maker": "Sam", "licence": "MIT", "credits": "Sam", "source": "https://example.org/sam", "file": "packs/one.zip", "preview": "previews/one.png",
             "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "reviewed": {"by": "owner", "on": "2026-11-30"}, **change}
        json.dump({"styles": [s]}, open(d + "/index.json", "w"))
        return d

    def test_a_good_entry(self):
        self.assertEqual(c.problems(self.make()), [])

    def test_what_is_refused(self):
        for change, word in (({"licence": "CC BY 4.0"}, "allowed list"), ({"credits": ""}, "credit line"), ({"source": "http://example.org"}, "source"), ({"source": None}, "source"), ({"sha256": "0" * 64}, "sha256"), ({"size": 5}, "size"),
                             ({"reviewed": None}, "not been read"), ({"file": "../x.zip"}, "zip"), ({"preview": "x.png"}, "preview"), ({"id": "Bad Id"}, "id")):
            self.assertTrue(any(word in p for p in c.problems(self.make(**change))), change)

    def test_every_allowed_licence_passes_and_the_rest_are_refused(self):
        for lic in c.ALLOWED:
            self.assertEqual(c.problems(self.make(licence_text=f"{lic}, by Sam", licence=lic)), [], lic)
        for lic in ("CC-BY-NC-4.0", "CC-BY-ND-4.0", "CC-BY-NC-SA-4.0", "GPL-3.0", "AGPL-3.0", "LGPL-3.0", "CC-BY-SA-4.0", "Proprietary", "mit"):
            self.assertTrue(any("not on the allowed list" in p or "link only" in p for p in c.problems(self.make(licence=lic))), lic)
        self.assertEqual(sorted(c.ALLOWED), sorted(["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0", "Unlicense", "CC-BY-3.0", "CC-BY-4.0", "OFL-1.1"]))

    def test_the_credit_line_and_the_licence_must_be_in_the_pack_licence_file(self):
        self.assertTrue(any("credit line is not in" in p for p in c.problems(self.make(licence_text="MIT, by Somebody else"))))
        self.assertTrue(any("does not carry" in p for p in c.problems(self.make(licence_text="by Sam", licence="CC-BY-4.0", credits="Sam"))))
        self.assertEqual(c.problems(self.make(licence_text="by Sam, https://creativecommons.org/licenses/by/4.0/", licence="CC-BY-4.0")), [])

    def test_a_pack_can_mix_licences_part_by_part(self):
        parts = [{"part": "Backgrounds", "licence": "MIT", "credit": "Sam"}, {"part": "Music", "licence": "CC-BY-4.0", "credit": "Track by Lee, CC BY 4.0"}]
        text = "Backgrounds: MIT, Sam\nMusic: CC-BY-4.0, Track by Lee, CC BY 4.0"
        self.assertEqual(c.problems(self.make(licence_text=text, licence=None, licences=parts, credits=None)), [])
        for bad, word in (([{"part": "Music", "licence": "CC-BY-NC-4.0", "credit": "Lee"}], "allowed list"),
                          ([{"part": "Music", "licence": "CC-BY-4.0", "credit": ""}], "credit line is empty"),
                          ([{"part": "Music", "licence": "CC-BY-4.0", "credit": "Not in the file"}], "not in the pack"),
                          ([{"licence": "MIT", "credit": "Sam"}], "needs a name"), ([], "list"), ("MIT", "list")):
            found = c.problems(self.make(licence_text=text, licence=None, licences=bad, credits=None))
            self.assertTrue(any(word in p for p in found), (bad, found))
        self.assertTrue(any("not both" in p for p in c.problems(self.make(licences=parts))))

    def test_link_only_licences_are_a_link_never_a_pack(self):
        self.assertEqual(c.problems(self.make(kind="link", licence="CC-BY-SA-4.0", link="https://example.org/a", file=None, size=None, sha256=None, preview=None)), [])
        self.assertTrue(any("link only" in p for p in c.problems(self.make(licence="CC-BY-SA-4.0"))))
        for lic in ("CC-BY-NC-4.0", "CC-BY-ND-4.0", "Proprietary"):
            self.assertTrue(c.problems(self.make(kind="link", licence=lic, link="https://example.org/a", file=None, size=None, sha256=None, preview=None)), lic)

    def test_an_unknown_licence_is_a_link_only_and_needs_no_credit_or_maker(self):
        gone = {"file": None, "size": None, "sha256": None, "preview": None}
        for lic in ("Unknown", "", None):
            self.assertEqual(c.problems(self.make(kind="link", licence=lic, credits="", maker="", link="https://example.org/a", **gone)), [], lic)
        self.assertEqual(c.problems(self.make(kind="link", licence=None, licences=[{"part": "Pictures", "licence": "Unknown", "credit": ""}, {"part": "Music", "licence": "MIT", "credit": "Sam"}],
                                              credits=None, link="https://example.org/a", **gone)), [])
        for lic in ("Unknown", "", None):  # never a hosted zip in the public repository
            self.assertTrue(any("never hosted" in p for p in c.problems(self.make(licence=lic, credits=""))), lic)
        self.assertTrue(any("never hosted" in p for p in c.problems(self.make(licence=None, licences=[{"part": "A", "licence": "Unknown", "credit": ""}], credits=None))))
        self.assertTrue(c.problems(self.make(kind="link", licence="Unknown", credits="", link="http://example.org/a", **gone)))  # still needs an https link

    def test_a_link_is_never_hosted(self):
        gone = {"file": None, "size": None, "sha256": None, "preview": None}
        self.assertEqual(c.problems(self.make(kind="link", link="https://example.org/a", **gone)), [])
        self.assertTrue(any("never downloaded" in p for p in c.problems(self.make(kind="link", link="https://example.org/a"))))
        self.assertTrue(c.problems(self.make(kind="link", link="http://example.org/a", **gone)))


if __name__ == "__main__":
    unittest.main()
