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
sys.path.insert(0, os.path.join(ROOT, "tv-station"))
sys.path.insert(0, os.path.join(ROOT, "_shared"))
import app  # noqa: E402

SID, FID = "a" * 32, "c" * 32


def eps(n):
    return [{"id": f"{SID[:30]}{i:02d}", "dur": 1500, "title": "Harbour lights", "group": SID, "kind": "Episode", "s": 1, "e": i,
             "ep": f"Part {i}", "plot": "", "art": SID, "backdrop": SID} for i in range(1, n + 1)]


app.library.search = lambda jf, kind, words: [(SID, "Harbour lights")] if kind == "series" else [(FID, "A quiet harbour")]
app.library.lineup = lambda jf, src: eps(12) if src[0]["kind"] == "series" else [
    {"id": FID, "dur": 6000, "title": "A quiet harbour", "group": FID, "kind": "Movie", "year": 1999}]
app.jf = lambda *a, **k: {}
app.later_jellyfin = lambda: None
app.refresh_soon = lambda cid: None
if not app.state()["channels"]:
    app.channels_post({"action": "add", "value": "Comedy"})
    st = app.state()  # the studio's line-up view needs programmes read: one series and one film on the first channel (0.23.0)
    st["channels"][0]["sources"] = [{"kind": "series", "id": SID, "title": "Harbour lights"}, {"kind": "film", "id": FID, "title": "A quiet harbour"}]
    app.save(st)
    try:
        app.refresh_channel(st["channels"][0]["id"])
    except Exception as e:  # noqa: BLE001 - the studio view then shows the empty line-up
        print("line-up not read:", e, flush=True)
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
print("token", app.state()["token"], flush=True)
from http.server import ThreadingHTTPServer  # noqa: E402
srv = ThreadingHTTPServer(("127.0.0.1", PORT), app.Handler)
print("READY", flush=True)
srv.serve_forever()
