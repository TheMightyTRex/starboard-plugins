"""Each plug-in names the Settings group of its settings (Starboard plug-in API 1.39, DASH-781).

tools/settings_groups.json holds one group for every plug-in here. tools/apply_settings_groups.py writes it into the
manifests at the first release after a Starboard with API 1.39 is out. Until then no manifest names settings_group, so
every Starboard out now still installs them. With Starboard's source (STARBOARD_SRC), the groups are checked against
Starboard's own list, and every manifest with its group applied passes Starboard's check."""
import json
import os
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import apply_settings_groups as asg  # noqa: E402

IDS = sorted(d for d in os.listdir(ROOT) if os.path.isfile(os.path.join(ROOT, d, "starboard-plugin.json")))
SRC = os.environ.get("STARBOARD_SRC", os.path.expanduser("~/src/starboard"))


def load(pid):
    with open(os.path.join(ROOT, pid, "starboard-plugin.json"), encoding="utf-8") as f:
        return json.load(f)


def starboard_check():
    if not os.path.isfile(os.path.join(SRC, "starboard", "plugins.py")):
        return None
    sys.path.insert(0, SRC)
    from starboard import plugins
    return plugins if hasattr(plugins, "SETTINGS_GROUPS") else None


class SettingsGroups(unittest.TestCase):
    def test_every_plug_in_has_one_group_from_the_list(self):
        g = asg.groups()
        self.assertEqual(sorted(g), IDS)
        for pid, group in g.items():
            self.assertIn(group, asg.GROUPS, pid)

    def test_no_manifest_names_it_before_release(self):
        """Starboard refuses a field it does not know, and the catalogue reads each manifest from main."""
        for pid in IDS:
            self.assertNotIn("settings_group", load(pid), pid)

    def test_applying_adds_the_field_and_raises_the_floor_only(self):
        m = {"id": "x", "starboard_api": ">=1.14 <2.0", "settings": [], "cards": []}
        self.assertEqual(asg.applied(m, "find"), {"id": "x", "starboard_api": ">=1.39 <2.0", "settings": [], "settings_group": "find", "cards": []})
        self.assertEqual(asg.raised(">=1.40 <2.0"), ">=1.40 <2.0")
        self.assertEqual(asg.applied({"id": "y", "starboard_api": ">=1.39 <2.0"}, "look")["settings_group"], "look")

    def test_the_list_is_starboards(self):
        plugins = starboard_check()
        if plugins is None:
            self.skipTest("Starboard's source with plug-in API 1.39 is not on this computer")
        self.assertEqual(asg.GROUPS, tuple(plugins.SETTINGS_GROUPS))

    def test_each_manifest_with_its_group_passes_starboards_check(self):
        plugins = starboard_check()
        if plugins is None:
            self.skipTest("Starboard's source with plug-in API 1.39 is not on this computer")
        for pid, group in asg.groups().items():
            problems = [p for p in plugins.check(asg.applied(load(pid), group), dev=True) if "settings_group" in p]
            self.assertEqual(problems, [], pid)


if __name__ == "__main__":
    unittest.main()
