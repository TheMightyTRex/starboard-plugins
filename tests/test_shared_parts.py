"""The parts every plug-in shares (DASH-872): each copy matches _shared/, and the parts give the same answers they gave
inside the TV plug-in. Radio uses them from _shared/ alone, so none of them may need a TV module."""
import importlib
import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_shared_parts as check  # noqa: E402

SHARED = os.path.join(ROOT, "_shared")


def fresh(name):
    """The shared part imported with only _shared/ on the path, as Radio gets it."""
    saved = list(sys.path)
    sys.path[:] = [SHARED] + [p for p in saved if "tv-station" not in p]
    sys.modules.pop(name, None)
    sys.modules.pop("tv_words", None)
    try:
        return importlib.import_module(name)
    finally:
        sys.path[:] = saved


class Copies(unittest.TestCase):
    def test_no_copy_has_drifted(self):
        self.assertEqual(check.drifted(), [])

    def test_a_missing_or_changed_copy_is_found(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "_shared"))
            os.makedirs(os.path.join(t, "one"))
            open(os.path.join(t, "_shared", "p.py"), "w").write("a")
            self.assertEqual(check.drifted(t, {"p": ["one"]}), ["one/p.py"])
            open(os.path.join(t, "one", "p.py"), "w").write("b")
            self.assertEqual(check.drifted(t, {"p": ["one"]}), ["one/p.py"])
            open(os.path.join(t, "one", "p.py"), "w").write("a")
            self.assertEqual(check.drifted(t, {"p": ["one"]}), [])


class Seeded(unittest.TestCase):
    def test_same_numbers_on_every_computer(self):
        s = fresh("seeded")
        self.assertEqual(s.seed_of("a", 1), 9484037261928657086)
        self.assertEqual(s.Rng(7).next(), 7191089600892374487)
        self.assertEqual(s.shuffled(range(6), 42), [4, 3, 0, 2, 5, 1])
        self.assertEqual(s.Rng(1).below(0), 0)

    def test_slots_round_up_to_the_grid(self):
        s = fresh("seeded")
        self.assertEqual(s.slot_length(1500, 30), 1800.0)
        self.assertEqual(s.slot_length(1500, 0, 60), 1560.0)
        self.assertEqual(s.floor_to(1000, 15), 900.0)
        self.assertEqual(s.floor_to(1000.7, 0), 1000.0)


class PackChecks(unittest.TestCase):
    def test_gain_is_limited(self):
        c = fresh("packchecks")
        self.assertEqual(c.gain_for(None), 0.0)
        self.assertEqual(c.gain_for(-23.0), 0.0)
        self.assertEqual(c.gain_for(-40.0), 12.0)
        self.assertEqual(c.gain_for(-10.0), -12.0)

    def test_unsafe_names_are_refused(self):
        c = fresh("packchecks")
        self.assertEqual(c._safe_name("a/./b.txt"), ("a/b.txt", None))
        for bad in ("../x", "/etc/x", "C:x", "a\\b", "a/../../b"):
            self.assertIsNone(c._safe_name(bad)[0], bad)

    def test_a_member_is_written_and_a_lying_size_is_refused(self):
        c = fresh("packchecks")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("a.txt", b"hello")
        with zipfile.ZipFile(buf) as z, tempfile.TemporaryDirectory() as d:
            info = z.getinfo("a.txt")
            out = os.path.join(d, "x", "a.txt")
            c.extract_member(z, info, out, "a.txt")
            self.assertEqual(open(out, "rb").read(), b"hello")
            info.file_size = 2
            with self.assertRaises((c.PackError, zipfile.BadZipFile)):
                c.extract_member(z, info, out, "a.txt")

    def test_junk_is_recognised(self):
        c = fresh("packchecks")
        self.assertTrue(c.JUNK.search("__MACOSX/x"))
        self.assertFalse(c.JUNK.search("sounds/a.wav"))


class Speak(unittest.TestCase):
    def test_works_without_the_tv_words(self):
        s = fresh("speak")
        self.assertNotIn("tv_words", sys.modules)
        self.assertEqual(s.voice_of("en"), "en-gb")
        self.assertEqual(s.voice_of("fr-CA"), "fr-fr")
        self.assertEqual(s.voice_of("zz"), "en-gb")
        self.assertEqual(s.clean("a\x00 b\n c"), "a b c")


class Importable(unittest.TestCase):
    def test_every_part_loads_on_its_own(self):
        for name in check.PARTS:
            fresh(name)


if __name__ == "__main__":
    unittest.main()
