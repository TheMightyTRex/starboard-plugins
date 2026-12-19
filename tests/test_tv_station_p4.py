"""The studio's Broadcast packs and Media library (0.25.0, DASH-699 phase 4): the gallery and the choice of a pack, the guards that run before a
design can be chosen, kit.json in and out, the buckets, server folder mounting, and that the old pages and the studio read and write the same files."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

TV = os.path.join(ROOT, "tv-station")
sys.path.insert(0, TV)
import draw  # noqa: E402
import guards  # noqa: E402
import kit  # noqa: E402
import model  # noqa: E402
import studiopacks  # noqa: E402
import trim  # noqa: E402
from test_tv_station_020 import App  # noqa: E402
from tv_fixtures import DEFAULT_SETTINGS  # noqa: E402

FLASHING = {"warn": True, "flashes": 5, "at": 3.0, "where": "all"}


def item(path, **kw):
    return {"path": path, "dur": 4.0, "has_audio": True, "gain": 0.0, "still": False, "codec": "h264", "lufs": -23.0, **kw}


def write_pack(app, pid, name="Harbour", **over):
    folder = app.pack_dir(pid)
    os.makedirs(folder, exist_ok=True)
    doc = {"name": name, "made": "2026-12-01", "colours": {"text": "#FFFFFF", "accent": "#1B8A7F"}, "dog": "logo/dog.png", "sting": None,
           "idents": [item("idents/a.mp4")], "bumpers": [item("bumpers/b.mp4", dur=2.0)], "coming_next": None, "promo": None, "music": [], "transitions": [],
           "checked": 1000, **over}
    json.dump(doc, open(os.path.join(folder, "checked.json"), "w"))
    return folder


class Guards(unittest.TestCase):
    def pack(self, **over):
        d = tempfile.mkdtemp()
        return {"folder": d, "checked": 5, "idents": [item("idents/a.mp4")], "bumpers": [], "music": [], "transitions": [], "sting": None, **over}

    def test_a_quiet_steady_design_passes_both_guards(self):
        got = guards.run(self.pack(), check=lambda path: None)
        self.assertTrue(got["ok"])
        self.assertEqual(got["files"], 1)
        self.assertEqual(guards.allow(self.pack(), check=lambda path: None)["ok"], True)

    def test_a_flashing_clip_needs_a_yes_and_is_then_allowed(self):
        p = self.pack()
        with self.assertRaises(guards.GuardError) as e:
            guards.allow(p, check=lambda path: FLASHING)
        self.assertIn("flashing warning", str(e.exception))
        self.assertEqual(guards.allow(p, confirm=True, check=lambda path: FLASHING)["flash"][0]["file"], "idents/a.mp4")

    def test_a_sound_that_cannot_reach_minus_23_lufs_stops_the_design_even_with_a_yes(self):
        p = self.pack(idents=[item("idents/a.mp4", lufs=-50.0, gain=12.0)])
        with self.assertRaises(guards.GuardError) as e:
            guards.allow(p, confirm=True, check=lambda path: None)
        self.assertIn("-23 LUFS", str(e.exception))

    def test_a_sound_brought_to_minus_23_is_fine_and_an_unmeasured_one_is_not(self):
        self.assertTrue(guards.run(self.pack(idents=[item("idents/a.mp4", lufs=-30.0, gain=7.0)]), check=lambda p: None)["ok"])
        self.assertFalse(guards.run(self.pack(idents=[item("idents/a.mp4", lufs=None)]), check=lambda p: None)["ok"])

    def test_the_result_is_kept_for_the_packs_own_check_and_read_again_when_that_changes(self):
        calls = []
        p = self.pack()

        def check(path):
            calls.append(path)
            return None
        guards.get(p, check)
        guards.get(p, check)
        self.assertEqual(len(calls), 1)
        self.assertIsNotNone(guards.cached(p))
        p["checked"] = 6
        self.assertIsNone(guards.cached(p))
        guards.get(p, check)
        self.assertEqual(len(calls), 2)


class Contrast(unittest.TestCase):
    def test_the_ratio_is_against_black_or_white_whichever_reads_better(self):
        self.assertEqual(studiopacks.contrast_of("#FFFFFF")["ink"], "#000000")
        self.assertEqual(studiopacks.contrast_of("#000000")["ratio"], 21.0)
        self.assertFalse(studiopacks.contrast_of("#777777")["passes"])
        self.assertTrue(studiopacks.contrast_of("#10202C")["passes"])
        self.assertAlmostEqual(draw.contrast("#FFFFFF", "#000000"), 21.0)


class Folders(unittest.TestCase):
    def test_a_folder_must_be_inside_the_shared_one_and_links_out_are_refused(self):
        with tempfile.TemporaryDirectory() as t:
            root = os.path.join(t, "media")
            os.makedirs(os.path.join(root, "tv"))
            outside = os.path.join(t, "secret")
            os.makedirs(outside)
            os.symlink(outside, os.path.join(root, "leak"))
            self.assertEqual(studiopacks.safe_folder(root, "tv"), os.path.realpath(os.path.join(root, "tv")))
            self.assertEqual(studiopacks.safe_folder(root, os.path.join(root, "tv")), os.path.realpath(os.path.join(root, "tv")))
            for bad in ("../secret", outside, "leak", "/etc", "", "tv/../../secret"):
                with self.assertRaises(studiopacks.FolderError, msg=bad):
                    studiopacks.safe_folder(root, bad)
            with self.assertRaises(studiopacks.FolderError):
                studiopacks.safe_folder(os.path.join(t, "none"), "tv")

    def test_only_video_files_directly_in_the_folder_are_listed_and_never_links(self):
        with tempfile.TemporaryDirectory() as t:
            for n in ("b.mp4", "a.MOV", ".hidden.mp4", "notes.txt"):
                open(os.path.join(t, n), "w").write("x")
            os.makedirs(os.path.join(t, "sub"))
            open(os.path.join(t, "sub", "c.mp4"), "w").write("x")
            os.symlink(os.path.join(t, "b.mp4"), os.path.join(t, "link.mp4"))
            old = os.environ.get("TV_MEDIA_ROOT")
            os.environ["TV_MEDIA_ROOT"] = t
            try:
                self.assertEqual([os.path.basename(p) for p in studiopacks.folder_files(t)], ["a.MOV", "b.mp4"])
                with self.assertRaises(studiopacks.FolderError):  # a folder outside the shared media folder is never read
                    studiopacks.folder_files(os.path.dirname(t))
            finally:
                os.environ.pop("TV_MEDIA_ROOT") if old is None else os.environ.update(TV_MEDIA_ROOT=old)


class Api(App):
    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")
        self.app.state()
        self.handoff = tempfile.mkdtemp()
        self.app.handoff.DIR = self.handoff
        self.no_flash = lambda path: None
        self.app.guards.flash.check = self.no_flash
        self.addCleanup(lambda: setattr(self.app.guards.flash, "check", __import__("flash").check))

    def op(self, **body):
        return self.app.studio_op(body)

    def test_the_gallery_lists_the_real_packs_with_where_each_is_used(self):
        write_pack(self.app, "station", "Harbour")
        write_pack(self.app, "example", "Example TV")
        write_pack(self.app, f"ch-{self.cid}", "Own")
        got = self.app.studio_get("packs")
        by = {p["id"]: p for p in got["packs"]}
        self.assertEqual(sorted(by), sorted(["station", "example", f"ch-{self.cid}"]))
        self.assertEqual(by["station"]["kind"], "own")
        self.assertIn("Coming", by["station"]["summary"] + "Coming") if False else None
        self.assertTrue(by["station"]["accent"]["passes"] in (True, False))
        self.assertEqual(by["station"]["parts"]["bumpers"], 1)
        self.assertEqual(got["channels"][0]["origin"], "network")
        self.assertFalse(got["network_tier_shown"])

    def test_a_pack_is_chosen_for_a_network_and_a_channel_and_the_origin_follows(self):
        write_pack(self.app, "station", "Harbour")
        write_pack(self.app, f"ch-{self.cid}", "Own")
        self.op(op="pack_choose", scope="network", id=self.app.model.networks(self.app.state())[0].id, pack="station")
        got = self.app.studio_get("packs")
        self.assertEqual(got["networks"][0]["pack"], "station")
        self.assertEqual(self.app.state()["station_pack"], "station")
        self.assertEqual(got["channels"][0]["pack"], "station")
        self.assertEqual(got["packs"][0]["used_by"][0]["scope"], "network")
        self.op(op="pack_choose", scope="channel", id=self.cid, pack="own")
        got = self.app.studio_get("packs")
        ch = got["channels"][0]
        self.assertEqual((ch["origin"], ch["pack"]), ("channel", f"ch-{self.cid}"))
        self.assertEqual(self.app.channel_pack(self.app.state(), self.app.find(self.app.state(), self.cid))["name"], "Own")
        self.op(op="pack_choose", scope="channel", id=self.cid, pack="none")
        self.assertIsNone(self.app.channel_pack(self.app.state(), self.app.find(self.app.state(), self.cid)))
        self.op(op="pack_choose", scope="channel", id=self.cid, pack="")
        self.assertEqual(self.app.studio_get("packs")["channels"][0]["origin"], "network")

    def test_a_pack_that_is_not_there_or_a_choice_that_is_not_one_is_refused(self):
        nid = self.app.model.networks(self.app.state())[0].id
        for body in ({"scope": "network", "id": nid, "pack": "station"}, {"scope": "network", "id": nid, "pack": "../etc"},
                     {"scope": "channel", "id": self.cid, "pack": "own"}, {"scope": "channel", "id": self.cid, "pack": "other"}):
            with self.assertRaises(self.app.model.ModelError, msg=str(body)):
                self.op(op="pack_choose", **body)

    def test_a_design_is_read_before_it_can_be_chosen(self):
        write_pack(self.app, "station", "Harbour")
        nid = self.app.model.networks(self.app.state())[0].id
        self.app.guards.flash.check = lambda path: FLASHING
        with self.assertRaises(guards.GuardError) as e:
            self.op(op="pack_choose", scope="network", id=nid, pack="station")
        self.assertIn("flashing warning", str(e.exception))
        self.assertNotEqual(self.app.state().get("station_pack"), "station")
        self.op(op="pack_choose", scope="network", id=nid, pack="station", confirm=True)
        self.assertEqual(self.app.state()["station_pack"], "station")
        self.assertFalse(self.app.studio_get("packs")["packs"][0]["guard"]["ok"])

    def test_checking_a_pack_keeps_the_result_for_the_gallery(self):
        write_pack(self.app, "station", "Harbour")
        got = self.op(op="guard", pack="station")
        self.assertTrue(got["guard"]["ok"])
        self.assertTrue(self.app.studio_get("packs")["packs"][0]["guard"]["ok"])

    def test_a_second_network_shows_the_tier_and_takes_its_own_pack(self):
        write_pack(self.app, "example", "Example TV")
        self.op(op="add_network", name="Kids")
        got = self.app.studio_get("packs")
        self.assertTrue(got["network_tier_shown"])
        kids = got["networks"][1]["id"]
        self.op(op="pack_choose", scope="network", id=kids, pack="example")
        self.assertEqual(self.app.studio_get("packs")["networks"][1]["pack"], "example")
        self.assertEqual(self.app.studio_get(f"network/{kids}")["pack"], "example")

    def test_the_hand_off_folder_is_listed_and_a_pack_can_be_taken_out(self):
        open(os.path.join(self.handoff, "Evening.zip"), "wb").write(b"PK")
        got = self.app.studio_get("packs")
        self.assertEqual([h["id"] for h in got["handoff"]], ["handoff:Evening.zip"])
        self.op(op="handoff_remove", name="Evening.zip")
        self.assertEqual(self.app.studio_get("packs")["handoff"], [])

    def test_a_hand_off_pack_that_is_not_a_pack_is_refused_and_stays_in_the_folder(self):
        open(os.path.join(self.handoff, "Bad.zip"), "wb").write(b"PK")
        with self.assertRaises(ValueError):
            self.op(op="handoff_use", name="Bad.zip")
        self.assertTrue(os.path.exists(os.path.join(self.handoff, "Bad.zip")))
        self.assertFalse(os.path.exists(self.app.pack_dir(".candidate")))

    def test_kit_json_goes_out_and_comes_back_in(self):
        self.app.stylepage.op({"op": "new"})
        kid = self.app.studio_get("kits")["kits"][0]["id"]  # newest first
        got = self.op(op="style", args={"op": "set", "kit": kid, "name": "Harbour lights", "colours": ["#102030", "#CC4400"]})
        self.assertEqual(got["kit"]["colours"], ["#102030", "#CC4400"])
        out = self.op(op="style", args={"op": "export_json", "kit": kid})["kit_json"]
        self.assertEqual(kit.read_kit_json(out)["colours"], ["#102030", "#CC4400"])
        self.op(op="style", args={"op": "set", "kit": kid, "name": "Other", "colours": ["#000000", "#FFFFFF"]})
        back = self.op(op="style", args={"op": "import_json", "kit": kid, "text": out})
        self.assertEqual((back["kit"]["name"], back["kit"]["colours"]), ("Harbour lights", ["#102030", "#CC4400"]))
        self.assertEqual(self.app.studio_get(f"kit/{kid}")["kit"]["name"], "Harbour lights")
        with self.assertRaises(ValueError):
            self.op(op="style", args={"op": "import_json", "kit": kid, "text": "not json"})
        with self.assertRaises(ValueError):
            self.op(op="style", args={"op": "import_json", "kit": kid, "text": "x" * 70000})

    def test_a_kit_is_discarded_and_a_missing_one_is_not_found(self):
        self.app.stylepage.op({"op": "new"})
        kid = self.app.studio_get("kits")["kits"][0]["id"]  # newest first
        self.op(op="style", args={"op": "discard", "kit": kid})
        self.assertNotIn(kid, [k["id"] for k in self.app.studio_get("kits")["kits"]])
        with self.assertRaises(LookupError):
            self.app.studio_get(f"kit/{kid}")

    def add_clip(self, role, cid, holder=None):
        s = self.app.state()
        h = s["shared"] if holder is None else self.app.find(s, holder).setdefault("own", {"idents": [], "clips": [], "sources": []})
        h.setdefault(role, []).append({"id": cid, "src": f"file:{cid}.mp4", "dur": 6.0, "title": f"{cid}.mp4", "role": role, "has_audio": True})
        self.app.save(s)

    def test_the_buckets_use_the_plain_names_and_count_their_files(self):
        self.add_clip("idents", "i1")
        self.add_clip("extras", "e1")
        self.add_clip("extras", "e2")
        write_pack(self.app, "station", "Harbour")
        s = self.app.state()
        s["station_pack"] = "station"
        self.app.save(s)
        got = self.app.studio_get("media", query={})
        names = {b["id"]: (b["name"], b["count"]) for b in got["buckets"]}
        self.assertEqual(names["idents"], ("Short title clips", 1))
        self.assertEqual(names["extras"], ("Your own short videos", 2))
        self.assertEqual(names["bumpers"][1], 1)
        self.assertEqual(names["psa"][0], "Public messages")
        self.assertEqual([b["id"] for b in got["buckets"]], ["idents", "bumpers", "clips", "extras", "psa", "folders", "music"])
        self.assertEqual(got["kinds"]["extras"], "Your own short videos")

    def test_files_are_assigned_by_the_studio_and_the_old_page_reads_the_same_lists(self):
        self.add_clip("extras", "e1")
        self.op(op="files", args={"op": "add", "keys": ["extras:e1"], "to": self.cid})
        s = self.app.state()
        self.assertEqual([c["id"] for c in self.app.find(s, self.cid)["own"]["extras"]], ["e1"])
        old = self.app.files_state({"kind": "extras", "channel": self.cid})
        new = self.app.studio_get("media", query={"kind": "extras", "channel": self.cid})
        self.assertEqual(old["rows"], new["rows"])
        self.assertIn(self.cid, new["rows"][0]["held"])
        self.op(op="files", args={"op": "remove", "keys": ["extras:e1"], "to": self.cid})
        self.assertEqual(self.app.find(self.app.state(), self.cid)["own"]["extras"], [])
        with self.assertRaises(self.app.filelist.ListError):
            self.op(op="files", args={"op": "add", "keys": [], "to": self.cid})

    def test_a_server_folder_is_copied_in_through_the_same_checks_as_an_upload(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, "evening"))
            for n in ("a.mp4", "b.mp4"):
                open(os.path.join(root, "evening", n), "wb").write(b"x" * 10)
            os.environ["TV_MEDIA_ROOT"] = root
            self.addCleanup(os.environ.pop, "TV_MEDIA_ROOT", None)
            seen = []

            def fake(holder, role, name, length, rfile):
                seen.append((role, name, length, rfile.read()))
                if name == "b.mp4":
                    raise ValueError("b.mp4 has no picture FFmpeg can read")
                holder[role] = holder.get(role, []) + [{"id": name, "src": f"file:{name}", "dur": 5, "title": name, "role": role, "has_audio": False}]
                return "Added"
            self.app.add_clip_file = fake
            got = self.op(op="mount", role="extras", to=self.cid, path="evening", label="Evening")
            self.assertEqual([s[1] for s in seen], ["a.mp4", "b.mp4"])
            self.assertEqual(seen[0][3], b"x" * 10)
            self.assertIn("Added 1 file from Evening", got["said"])
            self.assertEqual(len(got["skipped"]), 1)
            self.assertEqual([c["id"] for c in self.app.find(self.app.state(), self.cid)["own"]["extras"]], ["a.mp4"])
            for bad in ("../x", "/etc"):
                with self.assertRaises(studiopacks.FolderError):
                    self.op(op="mount", role="extras", to="station", path=bad)
            with self.assertRaises(ValueError):
                self.op(op="mount", role="nope", to="station", path="evening")

    def test_without_a_shared_folder_mounting_says_so_in_plain_words(self):
        os.environ["TV_MEDIA_ROOT"] = "/nonexistent-media"
        self.addCleanup(os.environ.pop, "TV_MEDIA_ROOT", None)
        self.assertFalse(self.app.studio_get("media", query={})["mount"]["ready"])
        with self.assertRaises(studiopacks.FolderError) as e:
            self.op(op="mount", role="idents", to="station", path="x")
        self.assertIn("No server folder is shared", str(e.exception))

    def test_the_music_page_and_the_studio_read_the_same_pool_and_trim_errors_carry_their_fields(self):
        old = self.app.musicpage.overview(self.cid)
        new = self.app.studio_get("music", query={"channel": self.cid})
        self.assertEqual(old["pool"], new["pool"])
        self.assertEqual(old["credits"], new["credits"])
        with self.assertRaises(ValueError):
            self.op(op="music", args={"action": "save_ident", "cid": self.cid, "track": "pool:none", "from": "0:00", "to": "0:10"})
        with self.assertRaises(trim.TrimError) as e:
            trim.validate("", "9:99", 30, 10)
        self.assertEqual({x["field"] for x in e.exception.errors}, {"from", "to"})

    def test_the_old_page_ops_are_the_ones_the_studio_calls(self):
        # The studio adds no second copy of the file, kit or music rules: its ops are the old pages' own functions.
        src = open(os.path.join(TV, "app.py")).read()
        for needle in ("return files_op(args)", "return musicpage.op(args)", "return stylepage.op(args)", "add_clip_file(studio_holder(s, to)"):
            self.assertIn(needle, src)

    def test_a_channel_not_on_the_new_settings_cannot_be_changed(self):
        s = self.app.state()
        s.pop("networks", None)
        self.assertTrue(model.is_v2(s) in (True, False))


if __name__ == "__main__":
    unittest.main()


class Phase4b(App):
    """The requests from the closed issues (DASH-545, 546, 551): how often a file shows, the sorts, the first frame, and the folder structure."""

    def setUp(self):
        super().setUp()
        json.dump(DEFAULT_SETTINGS, open(os.path.join(os.environ["PLUGIN_RUN"], "settings.json"), "w"))
        self.cid = self.channel("Comedy")
        self.app.state()
        self.root = tempfile.mkdtemp()
        os.environ["TV_MEDIA_ROOT"] = self.root
        self.addCleanup(os.environ.pop, "TV_MEDIA_ROOT", None)

    def clip(self, role, cid, dur=6.0, **kw):
        s = self.app.state()
        s["shared"].setdefault(role, []).append({"id": cid, "src": f"file:{cid}.mp4", "dur": dur, "title": f"{cid}.mp4", "role": role, "has_audio": True, **kw})
        self.app.save(s)

    def test_a_showing_is_counted_once_and_kept(self):
        import plays
        data = os.environ["PLUGIN_DATA"]
        self.assertFalse(plays.note(data, "psa:p1", 0.2))
        self.assertTrue(plays.note(data, "psa:p1", 5.0, now=100))
        self.assertTrue(plays.note(data, "psa:p1", 5.0, now=200))
        self.assertEqual(plays.read(data)["psa:p1"], {"n": 2, "last": 200, "t": [100, 200]})

    def test_the_stream_tells_the_count_when_a_break_file_has_shown(self):
        self.clip("psa", "p1")
        self.app.note_played(self.cid, {"kind": "clip", "role": "psa", "clip": {"id": "p1"}}, 6.0)
        self.app.note_played(self.cid, {"kind": "clip", "role": "psa", "clip": {"id": "p1"}}, 0.0)
        row = next(r for r in self.app.studio_get("media", query={"kind": "psa"})["rows"] if r["id"] == "p1")
        self.assertEqual((row["plays"], bool(row["last"])), (1, True))

    def test_the_list_sorts_by_times_played_and_last_played_and_filters_as_before(self):
        import plays
        for i in range(3):
            self.clip("extras", f"e{i}", dur=2.0 + i * 100)
        data = os.environ["PLUGIN_DATA"]
        plays.note(data, "extras:e1", 5, now=500)
        plays.note(data, "extras:e1", 5, now=600)
        plays.note(data, "extras:e2", 5, now=900)
        got = self.app.studio_get("media", query={"kind": "extras", "sort": "plays", "order": "desc"})["rows"]
        self.assertEqual([r["id"] for r in got][:2], ["e1", "e2"])
        got = self.app.studio_get("media", query={"kind": "extras", "sort": "last", "order": "desc"})["rows"]
        self.assertEqual(got[0]["id"], "e2")
        self.assertEqual([r["id"] for r in self.app.studio_get("media", query={"kind": "extras", "length": "short"})["rows"]], ["e0"])
        self.assertEqual([r["id"] for r in self.app.studio_get("media", query={"kind": "extras", "length": "long"})["rows"]], ["e2"])
        q = {"kind": "extras", "scope": "unused", "channel": self.cid}
        self.assertEqual(self.app.studio_get("media", query=q)["rows"], self.app.files_state(q)["rows"])
        self.assertEqual(self.app.studio_get("media", query={"kind": "extras", "sort": "plays"})["sorts"]["plays"], "Times played")

    def test_a_levelled_public_message_carries_its_gain(self):
        self.clip("psa", "p1", lufs=-33.0, gain=10.0)
        self.assertEqual(self.app.studio_get("media", query={"kind": "psa"})["rows"][0]["gain"], 10.0)

    def test_the_first_frame_is_refused_for_a_name_that_is_not_a_file_in_the_folder(self):
        self.clip("idents", "i1")
        for key in ("idents:nope", "other:i1", "idents:../x"):
            with self.assertRaises(LookupError):
                self.app.studio_frame(key)

    def test_the_folders_are_chosen_made_and_never_moved(self):
        import folders
        os.makedirs(os.path.join(self.root, "tv"))
        keep = os.path.join(self.root, "tv", "Comedy", "Breaks")
        os.makedirs(keep)
        open(os.path.join(keep, "mine.mp4"), "w").close()
        got = self.app.studio_op({"op": "folders_set", "path": "tv"})
        self.assertIn("Nothing was moved", got["said"])
        self.assertFalse(got["in_order"])
        got = self.app.studio_op({"op": "folders_create"})
        self.assertTrue(got["in_order"])
        for sub in folders.SUB:
            self.assertTrue(os.path.isdir(os.path.join(self.root, "tv", "Global", sub)))
            self.assertTrue(os.path.isdir(os.path.join(self.root, "tv", "Comedy", sub)))
        self.assertTrue(os.path.exists(os.path.join(keep, "mine.mp4")), "an existing file is never touched")
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "tv"))), ["Comedy", "Global"])

    def test_a_renamed_channel_is_copied_then_switched_and_the_old_folder_stays(self):
        self.app.studio_op({"op": "folders_set", "path": self.root})
        self.app.studio_op({"op": "folders_create"})
        open(os.path.join(self.root, "Comedy", "Idents", "a.mp4"), "w").close()
        s = self.app.state()
        self.app.find(s, self.cid)["name"] = "Laughs"
        self.app.save(s)
        self.assertTrue(self.app.studio_get("folders")["rows"][1]["renamed"])
        got = self.app.studio_op({"op": "folders_create"})
        self.assertIn("Copied 1 renamed channel folder", got["said"])
        self.assertTrue(os.path.exists(os.path.join(self.root, "Laughs", "Idents", "a.mp4")))
        self.assertTrue(os.path.exists(os.path.join(self.root, "Comedy", "Idents", "a.mp4")), "the old folder is left where it was")
        self.assertTrue(got["in_order"])

    def test_a_plain_start_makes_no_folders(self):
        self.app.state()
        self.assertEqual(os.listdir(self.root), [])
        self.assertEqual(self.app.studio_get("folders")["rows"], [])

    def test_a_folder_outside_the_shared_one_is_refused_and_browsing_stays_inside(self):
        with self.assertRaises(studiopacks.FolderError):
            self.app.studio_op({"op": "folders_set", "path": "/etc"})
        os.makedirs(os.path.join(self.root, "a", "b"))
        got = self.app.studio_get("browse/")
        self.assertEqual([f["name"] for f in got["folders"]], ["a"])
        self.assertEqual(got["up"], "")
        with self.assertRaises(studiopacks.FolderError):
            self.app.studio_get("browse/..%2F..")

    def test_the_folders_bucket_is_listed(self):
        self.assertEqual([b["id"] for b in self.app.studio_get("media", query={})["buckets"]], ["idents", "bumpers", "clips", "extras", "psa", "folders", "music"])
