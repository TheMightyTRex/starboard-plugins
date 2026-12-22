"""Posterizarr plug-in helper: the small part Starboard talks to, beside Posterizarr.

- Off until you turn on Make posters: while off, Posterizarr's own timer stays off and nothing runs.
- Gives Posterizarr Jellyfin's address and key (from Starboard, permission jellyfin:key), your artwork keys
  (TMDB, Fanart.tv and TheTVDB) and the style you chose, each time they change. Every Jellyfin library is included.
- Once on, runs Posterizarr once a night at the hour you chose, and when you select Run now.
- Tells Starboard how it is: a card with the posters made, the last run and the items still without artwork, and a
  page with the user name and password for Posterizarr's own page.

Python's standard library only. tools/make_app_helpers.py copies this file into the manifest's files, so Starboard
writes it into the helper's own folder and runs it in the official Python image; no image of ours is built.
"""
import base64
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = os.environ.get("POSTERIZARR_URL", "http://plugin-posterizarr-app:8000").rstrip("/")
USER = "starboard"
PASSWORD = os.environ.get("WEB_PASSWORD", "")
JELLYFIN_URL = os.environ.get("JELLYFIN_URL", "").rstrip("/")
JELLYFIN_KEY = os.environ.get("JELLYFIN_KEY", "")
RUN = os.environ.get("STARBOARD_RUN", "/run/starboard")
HERE = os.environ.get("HELPER_DATA") or os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8080"))
EVERY = int(os.environ.get("EVERY_SECONDS", "300"))
# The style: which parts Posterizarr adds on top of the artwork, for posters, season posters, backgrounds and title cards.
STYLES = {"text": {"AddText": "true", "AddBorder": "true", "AddOverlay": "true"},
          "border": {"AddText": "false", "AddBorder": "true", "AddOverlay": "true"},
          "clean": {"AddText": "false", "AddBorder": "false", "AddOverlay": "false"}}
PARTS = ("Poster", "SeasonPoster", "Background", "TitleCard")
STATE = {"state": "waiting", "label": "Starting", "said": "Starting", "at": 0, "made": 0, "missing": 0, "last": ""}
_lock = threading.Lock()


def _read(name, default=None):
    try:
        with open(os.path.join(RUN, name), encoding="utf-8") as f:
            return json.load(f) if name.endswith(".json") else f.read().strip()
    except (OSError, ValueError):
        return default


def _given():
    """What this helper last gave Posterizarr, as fingerprints, so it sends each thing once and not every round."""
    try:
        with open(os.path.join(HERE, "given.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _give(**kw):
    g = {**_given(), **kw}
    tmp = os.path.join(HERE, ".given.json.new")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(g, f)
    os.replace(tmp, os.path.join(HERE, "given.json"))


def _print(*parts):
    return hashlib.sha256("\n".join(str(p) for p in parts).encode()).hexdigest()[:16]


def call(path, data=None, method=None, timeout=20):
    """Posterizarr's API with the user Starboard made for it; the answer as JSON, or raises."""
    body = json.dumps(data).encode() if data is not None else None
    auth = base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
    req = urllib.request.Request(APP + path, data=body, method=method or ("POST" if body is not None else "GET"),
                                 headers={"Authorization": f"Basic {auth}", "Accept": "application/json",
                                          "Content-Type": "application/json", "User-Agent": "Starboard"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read(8_000_000)
    return json.loads(raw) if raw else {}


def _why(e):
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return str(getattr(e, "reason", e))[:120]


def _settings():
    return _read("settings.json", {}) or {}


def is_on():
    return _settings().get("enabled") is True


def keys():
    s = _settings()
    return {k: str(s.get(k) or "").strip() for k in ("tmdb_token", "fanart_key", "tvdb_key")}


def wanted():
    """The values Posterizarr is given, in its own flat names."""
    k, style = keys(), _settings().get("style") or "text"
    out = {"UseJellyfin": "true", "UsePlex": "false", "UseEmby": "false", "telemetry": "false", "AutoUpdatePosterizarr": "false"}
    if JELLYFIN_URL:
        out.update(JellyfinUrl=JELLYFIN_URL, JellyfinAPIKey=JELLYFIN_KEY)
    for name, value in (("tmdbtoken", k["tmdb_token"]), ("FanartTvAPIKey", k["fanart_key"]), ("tvdbapi", k["tvdb_key"])):
        if value:
            out[name] = value
    for part in PARTS:
        for key, value in STYLES.get(style, STYLES["text"]).items():
            out[part + key] = value
    return out


def give_settings():
    """Sends the values when they changed, and keeps Posterizarr's own timer off: this helper starts each run."""
    want = wanted()
    if _given().get("config") != _print(want):
        now = (call("/api/config") or {}).get("config") or {}
        now.update(want)
        call("/api/config", {"config": now})
        _give(config=_print(want))
    sched = (call("/api/scheduler/config") or {}).get("config") or {}
    if sched.get("enabled"):
        call("/api/scheduler/disable", {})


def busy():
    return bool((call("/api/status") or {}).get("any_running"))


def run(why="Run now"):
    """Starts one normal run. Raises ValueError with a plain reason when it cannot."""
    if not is_on():
        raise ValueError("Turn on Make posters in its settings first")
    if not keys()["tmdb_token"]:
        raise ValueError("Add your TMDB read access token in its settings first")
    if not JELLYFIN_URL:
        raise ValueError("Starboard has no Jellyfin to give yet: add Jellyfin in Settings, Apps")
    give_settings()
    if busy():
        return {"said": "Posterizarr is already making posters"}
    call("/api/run/normal", {})
    _give(last_start=int(time.time()), last_why=why)
    return {"said": "Posterizarr is making posters for every Jellyfin library"}


def nightly():
    """The night's run, once a day at the chosen hour, only when on."""
    hour = int(_settings().get("hour", 3) or 0) % 24
    t = time.localtime()
    today = time.strftime("%Y-%m-%d", t)
    if is_on() and t.tm_hour == hour and _given().get("night") != today:
        _give(night=today)
        try:
            run("Nightly")
        except ValueError:
            pass


def figures():
    stats = (call("/api/assets/stats") or {}).get("stats") or {}
    made = sum(int(stats.get(k) or 0) for k in ("posters", "backgrounds", "seasons", "titlecards"))
    cats = (call("/api/assets/overview") or {}).get("categories") or {}
    missing = int((cats.get("missing_assets") or {}).get("count") or 0)
    hist = (call("/api/runtime-history?limit=1") or {}).get("history") or []
    return made, missing, (hist[0] if hist else {})


def connect():
    """One round: settings, the timer, the night's run, then the figures for the card."""
    try:
        give_settings()
        nightly()
        made, missing, last = figures()
        running = busy()
    except Exception as e:  # noqa: BLE001 - Posterizarr still starting
        return _keep("waiting", "Starting", f"Posterizarr is not answering yet: {_why(e)}")
    STATE.update(made=made, missing=missing, last=str(last.get("start_time") or last.get("timestamp") or "")[:16].replace("T", " "))
    if not is_on():
        return _keep("inactive", "Off", "Off. Turn on Make posters in its settings to start.")
    if not keys()["tmdb_token"]:
        return _keep("needs_setup", "Needs a TMDB token", "Add your TMDB read access token in its settings.")
    if not JELLYFIN_URL:
        return _keep("warning", "No Jellyfin", "Starboard has no Jellyfin to give yet: add Jellyfin in Settings, Apps.")
    if running:
        return _keep("working", "Making posters", "Making posters for every Jellyfin library.")
    return _keep("ok", None, f"Last run {STATE['last']}." if STATE["last"] else "Ready. The first run is tonight, or select Run now.")


def _keep(state, label, said):
    with _lock:
        if (STATE["state"], STATE["said"]) != (state, said):
            STATE["at"] = int(time.time())
        STATE.update(state=state, label=label, said=said)
    return STATE


def card():
    if STATE["state"] in ("ok", "working"):
        n = STATE["missing"]
        note = "Every item has artwork" if not n else f"{n:,} {'item' if n == 1 else 'items'} still without artwork"
    else:
        note = STATE["said"]
    out = {"value": STATE["made"], "label": "pictures made", "note": note[:80], "status": STATE["state"], "updated": STATE["at"] or None}
    if STATE["label"]:
        out["status_label"] = STATE["label"]
    return {k: v for k, v in out.items() if v is not None}


def sign_in():
    """The user name and password for Posterizarr's own page, on the plug-in's tab in Starboard only."""
    return {"type": "list", "title": "Sign in to Posterizarr",
            "intro": ("Posterizarr's own page asks for this user name and password. Anyone with them can change "
                      "Posterizarr, so keep them private."),
            "items": [{"id": "user", "title": "User name", "address": USER, "state": "ok", "state_label": "Private", "actions": []},
                      {"id": "password", "title": "Password", "address": PASSWORD, "state": "ok", "state_label": "Private", "actions": []}]}


def loop():
    time.sleep(int(os.environ.get("FIRST_SECONDS", "20")))
    while True:
        try:
            connect()
        except Exception as e:  # noqa: BLE001 - keep going; the card says what went wrong
            _keep("warning", "Problem", f"Something went wrong: {e}"[:200])
        time.sleep(EVERY)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet: Starboard asks often
        pass

    def _send(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _starboard(self):
        key = _read("key", "")
        return bool(key) and self.headers.get("X-Api-Key", "") == key

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self._send(200, {"ok": True, "state": STATE["state"]})
        if path == "/card":
            return self._send(200, card())
        if path == "/sign-in":
            return self._send(200, sign_in()) if self._starboard() else self._send(403, {"error": "Only Starboard may ask for this"})
        return self._send(404, {"error": "Not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        raw = (self.headers.get("Content-Length") or "0").strip()
        if not (raw.isascii() and raw.isdigit()):  # rfile.read(-1) would wait for the sender to close
            return self._send(400, {"error": "The request's Content-Length is not a whole number"})
        self.rfile.read(min(int(raw), 65536))
        if path == "/sign-in":
            return self._send(400, {"error": "Nothing here changes: copy them into Posterizarr's own page"})
        if path != "/run":  # only Starboard reaches it: the helper is on the plug-in's own network
            return self._send(404, {"error": "Not found"})
        try:
            return self._send(200, run())
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            return self._send(502, {"error": f"Posterizarr did not answer: {_why(e)}"})


def main():
    threading.Thread(target=loop, daemon=True).start()
    ThreadingHTTPServer(("", PORT), Handler).serve_forever(poll_interval=60)  # wakes once a minute, not twice a second


if __name__ == "__main__":
    main()
