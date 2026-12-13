"""The choices that stand in for many settings (30 November 2026): Notifications' What to send, Picture shrinker's Sizes and
quality, Library clean-up's Preview first, and the manifest wording of Direct play and Audio description. An update keeps
what a person had (Custom), a new install starts on the recommended choice, and an unsaved choice behaves as before."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import load, manifest  # noqa: E402

SWITCHES = ("send_requests", "tell_requester", "send_failed", "send_apps", "send_disk", "send_disk_changes", "send_updates", "send_weekly")


class Notifications(unittest.TestCase):
    def app(self, **values):
        return load("notifications", values)

    def test_recommended_is_what_the_switches_were(self):
        a = self.app(what_to_send="recommended")
        self.assertEqual({k: a.wants(k) for k in SWITCHES}, {**{k: True for k in SWITCHES}, "send_weekly": False})

    def test_only_what_needs_you_now(self):
        a = self.app(what_to_send="important")
        self.assertEqual({k for k in SWITCHES if a.wants(k)}, {"send_failed", "send_apps", "send_disk", "send_disk_changes"})
        out = a.handle({"event": "request.available", "data": {"title": "Dune"}})
        self.assertEqual(out["said"], "Not sent: this kind is off")

    def test_everything_includes_the_weekly_message(self):
        self.assertTrue(all(self.app(what_to_send="everything").wants(k) for k in SWITCHES))

    def test_custom_and_unsaved_use_the_switches(self):
        for values in ({"what_to_send": "custom"}, {}):
            a = self.app(**values, send_apps=False, send_weekly=True)
            self.assertFalse(a.wants("send_apps"))
            self.assertTrue(a.wants("send_weekly", False))
            self.assertTrue(a.wants("send_failed"))
        self.assertFalse(self.app().wants("send_weekly", False))  # unsaved: the old defaults

    def test_a_choice_that_is_not_known_uses_the_switches(self):
        self.assertFalse(self.app(what_to_send="nonsense", send_apps=False).wants("send_apps"))

    def test_the_manifest(self):
        m = manifest("notifications")
        s = {x["key"]: x for x in m["settings"]}
        self.assertEqual(s["what_to_send"]["default"], "recommended")
        self.assertEqual([c["value"] for c in s["what_to_send"]["choices"]], ["recommended", "important", "everything", "custom"])
        self.assertEqual(m["settings"][0]["key"], "what_to_send")
        steps = [x for x in m["update"]["migrations"] if "what_to_send" in x.get("defaults", {})]
        self.assertEqual([x["defaults"]["what_to_send"] for x in steps], ["custom"])  # an update changes nothing
        self.assertEqual(steps[0]["version"], m["version"])
        groups = list(dict.fromkeys(x["group"] for x in m["settings"]))
        self.assertEqual(groups[:3], ["What to send", "People", "Quiet hours"])
        self.assertTrue(all(g.endswith("(optional)") for g in groups[3:]))
        self.assertTrue(all(len(g) <= 40 for g in groups))


@unittest.skipIf(__import__("importlib").util.find_spec("PIL") is None, "Pillow is not installed")
class PictureShrinker(unittest.TestCase):
    def app(self, **values):
        return load("picture-shrinker", values)

    def test_balanced_is_the_rules_defaults_even_over_old_numbers(self):
        a = self.app(size_preset="balanced", poster_height=300, quality=50)
        self.assertEqual(a.sizes(), (900, 400))
        self.assertEqual(a.quality(), 85)
        self.assertEqual(a.limits()["backdrop"], 1920)

    def test_gentle_keeps_more_and_maximum_saves_more(self):
        gentle, maximum = self.app(size_preset="gentle"), self.app(size_preset="maximum")
        self.assertEqual((gentle.sizes(), gentle.quality()), ((1200, 600), 92))
        self.assertEqual((maximum.sizes(), maximum.quality()), ((700, 300), 75))
        for k, v in gentle.limits().items():
            self.assertGreater(v, maximum.limits()[k], k)

    def test_custom_and_unsaved_use_the_numbers(self):
        for values in ({"size_preset": "custom"}, {}):
            a = self.app(**values, poster_height=1000, quality=60)
            self.assertEqual((a.sizes(), a.quality()), ((1000, 400), 60))
        self.assertEqual(self.app().sizes(), (900, 400))

    def test_every_preset_fits_each_ranges(self):
        a = self.app()
        for name, numbers in a.PRESETS.items():
            for key, value in numbers.items():
                rule = a.RULES["quality"] if key == "quality" else a.KINDS[next(k for k, s in a.SIZE.items() if s == key)]
                self.assertTrue(rule["min"] <= value <= rule["max"], f"{name} {key}")

    def test_the_manifest(self):
        m = manifest("picture-shrinker")
        s = {x["key"]: x for x in m["settings"]}
        self.assertEqual(s["size_preset"]["default"], "balanced")
        self.assertEqual(s["size_preset"]["group"], "Sizes and quality")
        for key in ("poster_height", "person_width", "backdrop_width", "thumb_width", "logo_width", "banner_width", "disc_width", "clearart_width", "quality"):
            self.assertEqual(s[key]["group"], "Custom sizes and quality", key)
            self.assertTrue(s[key]["hint"].startswith("Used only when Sizes and quality is Custom."), key)
        steps = [x for x in m["update"]["migrations"] if "size_preset" in x.get("defaults", {})]
        self.assertEqual([x["defaults"]["size_preset"] for x in steps], ["custom"])


class DirectPlayAndAudioDescription(unittest.TestCase):
    def test_direct_play_groups_devices_and_says_what_each_kind_of_work_costs(self):
        s = {x["key"]: x for x in manifest("direct-play")["settings"]}
        self.assertEqual({s[k]["group"] for k in s if k.startswith("device_")} - {"Streaming boxes and sticks", "Televisions and browsers"}, set())
        self.assertEqual({s["device_smart_tv"]["group"], s["device_browser"]["group"]}, {"Televisions and browsers"})
        for key in ("shrink", "hevc_to_h264"):
            self.assertIn("Re-encodes the picture", s[key]["hint"], key)
            self.assertEqual(s[key]["group"], "Re-encode large files (slow)" if key == "shrink" else "Other choices")
        self.assertIn("Repackaging", s["device_roku_express"]["hint"])

    def test_audio_description_says_what_it_changes_in_jellyfin(self):
        hint = {x["key"]: x for x in manifest("audio-description")["settings"]}["collection"]["hint"]
        self.assertIn("only change", hint)
        self.assertIn("never changes your files", hint)
        self.assertIn("20 minutes", hint)

    def test_library_cleanup_turn_on_switch_is_last_and_says_preview_first(self):
        settings = manifest("library-cleanup")["settings"]
        self.assertEqual(settings[-1]["key"], "active")
        self.assertFalse(settings[-1]["default"])
        self.assertEqual(settings[-1]["group"], "Turn on last")
        self.assertIn("open Preview", settings[-1]["hint"])
        self.assertIn("Nothing is ever deleted", settings[-1]["hint"])


if __name__ == "__main__":
    unittest.main()
