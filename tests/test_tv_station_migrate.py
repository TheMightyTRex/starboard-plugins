"""Create your own TV channel 0.22.0 (unreleased, DASH-699): the move to schema 2 with a backup, going back, the model's
changes and the studio's JSON API, and the per-programme New, Repeat or Auto flag."""
import hashlib
import json
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT, manifest  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tv-station"))
import grid  # noqa: E402
import guide  # noqa: E402
import inherit  # noqa: E402
import migrate  # noqa: E402
import model  # noqa: E402
import schedule  # noqa: E402
from test_tv_station_020 import App, NOW  # noqa: E402
from tv_fixtures import CHANGED_SETTINGS, DEFAULT_SETTINGS, channel, fixtures, station  # noqa: E402


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class Moves(App):
    def put(self, st, settings=None, grids=None):
        run, data = os.environ["PLUGIN_RUN"], os.environ["PLUGIN_DATA"]
        json.dump(settings or DEFAULT_SETTINGS, open(os.path.join(run, "settings.json"), "w"))
        if st is not None:
            json.dump(st, open(os.path.join(data, "station.json"), "w"))
        for name, doc in (grids or {}).items():
            os.makedirs(os.path.join(data, "grid"), exist_ok=True)
            json.dump(doc, open(os.path.join(data, "grid", name), "w"))
        return data

    def test_backup_first_then_schema_2_with_every_old_key_kept(self):
        st = fixtures()["many channels"]
        data = self.put(st, CHANGED_SETTINGS, {"c1.json": grid.empty(), "c1.draft.json": grid.empty(), "c1.prev.json": grid.empty()})
        before = sha(os.path.join(data, "station.json"))
        s = self.app.state()
        note = migrate.note(data)
        self.assertEqual(note["state"], "done")
        folder = os.path.join(data, "backups", note["backup"])
        self.assertEqual(sha(os.path.join(folder, "station.json")), before, "the copy is the file as it was")
        self.assertEqual(sorted(os.listdir(os.path.join(folder, "grid"))), ["c1.draft.json", "c1.json", "c1.prev.json"])
        self.assertTrue(os.path.exists(os.path.join(folder, "complete.json")))
        self.assertEqual(json.load(open(os.path.join(folder, "starboard-settings.json")))["dog_corner"], "bottom_left")
        for k, v in st.items():  # 0.21.0 reads the same station: every old key is there, as it was
            if k == "channels":
                self.assertEqual([{a: b for a, b in c.items() if a != "network"} for c in s[k]], v, k)
            else:
                self.assertEqual(s[k], v, k)
        self.assertEqual(s["schema"], 2)
        self.assertEqual([n["id"] for n in s["networks"]], ["main"])
        self.assertEqual(s["networks"][0]["name"], "Rex Television")
        self.assertTrue(all(c["network"] == "main" for c in s["channels"]))
        self.assertEqual(s["networks"][0]["overrides"]["dog_corner"], "bottom_left")
        self.assertNotIn("dog_margin", s["networks"][0]["overrides"] if CHANGED_SETTINGS["dog_margin"] == "medium" else {}, "defaults are not stored")

    def test_the_plugin_reads_the_moved_settings_from_the_station_file(self):
        self.put(station([channel("A")]), CHANGED_SETTINGS)
        self.app.state()
        json.dump({k: v for k, v in CHANGED_SETTINGS.items() if k in inherit.KEPT}, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        got = self.app.settings()
        self.assertEqual((got["dog_corner"], got["promo_keep"], got["promos"], got["leave_out_3d"]), ("bottom_left", 5, False, False))
        self.assertEqual(got["station_name"], "Rex Television", "the eight that stay come from Starboard")
        self.assertEqual(self.app.opts_for(self.app.state(), self.app.state()["channels"][0])["corner"], "bottom_left")

    def test_empty_station_and_fresh_start(self):
        data = self.put(None)
        s = self.app.state()
        self.assertEqual((s["schema"], len(s["channels"]), s["networks"][0]["id"]), (2, 0, "main"))
        self.assertTrue(os.path.exists(os.path.join(data, "station.json")))
        self.assertFalse(os.path.exists(os.path.join(data, "backups")), "nothing to back up on a new station")

    def test_second_start_changes_nothing(self):
        data = self.put(fixtures()["one channel"])
        self.app.state()
        once = sha(os.path.join(data, "station.json"))
        backups = os.listdir(os.path.join(data, "backups"))
        for m in ("app", "sbplugin"):
            sys.modules.pop(m, None)
        import app
        app.state()
        self.assertEqual(sha(os.path.join(data, "station.json")), once)
        self.assertEqual(os.listdir(os.path.join(data, "backups")), backups)

    def test_a_damaged_file_is_left_alone_with_a_copy(self):
        data = self.put(None)
        open(os.path.join(data, "station.json"), "w").write("{not json")
        got = migrate.run(data, DEFAULT_SETTINGS, NOW)
        self.assertEqual(got["state"], "failed")
        self.assertIn("could not be read", got["said"])
        self.assertEqual(open(os.path.join(data, "station.json")).read(), "{not json", "not rewritten")
        self.assertTrue(os.path.isdir(os.path.join(data, "backups")))

    def test_a_stop_half_way_through_is_picked_up_again(self):
        data = self.put(fixtures()["one channel"], grids={"x.json": grid.empty()})
        name = migrate.backup(data, NOW, {})  # the backup was made, the station not yet replaced
        migrate._note(data, state="started", at=NOW, backup=name)
        got = migrate.run(data, DEFAULT_SETTINGS, NOW + 5)
        self.assertEqual(got["state"], "migrated")
        self.assertEqual(os.listdir(os.path.join(data, "backups")), [name], "the same backup is reused")
        left = os.path.join(data, "station.json.tmp")
        open(left, "w").write("{")  # a half-written file that was never put in place
        self.assertEqual(migrate.run(data, DEFAULT_SETTINGS)["state"], "current")
        self.assertTrue(model.is_v2(json.load(open(os.path.join(data, "station.json")))))

    def test_going_back_restores_the_files_and_keeps_what_it_replaced(self):
        st = fixtures()["many channels"]
        data = self.put(st, grids={"c1.json": {**grid.empty(), "note": "old"}})
        orig, orig_grid = sha(os.path.join(data, "station.json")), sha(os.path.join(data, "grid", "c1.json"))
        self.app.state()
        s = self.app.state()
        s["channels"][0]["name"] = "Changed after"
        self.app.save(s)
        json.dump({**grid.empty(), "note": "newer"}, open(os.path.join(data, "grid", "c1.json"), "w"))
        out = self.app.studio_op({"op": "revert"})
        self.assertIn("back as they were", out["said"])
        self.assertEqual(sha(os.path.join(data, "station.json")), orig)
        self.assertEqual(sha(os.path.join(data, "grid", "c1.json")), orig_grid)
        kept = [d for d in os.listdir(os.path.join(data, "backups")) if d.startswith("schema2")]
        self.assertEqual(len(kept), 1)
        self.assertEqual(json.load(open(os.path.join(data, "backups", kept[0], "station.json")))["channels"][0]["name"], "Changed after")
        s = self.app.state()  # stays on the old shape, and still works
        self.assertNotIn("schema", s)
        self.assertEqual(self.app.settings()["dog_corner"], "top_right", "back to Starboard's own values")
        self.assertEqual(self.app.opts_for(s, s["channels"][0])["corner"], "top_right" if s["channels"][0]["dog"].get("corner") is None else s["channels"][0]["dog"]["corner"])
        self.assertIn("up to date", self.app.studio_op({"op": "again"})["said"])
        self.assertEqual(self.app.state()["schema"], 2, "brought up to date again when asked")

    def test_going_back_without_a_backup_says_so(self):
        data = self.put(None)
        with self.assertRaises(FileNotFoundError):
            migrate.revert(data)


class Changes(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")

    def op(self, **body):
        return self.app.studio_op(body)["said"]

    def test_set_and_reset_for_a_network_and_a_channel(self):
        self.op(op="set", scope="network", id="main", key="dog_corner", value="bottom_left")
        self.assertEqual(self.app.settings()["dog_corner"], "bottom_left")
        self.op(op="set", scope="channel", id=self.cid, key="dog_corner", value="top_left")
        got = self.app.studio_get(f"channel/{self.cid}")["values"]["dog_corner"]
        self.assertEqual((got["value"], got["origin"]), ("top_left", "channel"))
        self.op(op="reset", scope="channel", id=self.cid, key="dog_corner")
        got = self.app.studio_get(f"channel/{self.cid}")["values"]["dog_corner"]
        self.assertEqual((got["value"], got["origin"]), ("bottom_left", "network"))
        self.op(op="reset", scope="network", id="main", key="dog_corner")
        self.assertEqual(self.app.studio_get(f"channel/{self.cid}")["values"]["dog_corner"]["origin"], "pack")

    def test_the_first_networks_animation_is_the_stations_and_its_pack_is_the_station_pack(self):
        self.op(op="set", scope="network", id="main", key="dog_anim_cards_in", value="fade")
        s = self.app.state()
        self.assertEqual(s["anim"]["anim_cards_in"], "fade")
        self.assertEqual(self.app.opts_for(s, s["channels"][0])["anim_cards_in"], "fade")
        self.op(op="set_pack", id="main", pack="station")
        self.assertEqual(self.app.state()["station_pack"], "station")
        s = self.app.state()
        s["station_pack"] = "example"  # the old pages write this one
        self.app.save(s)
        self.assertEqual(self.app.state()["networks"][0]["pack"], "example", "the two shapes stay the same")

    def test_bad_changes_are_refused_in_words(self):
        for body, words in (({"op": "set", "scope": "network", "id": "main", "key": "dog_corner", "value": "middle"}, "not one of the choices"),
                            ({"op": "set", "scope": "channel", "id": self.cid, "key": "promo_keep", "value": 3}, "follows its network"),
                            ({"op": "set", "scope": "network", "id": "main", "key": "promos", "value": "yes"}, "on or off"),
                            ({"op": "set", "scope": "network", "id": "nope", "key": "dog_corner", "value": "top_left"}, "gone"),
                            ({"op": "remove_network", "id": "main"}, "first network"),
                            ({"op": "add_network", "name": " "}, "name"), ({"op": "zzz"}, "Not a change")):
            with self.assertRaises(model.ModelError, msg=str(body)) as c:
                self.app.studio_op(body)
            self.assertIn(words, str(c.exception))

    def test_a_second_network_has_its_own_values_and_the_tier_is_shown(self):
        self.assertFalse(self.app.studio_get("model")["network_tier_shown"])
        self.op(op="add_network", name="Rex Kids")
        self.assertTrue(self.app.studio_get("model")["network_tier_shown"])
        nid = [n["id"] for n in self.app.studio_get("model")["networks"]][1]
        self.op(op="set", scope="network", id=nid, key="dog_size", value="large")
        self.op(op="set_network", id=self.cid, network=nid)
        self.assertEqual(self.app.opts_for(self.app.state(), self.app.state()["channels"][0])["size"], "large")
        with self.assertRaises(model.ModelError):
            self.op(op="remove_network", id=nid)  # a channel is in it
        self.op(op="set_network", id=self.cid, network="main")
        self.assertEqual(self.app.opts_for(self.app.state(), self.app.state()["channels"][0])["size"], "medium")
        self.op(op="remove_network", id=nid)
        self.assertEqual(len(self.app.studio_get("model")["networks"]), 1)

    def test_the_http_routes(self):
        import threading
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(("127.0.0.1", 0), self.app.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        import urllib.error
        import urllib.request
        base = f"http://127.0.0.1:{server.server_address[1]}/t/{self.app.state()['token']}/studio/api/"

        def call(path, body=None, ctype="application/json"):
            req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Content-Type": ctype}, method="POST" if body is not None else "GET")
            try:
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read())
            except urllib.error.HTTPError as e:
                return e.code, json.loads(e.read())
        code, got = call("model")
        self.assertEqual((code, got["schema"], got["channels"][0]["id"]), (200, 2, self.cid))
        code, got = call("op", {"op": "set", "scope": "network", "id": "main", "key": "promo_keep", "value": 4})
        self.assertEqual(code, 200)
        self.assertEqual(call(f"channel/{self.cid}")[1]["values"]["promo_keep"]["value"], 4)
        self.assertEqual(call("op", {"op": "set", "scope": "network", "id": "main", "key": "promo_keep", "value": "x"})[0], 400)
        self.assertEqual(call("op", {"op": "revert"}, ctype="text/plain")[0], 415)
        self.assertEqual(call("migration")[1]["backups"], [])
        bad = base.replace(self.app.state()["token"], "wrong")
        with self.assertRaises(urllib.error.HTTPError) as c:
            urllib.request.urlopen(bad + "model")
        self.assertEqual(c.exception.code, 404)


class Flags(unittest.TestCase):
    ENTRY = {"id": "e1", "dur": 1500, "title": "Show", "premiere": "2020-01-01", "group": "g1"}

    def test_auto_follows_the_premiere_date_and_the_flag_wins(self):
        now = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, 0))
        self.assertFalse(guide.is_new(self.ENTRY, now))
        self.assertTrue(guide.is_new({**self.ENTRY, "flag": "new"}, now))
        self.assertTrue(guide.is_new({**self.ENTRY, "premiere": "2026-11-25"}, now))
        self.assertFalse(guide.is_new({**self.ENTRY, "premiere": "2026-11-25", "flag": "repeat"}, now))
        self.assertTrue(guide.is_new({"premiere": "2026-11-25", "flag": "auto"}, now))
        self.assertEqual(guide.flag_of({"flag": "bogus"}), "auto")

    def test_a_grid_slot_flag_reaches_the_airing_the_guide_and_a_copy_of_the_day(self):
        doc, sid, _ = grid.add(grid.empty(), 0, 20 * 60, "film", {**self.ENTRY, "id": "f1", "dur": 3000}, NOW)
        doc, said = grid.set_flag(doc, sid, "new", NOW)
        self.assertIn("shown as New", said)
        monday = grid.week_start(NOW)
        entry = grid.week(doc, monday)[0]["entry"]
        self.assertEqual(entry["flag"], "new")
        self.assertNotIn("flag", doc["films"]["f1"], "the stored programme is not changed")
        self.assertEqual(grid.clean(json.loads(json.dumps(doc)))["slots"][0]["flag"], "new")
        doc2, _ = grid.copy_day(doc, 0, [3], NOW)
        self.assertEqual([s.get("flag") for s in doc2["slots"]], ["new", "new"])
        doc, said = grid.set_flag(doc, sid, "auto", NOW)
        self.assertNotIn("flag", doc["slots"][0])
        self.assertNotIn("flag", grid.week(doc, monday)[0]["entry"])
        with self.assertRaises(grid.GridError):
            grid.set_flag(doc, sid, "sometimes", NOW)
        xml = guide.xmltv([{"id": "aaaa0001", "name": "C", "number": 1, "on": True, "_grid": grid.set_flag(doc, sid, "repeat", NOW)[0]}],
                          "http://x", "S", start=monday + 20 * 3600, days=1)
        self.assertIn("<previously-shown/>", xml)
        self.assertNotIn("<new/>", xml)

    def test_a_channel_flag_on_the_automatic_line_up(self):
        entry = {**self.ENTRY, "dur": 600}
        era = {"from": 0, "lineup": [entry, {**entry, "id": "e2", "group": "g2"}], "order": "in_order"}
        ch = {"eras": [era], "flags": {"e1": "new", "g2": "repeat"}}
        got = {a["entry"]["id"]: a["entry"].get("flag") for a in schedule.Channel(ch).airings(0, 3600)}
        self.assertEqual(got, {"e1": "new", "e2": "repeat"})
        self.assertNotIn("flag", era["lineup"][0], "the stored line-up is not changed")

    def test_the_model_marks_a_programme(self):
        s = station([channel("A")])
        model.upgrade(s)
        cid = s["channels"][0]["id"]
        model.change(s, {"op": "flag", "id": cid, "programme": "e1", "flag": "repeat"})
        self.assertEqual(s["channels"][0]["flags"], {"e1": "repeat"})
        model.change(s, {"op": "flag", "id": cid, "programme": "e1", "flag": "auto"})
        self.assertEqual(s["channels"][0]["flags"], {})
        with self.assertRaises(model.ModelError):
            model.change(s, {"op": "flag", "id": cid, "programme": "e1", "flag": "x"})


class Manifest(unittest.TestCase):
    def test_eight_settings_stay_in_starboard_and_the_rest_moved(self):
        m = manifest("tv-station")
        keys = [x["key"] for x in m["settings"]]
        self.assertEqual([k for k in keys if k in inherit.KEPT], sorted(inherit.KEPT, key=keys.index))
        self.assertEqual(len([k for k in keys if k in inherit.KEPT]), 8)
        self.assertFalse(set(keys) & set(inherit.MOVED))
        self.assertEqual(set(keys) - set(inherit.KEPT), {"channels", "clips", "schedule", "pack", "styles"})
        defaults = {x["key"]: x.get("default") for x in m["settings"]}
        self.assertEqual({k: defaults[k] for k in ("station_name", "language", "picture", "most_at_once", "stop_after", "first_number", "guide_days")},
                         {k: DEFAULT_SETTINGS[k] for k in ("station_name", "language", "picture", "most_at_once", "stop_after", "first_number", "guide_days")})

    def test_the_moved_defaults_are_the_old_manifests(self):
        for k in inherit.MOVED:
            if k.startswith("dog_anim_"):
                continue
            old = DEFAULT_SETTINGS[k]
            new = inherit.dog.DEFAULTS[k[4:]] if k.startswith("dog_") else inherit.STATION_ONLY[k]
            self.assertEqual(str(new).lower(), str(old).lower(), k)


if __name__ == "__main__":
    unittest.main()
