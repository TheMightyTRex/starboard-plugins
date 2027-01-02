"""Create your own radio station: a station of your own music, with jingles, and a top of the hour with a bed, pips and
words. Python's standard library plus FFmpeg and eSpeak NG for the sound. Nothing plays until someone listens.

- The page sets the station up (its folder in the shared radio folder), chooses folders and files, and keeps the rules.
- /live.mp3 is the station. While anyone listens, the engine plays the planner's items into it; otherwise it rests.
- Radio plays it like any other station: "Add to Radio" puts its address in Radio's list (and so in Jellyfin's Live TV).
"""
import json
import os
import re
import secrets
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import blocks as blocklib
import config
import engine
import example_pack
import library
import planner
import roots
import safepath
import setup_api
import shows
import tfl
import voices
import weather
from page import PAGE
from sbplugin import BadRequest, before_update, after_update, fetch, keep, read_json_body, remember, setting

STATIC = {"/ds-tokens.css": ("ds-tokens.css", "text/css"), "/ds-components.css": ("ds-components.css", "text/css"),
          "/theme.js": ("theme.js", "text/javascript")}
HERE = os.path.dirname(os.path.abspath(__file__))
SUBFOLDERS = ("jingles", "beds", "pips", "toh")
_cache_lock = threading.Lock()
_lib = {"tracks": [], "jingles": [], "beds": [], "pips": None, "blocks": {}, "at": 0}
HUB = engine.Hub(most=int(os.environ.get("MOST_LISTENERS", "16")))


def station():
    s = remember("station", {})
    return {**config.DEFAULTS, **s} if isinstance(s, dict) else dict(config.DEFAULTS)


def address():
    return str(setting("station_address", "") or "").strip().rstrip("/")


def stream_url():
    return (address() or "http://<this server>:<its port>") + "/live.mp3"


def tz_offset():
    return time.localtime().tm_gmtoff or 0


_scan_lock = threading.Lock()


def rescan():
    """Reads the tags of the music, jingles, beds and pips file (slow the first time, quick after). One scan at a time."""
    with _scan_lock:
        c = station()
        cache = remember("library_cache", {})
        cache = cache if isinstance(cache, dict) else {}
        tracks, jingles, beds = (library.scan(c[k], cache) for k in ("music", "jingles", "beds"))
        pips = library.scan([c["pips_file"]], cache) if c["pips_file"] else []
        per_block = {b["id"]: {"jingle_tracks": library.scan(b["jingles"], cache), "bed_tracks": library.scan([b["bed"]], cache) if b["bed"] else []}
                     for b in c["blocks"]}
        keep("library_cache", cache)
        with _cache_lock:
            _lib.update(tracks=tracks, jingles=jingles, beds=beds, pips=pips[0] if pips else None, blocks=per_block, at=time.time())


def counts():
    with _cache_lock:
        return {"tracks": len(_lib["tracks"]), "no_year": sum(1 for t in _lib["tracks"] if not t.get("year")),
                "jingles": len(_lib["jingles"]), "beds": len(_lib["beds"]), "scanned": bool(_lib["at"])}


def warning():
    c = station()
    if not c["folder"]:
        return ""
    n = counts()
    if not address():
        return "Station address is not set in this plug-in's settings, so Radio cannot be given the station's address."
    if n["scanned"] and not n["tracks"]:
        return "No songs were found. Choose a music folder, then scan the music."
    return ""


def make_planner():
    c = station()
    if not _lib["at"]:
        rescan()
    with _cache_lock:
        blocks = [{**b, **_lib["blocks"].get(b["id"], {})} for b in c["blocks"]]
        pl = planner.Planner(c, list(_lib["tracks"]), _lib["jingles"], _lib["beds"], _lib["pips"], seed=int(time.time()), tz_offset=tz_offset(), blocks=blocks, extras=extras)
    global PLANNER
    PLANNER = pl
    return pl


def speak_fn(text, out):
    return voices.make(text, station(), out)


WEATHER = weather.Weather(fetch)
TFL = tfl.Tfl(fetch, key=lambda: setting("tfl_key", ""))


def extras(cfg):
    """The weather and the transport status to say at the hour, from what has been read already (never fetched while planning)."""
    out = []
    if cfg.get("weather") and cfg.get("weather_place"):
        out.append(("weather", WEATHER.text(cfg["weather_place"])))
    if cfg.get("transport"):
        out.append(("transport", TFL.text()))
    return out


def outside_errors():
    c = station()
    return [e for e, on in ((WEATHER.error, c["weather"]), (TFL.error, c["transport"])) if e and on]


def outside_loop():
    """Reads the weather and the transport status in the background while anyone listens. Failures are kept for the page and the card."""
    while True:
        time.sleep(60)
        if not HUB.count():
            continue
        c = station()
        if c["weather"] and c["weather_place"]:
            WEATHER.refresh(c["weather_place"])
        if c["transport"]:
            TFL.refresh()


ENGINE = None
PLANNER = None  # the one the stream is using, for its warnings


def engine_get():
    global ENGINE
    if ENGINE is None:
        ENGINE = engine.Engine(make_planner, speak_fn, HUB)
        ENGINE.start()
        threading.Thread(target=outside_loop, daemon=True).start()
    return ENGINE


def setup(body):
    name = config.clean_name(body.get("name"), 60)
    sl = config.slug(name)
    base = roots.roots()["radio"]
    try:
        for sub in SUBFOLDERS:
            os.makedirs(safepath.inside(base, sl, sub), exist_ok=True)  # the name is a slug already; this keeps it inside the radio folder
    except (OSError, ValueError):
        raise BadRequest("The radio folder cannot be written to. Check that Radio station's folder is allowed to change files") from None
    c = config.check({"name": name, "slogan": body.get("slogan", ""), "jingles": [f"radio:{sl}/jingles"], "beds": [f"radio:{sl}/beds"]}, station())
    c["folder"] = f"radio:{sl}"
    keep("station", c)
    return c


def blocks_save(body):
    c = station()
    if not c["folder"]:
        raise BadRequest("Set the station up first")
    try:
        if body.get("action") == "remove":
            keep("station", {**c, "blocks": [b for b in c["blocks"] if b["id"] != str(body.get("id"))]})
        else:
            raw = body.get("block") or {}
            bid = str(raw.get("id") or "")
            if bid and not any(b["id"] == bid for b in c["blocks"]):
                raise BadRequest("That block is not in your list")
            if not bid and len(c["blocks"]) >= blocklib.MOST_BLOCKS:
                raise BadRequest(f"The station holds up to {blocklib.MOST_BLOCKS} blocks")
            b = blocklib.check(raw, c["blocks"], bid or None)
            b["id"] = bid or secrets.token_hex(4)
            keep("station", {**c, "blocks": [x for x in c["blocks"] if x["id"] != b["id"]] + [b]})
    except blocklib.BlockError as e:
        raise BadRequest(str(e)) from None
    threading.Thread(target=rescan, daemon=True).start()
    return {"blocks": station()["blocks"], "said": "Blocks saved"}


def preview(body):
    """How many songs a show's rules match, before the show is saved, and the songs that have no year."""
    try:
        rules = shows.check(body.get("rules"))
    except shows.RulesError as e:
        raise BadRequest(str(e)) from None
    if not _lib["at"]:
        rescan()
    with _cache_lock:
        found, no_year = shows.select(_lib["tracks"], rules)
        total = len(_lib["tracks"])
    return {"matching": len(found), "total": total, "enough": len(found) >= shows.MIN_MATCHES, "minimum": shows.MIN_MATCHES,
            "no_year": [t["title"] + (" by " + t["artist"] if t.get("artist") else "") for t in no_year[:20]], "no_year_count": len(no_year)}


def card():
    c = station()
    n = HUB.count()
    bad = outside_errors()
    return {"value": n, "label": "listening" if n else "listeners", "note": (bad[0] if bad else c["name"] or "Not set up yet")[:120],
            "status": "warning" if bad else ("running" if n else "idle"), "status_label": "Check the page" if bad else ("On air" if n else "Resting")}


def register():
    base = str(setting("radio_address", "") or "").strip().rstrip("/")
    if not base.startswith(("http://", "https://")) or not address():
        raise BadRequest("Set Radio's address and this station's address in this plug-in's settings first")
    c = station()
    try:
        fetch(base + "/api/stations/add", data={"name": c["name"] or "My station", "url": stream_url(), "group": "Own stations"}, method="POST", timeout=10)
    except Exception as e:  # noqa: BLE001
        raise BadRequest("Radio did not take the station: " + re.sub(r"\s+", " ", str(e))[:120] + ". If the address is on your home network, turn on Stations on your home network in Radio") from None
    return {"said": "Added to Radio"}


def apply_setup(body):
    """The last step of the setup wizard (plug-in API 1.42): Starboard has saved the addresses and the key; this makes the station from the
    answers. Every part says how it went, in words, so a failure in one does not hide the rest: {"said", "checks": [{name, ok, message}]}."""
    a = body.get("answers") if isinstance(body.get("answers"), dict) else {}
    checks = []

    def did(name, ok, message):
        checks.append({"name": name, "ok": ok, "message": message})

    name = config.clean_name(a.get("name"), 60)
    if not name:
        raise BadRequest("Give the station a name")
    old = station()
    if old["folder"] and config.slug(name) == old["folder"].partition(":")[2]:
        keep("station", config.check({"name": name, "slogan": a.get("slogan", "")}, old))  # the same station again: its folders are there
    else:
        setup({"name": name, "slogan": a.get("slogan", "")})
    did("Station folders", True, f"{name} has its folders in {station()['folder']}")
    place = config.clean_name(a.get("weather"), 80)
    music = [m for m in (a.get("music") or []) if isinstance(m, str)]
    c = config.check({"music": music, "speech": a.get("speech") or "none", "weather": bool(place), "weather_place": place,
                      "transport": bool(setting("tfl_key"))}, station())
    keep("station", c)
    did("Music", True, "All of your music" if "music:" in c["music"] else f"{len(c['music'])} folder(s) chosen")
    if a.get("jingles") == "example":
        try:
            n = example_pack.make(roots.resolve(c["folder"] + "/jingles"), roots.resolve(c["folder"] + "/beds"))
            did("Example pack", True, f"{n} example files made" if n else "The example pack is already there")
        except (OSError, subprocess.SubprocessError, roots.PlaceError):
            did("Example pack", False, "The example pack could not be made. Check that the station's folders can be written to")
    threading.Thread(target=rescan, daemon=True).start()
    did("Scan", True, "Your music is being read in the background. It can take a while the first time")
    if a.get("add_radio") == "yes":
        try:
            if setup_api.radio_accepts_home_stations() is False:
                setup_api.turn_on_home_stations()
                did("Radio", True, "Turned on Stations on your home network in Radio, as the station is on your home network")
        except Exception:  # noqa: BLE001
            did("Radio", False, "Could not check Stations on your home network in Radio. Turn it on in Radio's settings if Radio refuses the station")
        try:
            did("Added to Radio", True, register()["said"])
        except BadRequest as e:
            did("Added to Radio", False, str(e))
    bad = [x for x in checks if not x["ok"]]
    return {"said": f"{name} is set up" + (", with something to check" if bad else ""), "checks": checks}


class Handler(BaseHTTPRequestHandler):
    timeout = 60
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def _json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _bytes(self, kind, data):
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def state(self):
        return {"station": station(), "stream_url": stream_url(), "library": counts(), "warning": warning(), "outside_errors": outside_errors(),
                "piper_ready": voices.piper_ready(station().get("piper_model"))}

    def do_GET(self):  # noqa: N802
        url = urllib.parse.urlparse(self.path)
        path, q = url.path, urllib.parse.parse_qs(url.query)
        try:
            if path in ("/", "/index.html"):
                return self._bytes("text/html", PAGE.encode())
            if path in STATIC:
                name, kind = STATIC[path]
                try:
                    with open(os.path.join(HERE, name), "rb") as f:
                        return self._bytes(kind, f.read())
                except OSError:
                    return self._json(404, {"error": "Not found"})
            if path == "/health":
                return self._json(200, {"ok": True})
            if path == "/card":
                return self._json(200, card())
            if path == "/studio-link":
                home = os.environ.get("STARBOARD_HOME_ADDRESS", "").rstrip("/")
                return self._json(200, {"type": "list", "title": "Open the station page", "intro": "Set up your station, choose folders and files, and set the rules.",
                                        "items": [{"id": "page", "title": "Station page", "address": address() or home or "http://<this server>:<its port>", "state": "ok", "state_label": "Home network only", "actions": []}]})
            if path == "/api/station":
                return self._json(200, self.state())
            if path == "/api/blocks":
                return self._json(200, {"blocks": station()["blocks"], "days": list(blocklib.DAYS), "most_jingles": blocklib.MOST_JINGLES,
                                        "warnings": list(PLANNER.warnings) if PLANNER else []})
            if path == "/api/browse":
                try:
                    return self._json(200, roots.browse((q.get("place") or [""])[0]))
                except roots.PlaceError as e:
                    raise BadRequest(str(e)) from None
            if path == "/api/now":
                e = ENGINE
                show = lambda i: i and {k: ("" if k == "title" and station()["public"] and i.get("kind") == "song" and i is e.preview() else i.get(k)) for k in ("kind", "title", "artist")}  # noqa: E731  a public stream names the artist next, never the song
                return self._json(200, {"now": e and show(e.now()), "next": e and show(e.preview()), "listeners": HUB.count(), "text": e and e.now() and e.now().get("text")})
            if path == "/live.mp3":
                return self.live()
            return self._json(404, {"error": "Not found"})
        except BadRequest as e:
            return self._json(400, {"error": f"{e}"[:200]})
        except (BrokenPipeError, ConnectionResetError):
            return None
        except Exception as e:  # noqa: BLE001
            return self._json(502, {"error": f"{e}"[:200]})

    do_HEAD = do_GET

    def do_POST(self):  # noqa: N802
        path = urllib.parse.urlparse(self.path).path
        try:
            if path.startswith("/update/"):
                return self._json(200, (before_update if path.endswith("before") else after_update)(read_json_body(self.headers, self.rfile)))
            body = read_json_body(self.headers, self.rfile)
            try:
                if path == "/setup/apply":  # from Starboard's setup wizard (plug-in API 1.42)
                    return self._json(200, apply_setup(body))
                if path == "/api/setup":
                    c = setup(body)
                    threading.Thread(target=rescan, daemon=True).start()
                    return self._json(200, {**self.state(), "said": f"{c['name']} is set up. Its folders are in {c['folder']}"})
                if path == "/api/station":
                    if not station()["folder"]:
                        raise BadRequest("Set the station up first")
                    old = station()
                    c = config.check(body, old)
                    keep("station", c)
                    if any(c[k] != old[k] for k in ("music", "jingles", "beds", "pips_file")):
                        threading.Thread(target=rescan, daemon=True).start()
                    return self._json(200, self.state())
                if path == "/api/blocks":
                    return self._json(200, blocks_save(body))
                if path == "/api/blocks/preview":
                    return self._json(200, preview(body))
                if path == "/api/example-pack":
                    c = station()
                    if not c["folder"]:
                        raise BadRequest("Set the station up first")
                    try:
                        n = example_pack.make(roots.resolve(c["folder"] + "/jingles"), roots.resolve(c["folder"] + "/beds"))
                    except (OSError, subprocess.SubprocessError):
                        raise BadRequest("The example pack could not be made. Check that the station's folders can be written to") from None
                    rescan()
                    return self._json(200, {"said": f"{n} example files made" if n else "The example pack is already there"})
                if path == "/api/scan":
                    rescan()
                    n = counts()
                    return self._json(200, {"said": f"{n['tracks']} songs, {n['jingles']} jingles and {n['beds']} beds found"})
                if path == "/api/register":
                    return self._json(200, register())
            except config.ConfigError as e:
                raise BadRequest(str(e)) from None
            return self._json(404, {"error": "Not found"})
        except BadRequest as e:
            return self._json(400, {"error": f"{e}"[:200]})
        except Exception as e:  # noqa: BLE001
            return self._json(502, {"error": f"{e}"[:200]})

    def live(self):
        if not station()["folder"]:
            return self._json(404, {"error": "The station is not set up yet"})
        engine_get()
        key = HUB.join()
        if key is None:
            return self._json(503, {"error": "Too many people are listening at once"})
        try:
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.send_header("Cache-Control", "no-store")
            self.send_header("icy-name", station()["name"][:100] or "Radio")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            if self.command == "HEAD":
                return None
            while True:
                data = HUB.get(key)
                if data is None:
                    return None
                if data:
                    self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            HUB.leave(key)
        return None


def main():
    port = int(os.environ.get("PORT", "8080"))
    print(f"Listening on {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever(poll_interval=60)  # inside its own container  # nosec B104


if __name__ == "__main__":
    main()
