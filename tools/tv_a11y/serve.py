"""A made-up TV channel plug-in for the accessibility checks: the real app.py answering with made-up Jellyfin data (nothing real is read).
Usage: serve.py PORT DATA_DIR. Prints "token <token>" and "READY" when it answers."""
import json
import os
import sys

PORT, DATA = int(sys.argv[1]), os.path.abspath(sys.argv[2])
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
os.makedirs(DATA + "/run", exist_ok=True)
os.makedirs(DATA + "/data", exist_ok=True)
os.environ["PLUGIN_RUN"], os.environ["PLUGIN_DATA"] = DATA + "/run", DATA + "/data"
os.environ["STARBOARD_HOME_ADDRESS"] = f"http://127.0.0.1:{PORT}"
json.dump({"station_name": "Home TV"}, open(DATA + "/run/settings.json", "w"))
json.dump({"url": "http://jellyfin.invalid:8096", "api_key": "k"}, open(DATA + "/run/jellyfin.json", "w"))
open(DATA + "/run/key", "w").write("sbk_test")
# The studio's Broadcast packs and Media library (phase 4): a hand-off folder with one zip waiting, and a shared media folder with a folder in it.
os.makedirs(DATA + "/handoff", exist_ok=True)
open(DATA + "/handoff/Evening-continuity.zip", "wb").write(b"PK\x05\x06" + b"\0" * 18)
os.makedirs(DATA + "/media/evening", exist_ok=True)
os.environ["TV_HANDOFF"], os.environ["TV_MEDIA_ROOT"] = DATA + "/handoff", DATA + "/media"
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
sys.path.insert(0, os.path.join(ROOT, "_shared"))
import app  # noqa: E402

SID, FID = "a" * 32, "c" * 32


def eps(n):
    return [{"id": f"{SID[:30]}{i:02d}", "dur": 1500, "title": "Harbour lights", "group": SID, "kind": "Episode", "s": 1, "e": i,
             "ep": f"Part {i}", "plot": "", "art": SID, "backdrop": SID} for i in range(1, n + 1)]


app.library.search = lambda jf, kind, words: [(SID, "Harbour lights")] if kind == "series" else [(FID, "A quiet harbour")]
app.library.lineup = lambda jf, src, *rules: eps(12) if src[0]["kind"] == "series" else [
    {"id": FID, "dur": 6000, "title": "A quiet harbour", "group": FID, "kind": "Movie", "year": 1999}]
app.jf = lambda *a, **k: {}
# The library picker and the names of what a channel shows (DASH-772): a made-up library of 30 series, 6 films and the decades.
_LIB = {"series": [(SID, "Harbour lights", "1 season, 12 episodes")] + [(f"{i:032x}", f"Series number {i}", "2 seasons, 20 episodes") for i in range(1, 31)],
        "film": [(FID, "A quiet harbour", "1999")] + [(f"{0xf00 + i:032x}", f"Film number {i}", "1 h 40 min") for i in range(1, 7)]}
_LIB["decade"] = [(str(d), f"The {d}s", "Decade") for d in (2010, 2000, 1990, 1980, 1970)]
_LIB["genre"] = [(g, g, "Genre") for g in ("Comedy", "Drama", "Science fiction")]
app.library.browse = lambda jf, kind, words, start, limit=12: ([x for x in _LIB.get(kind, []) if words.lower() in x[1].lower()][start:start + limit],
                                                               len([x for x in _LIB.get(kind, []) if words.lower() in x[1].lower()]))
# Set up a channel (DASH-854, from Make a channel for me): made-up actors, directors and networks from Jellyfin's own search
app.library.people = lambda jf, words: [(f"{0xa00 + i:032x}", n, "Actor or director") for i, n in enumerate(("Tom Hanks", "Hannah Gadsby")) if words and words.lower() in n.lower()]
app.library.studios = lambda jf, words: [(f"{0xb00 + i:032x}", n, "Network") for i, n in enumerate(("BBC One", "Channel 4")) if words.lower() in n.lower()]
app.library.names = lambda jf, ids: {i: n for k in _LIB.values() for i, n, _ in k if i in ids}
app.library.genre_counts = lambda jf: [("Comedy", 12), ("Drama", 9), ("Science fiction", 4), ("Family", 3)]  # Fill it for me (DASH-854)
_ready = app.setup_ready
app.setup_ready = lambda: [{**x, "ok": True} for x in _ready()]  # the ready check passes here; its own check fakes a missing Jellyfin
app.later_jellyfin = lambda: None
app.refresh_soon = lambda cid: None
if not app.state()["channels"]:
    app.studio_op({"op": "channel_add", "name": "Comedy"})
    app.studio_op({"op": "channel_add", "name": "Films"})
    app.studio_op({"op": "channel_add", "name": "Late night"})
    st = app.state()  # the studio's line-up view needs programmes read: one series and one film on the first channel (0.23.0)
    st["channels"][0]["sources"] = [{"kind": "series", "id": SID, "name": "Harbour lights"}, {"kind": "film", "id": FID, "name": "A quiet harbour"}]
    app.save(st)
    try:
        app.refresh_channel(st["channels"][0]["id"])
    except Exception as e:  # noqa: BLE001 - the studio view then shows the empty line-up
        print("line-up not read:", e, flush=True)
# A week with a series on Monday at 19:30 and a film on Saturday at 21:00, and a break grid, for the schedule and breaks views (0.24.0).
_cid = app.state()["channels"][0]["id"]
if not app.grid_doc(_cid):
    app.grid_op({"cid": _cid, "op": "add", "kind": "series", "id": SID, "day": 0, "start": 19 * 60 + 30, "start_mode": "first"})
    app.grid_op({"cid": _cid, "op": "add", "kind": "film", "id": FID, "day": 5, "start": 21 * 60})
    _g = {"cid": _cid, "grid": "between"}
    for _o in ({"op": "clear", "column": 0}, {"op": "add", "kind": "bumper", "column": 0}, {"op": "add", "kind": "promo", "column": 0},
               {"op": "add", "kind": "holding", "column": 0}, {"op": "add", "kind": "ident", "column": 0}, {"op": "length", "column": 0, "seconds": 120}):
        app.breaks_op({**_g, "op": _o})
# A made-up pack (one short title clip, suggestions) and music volume, so the music page has something to show (0.20.0).
sys.path.insert(0, os.path.join(ROOT, "tools", "tv_a11y"))
import fixtures  # noqa: E402
import musicpage  # noqa: E402
import pack  # noqa: E402
work = os.path.join(DATA, "work")
if not os.path.isdir(os.path.join(DATA, "data", "music-pool", "volumes")):
    os.makedirs(work, exist_ok=True)
    tracks = fixtures.volume(os.path.join(work, "vol"))
    musicpage.install_volume(fixtures.zip_folder(os.path.join(work, "vol"), os.path.join(work, "vol.zip")))
    fixtures.tiny_pack(os.path.join(work, "pack"), suggested=tracks[:2] + [dict(tracks[0], id="gone", title="Not here", sha256="f" * 64)])
    os.makedirs(os.path.join(DATA, "data", "packs"), exist_ok=True)
    pack.install_zip(fixtures.zip_folder(os.path.join(work, "pack"), os.path.join(work, "pack.zip")), app.pack_dir("station"), os.path.join(work, "stage"))
    st = app.state()
    st["station_pack"] = "station"
    app.save(st)
# Made-up clips on the station's lists, one of them also on the channel, and one pack being made, for the media and pack views.
_st = app.state()
if not _st["shared"].get("extras"):
    for _role, _n in (("idents", 3), ("extras", 2), ("clips", 2), ("psa", 1)):
        _st["shared"][_role] = [{"id": f"{_role[:2]}{i}", "src": f"file:{_role}-{i}.mp4", "dur": 8.0 + i, "title": f"{_role}-{i}.mp4", "role": _role, "has_audio": i % 2 == 0} for i in range(_n)]
    app.save(_st)
if not app.stylepage.listing():
    app.stylepage.op({"op": "new"})
    _kid = app.stylepage.listing()[0]["id"]
    app.stylepage.op({"op": "set", "kit": _kid, "name": "Harbour evening", "colours": ["#10202C", "#777777"]})
# A copy of the settings from before the studio, so Go back has something to go back to (phase 4).
import time  # noqa: E402
import migrate  # noqa: E402
if not migrate.note(app.sbplugin.DATA).get("backup"):
    migrate._note(app.sbplugin.DATA, state="done", at=time.time(), backup=migrate.backup(app.sbplugin.DATA, time.time()))
print("token", app.state()["token"], flush=True)
from http.server import ThreadingHTTPServer  # noqa: E402
srv = ThreadingHTTPServer(("127.0.0.1", PORT), app.Handler)
print("READY", flush=True)
srv.serve_forever()
