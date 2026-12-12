"""safepath.inside keeps every file path built from a name (a channel id, a kit id, an uploaded file name) inside its folder."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import grid  # noqa: E402
import safepath  # noqa: E402
from test_tv_station_020 import App  # noqa: E402


class Inside(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_valid_name_gives_the_same_path_as_join(self):
        self.assertEqual(safepath.inside(self.base, "a.json"), os.path.join(self.base, "a.json"))
        self.assertEqual(safepath.inside(self.base, "kit", "in", "x.png"), os.path.join(self.base, "kit", "in", "x.png"))

    def test_a_name_that_does_not_exist_yet_is_fine(self):
        self.assertEqual(safepath.inside(self.base, "new", "file.txt"), os.path.join(self.base, "new", "file.txt"))

    def test_traversal_is_refused(self):
        for bad in ("../x", "a/../../x", "..", "/etc/passwd", "a/../..", ""):
            with self.assertRaises(ValueError, msg=bad):
                safepath.inside(self.base, bad)

    def test_the_folder_itself_is_refused(self):
        with self.assertRaises(ValueError):
            safepath.inside(self.base, ".")

    def test_a_sibling_with_the_same_prefix_is_refused(self):
        os.makedirs(self.base + "-other")
        try:
            with self.assertRaises(ValueError):
                safepath.inside(self.base, "../" + os.path.basename(self.base) + "-other/x")
        finally:
            os.rmdir(self.base + "-other")

    def test_a_link_that_leaves_the_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as outside:
            os.symlink(outside, os.path.join(self.base, "link"))
            with self.assertRaises(ValueError):
                safepath.inside(self.base, "link", "x.json")

    def test_a_link_inside_the_folder_is_followed(self):
        os.makedirs(os.path.join(self.base, "real"))
        os.symlink(os.path.join(self.base, "real"), os.path.join(self.base, "link"))
        self.assertEqual(safepath.inside(self.base, "link", "x"), os.path.join(self.base, "real", "x"))


class WhereItIsUsed(App):
    def test_a_grid_path_cannot_leave_its_folder(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(grid.path(d, "abcd1234"), os.path.join(os.path.realpath(d), "abcd1234.json"))
            self.assertEqual(grid.path(d, "abcd1234", "draft"), os.path.join(os.path.realpath(d), "abcd1234.draft.json"))
            with self.assertRaises(ValueError):
                grid.path(d, "../../etc/passwd")

    def test_a_pack_folder_cannot_leave_the_packs_folder(self):
        with self.assertRaises(ValueError):
            self.app.pack_dir("../../etc")
        self.assertTrue(self.app.pack_dir("station").endswith(os.sep + "station"))

    def test_the_download_name_is_always_one_of_the_fixed_names(self):
        self.assertEqual(self.app.download_file_name("placement-promo.png"), "placement-promo.png")
        self.assertEqual(self.app.download_file_name('x"\r\nSet-Cookie: a=b'), "download")
        for name in self.app.DOWNLOAD_NAMES:
            self.assertRegex(name, r"^[a-z-]+\.(png|zip)$")


if __name__ == "__main__":
    unittest.main()
