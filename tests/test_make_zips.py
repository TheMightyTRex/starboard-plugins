"""tools/make_zips.py makes each plug-in's install zip from the files in its folder; a folder inside it (the TV channel plug-in's studio
and recipes, which go into its image) is left out, not an error: the Publish built images workflow stopped on it for two releases."""
import io
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import make_zips  # noqa: E402


class Zips(unittest.TestCase):
    def test_a_plug_in_with_folders_still_makes_its_zip_from_its_files(self):
        data = make_zips.build("tv-station")
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertIn("tv-station/starboard-plugin.json", names)
        self.assertNotIn("tv-station/recipes", names)
        self.assertTrue(all(n.count("/") == 1 for n in names), "only the files in the plug-in's own folder")

    def test_the_zip_is_the_same_bytes_every_time(self):
        self.assertEqual(make_zips.build("tv-station"), make_zips.build("tv-station"))


if __name__ == "__main__":
    unittest.main()
