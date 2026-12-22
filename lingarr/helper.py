"""Lingarr plug-in helper: the small part Starboard talks to, beside Lingarr and its translation engine.

- Sets Lingarr up the first time: its own sign-in (a user and an API key only this helper knows), then
  Reelix's address and key (from Starboard, permission reelix:key) as its Radarr and Sonarr, since Reelix answers
  both APIs at <Reelix>/radarr and <Reelix>/sonarr.
- Keeps every translation on this server: each round it removes any translation service that is not the local
  LibreTranslate engine in this plug-in, points that one at the engine, and keeps Lingarr's telemetry off.
- Passes on the language chosen in Starboard and whether Lingarr translates new subtitles by itself.
- Tells Starboard how it is: a card with what was translated this week and the films still without the language,
  and a Translate now button that asks Lingarr to translate up to 10 of those films.

Python's standard library only. tools/make_app_helpers.py copies this file into the manifest's files, so Starboard
writes it into the helper's own folder and runs it in the official Python image; no image of ours is built.
"""
import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from http.cookiejar import CookieJar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

APP = os.environ.get("LINGARR_URL", "http://plugin-lingarr-app:9876").rstrip("/")
ENGINE = os.environ.get("ENGINE_URL", "http://plugin-lingarr-engine:5000").rstrip("/")
PASSWORD = os.environ.get("LINGARR_PASSWORD", "")
RUN = os.environ.get("STARBOARD_RUN", "/run/starboard")
HERE = os.environ.get("HELPER_DATA") or os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get("PORT", "8080"))
EVERY = int(os.environ.get("EVERY_SECONDS", "300"))
USER = "starboard"
LOCAL = "libretranslate"  # the only service Lingarr may use: the engine in this plug-in
LANGUAGES = {"fr": "French", "de": "German", "es": "Spanish", "it": "Italian", "nl": "Dutch", "pt": "Portuguese", "pl": "Polish"}
BATCH = 10
STATE = {"state": "waiting", "label": "Starting", "said": "Starting", "at": 0, "week": 0, "missing": 0, "queue": 0}
_lock = threading.Lock()


def _read(name, default=None):
    try:
        with open(os.path.join(RUN, name), encoding="utf-8") as f:
            return json.load(f) if name.endswith(".json") else f.read().strip()
    except (OSError, ValueError):
        return default


def _given():
    """What this helper last gave Lingarr, as fingerprints, and Lingarr's API key, which only this helper keeps."""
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
    os.chmod(tmp, 0o600)
    os.replace(tmp, os.path.join(HERE, "given.json"))


def _print(*parts):
    return hashlib.sha256("\n".join(str(p) for p in parts).encode()).hexdigest()[:16]


def call(path, data=None, method=None, opener=None, timeout=20):
    """Lingarr's API with the helper's API key; the answer as JSON (or text), or raises."""
    body = json.dumps(data).encode() if data is not None else None
    headers = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "Starboard"}
    key = _given().get("api_key")
    if key and opener is None:
        headers["X-Api-Key"] = key
    req = urllib.request.Request(APP + path, data=body, method=method or ("POST" if body is not None else "GET"), headers=headers)
    with (opener.open if opener else urllib.request.urlopen)(req, timeout=timeout) as r:
        raw = r.read(4_000_000)
    try:
        return json.loads(raw) if raw else {}
    except ValueError:
        return raw.decode("utf-8", "replace")


def _why(e):
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    return str(getattr(e, "reason", e))[:120]


def _settings():
    return _read("settings.json", {}) or {}


def sign_in():
    """The first start: Lingarr's onboarding with sign-in on, a user for this helper, then an API key it keeps."""
    if _given().get("api_key"):
        return
    if not PASSWORD:
        raise ValueError("Starboard gave no password for Lingarr")
    jar = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    who = {"username": USER, "password": PASSWORD}
    if call("/api/auth/authenticated", opener=jar).get("requiresOnboarding"):
        call("/api/auth/onboarding", {"enableUserAuth": "false"}, opener=jar)
        call("/api/auth/signup", who, opener=jar)
        call("/api/setting", {"key": "auth_enabled", "value": "true"}, opener=jar)
    else:
        call("/api/auth/login", who, opener=jar)
    key = (call("/api/auth/apikey/generate", {}, opener=jar) or {}).get("apiKey")
    if not key:
        raise ValueError("Lingarr gave no API key")
    _give(api_key=key)


def local_only():
    """Every translation stays on this server: any other service is removed, and the local engine is the one used."""
    services = call("/api/translationservice") or []
    for s in services:
        if s.get("provider") != LOCAL:
            call(f"/api/translationservice/{int(s['id'])}", method="DELETE")
    ours = [s for s in services if s.get("provider") == LOCAL]
    if not ours:
        ours = [call("/api/translationservice", {"provider": LOCAL, "name": "LibreTranslate"})]
    for s in ours:
        now = call(f"/api/translationservice/{int(s['id'])}/settings") or {}
        if now.get("libretranslate_url") != ENGINE:
            call(f"/api/translationservice/{int(s['id'])}/settings", {"key": "libretranslate_url", "value": ENGINE}, method="PUT")


def language():
    code = str(_settings().get("language") or "")
    return code if code in LANGUAGES else ""


def give_settings():
    """The language, the switch and telemetry off, each time they change; Reelix's address and key when given."""
    s, code = _settings(), language()
    auto = bool(s.get("automatic", False))
    want = {"telemetry_enabled": "false", "automation_enabled": "true" if auto and code else "false",
            "source_languages": json.dumps([{"name": "English", "code": "en"}]),
            "target_languages": json.dumps([{"name": LANGUAGES[code], "code": code}] if code else [])}
    if _given().get("settings") != _print(want):
        call("/api/setting/multiple/set", want)
        _give(settings=_print(want))
    rx = _read("reelix.json", {}) or {}
    if not rx.get("url") or not rx.get("api_key"):
        return False
    base = rx["url"].rstrip("/")
    mark = _print(base, rx["api_key"])
    if _given().get("reelix") != mark:
        for arr in ("radarr", "sonarr"):
            call("/api/setting", {"key": f"{arr}_url", "value": f"{base}/{arr}"})
            call("/api/setting/encrypted", {"key": f"{arr}_api_key", "value": rx["api_key"]})
            call("/api/setting", {"key": f"{arr}_settings_completed", "value": "true"})
        call("/api/schedule/job/movie")  # the first read of Reelix's films and series, not waiting for 04:00
        call("/api/schedule/job/show")
        _give(reelix=mark)
    return True


def missing(code, limit=5000):
    """Films with an English subtitle and none in the chosen language, as Lingarr's ids (at most `limit` films read)."""
    out, page = [], 1
    while page * 100 <= limit + 99:
        got = call(f"/api/media/movies?pageSize=100&pageNumber={page}") or {}
        items = got.get("items") or []
        for m in items:
            langs = {str(x.get("language") or "").lower()[:2] for x in m.get("subtitles") or []}
            if "en" in langs and code not in langs:
                out.append(int(m["id"]))
        if len(items) < 100:
            break
        page += 1
    return out


def figures(code):
    week = sum(int(d.get("translationCount") or 0) for d in call("/api/statistics/daily/7") or [] if isinstance(d, dict))
    queue = len(call("/api/translationrequest/active") or [])
    return week, queue, (missing(code) if code else [])


def connect():
    """One round: sign-in, local engine only, settings, Reelix, then the figures for the card."""
    try:
        sign_in()
    except Exception as e:  # noqa: BLE001 - Lingarr still starting
        return _keep("waiting", "Starting", f"Lingarr is not answering yet: {_why(e)}")
    try:
        local_only()
        has_reelix = give_settings()
        week, queue, todo = figures(language())
    except Exception as e:  # noqa: BLE001
        return _keep("warning", "Problem", f"Lingarr did not take its settings: {_why(e)}")
    STATE.update(week=week, queue=queue, missing=len(todo))
    if not has_reelix:
        return _keep("warning", "No Reelix", "Starboard has no Reelix key to give yet: add Reelix in Settings, Apps.")
    if not language():
        return _keep("needs_setup", "Choose a language", "Choose the language to translate into in its settings.")
    if queue:
        return _keep("working", "Translating", f"Translating {queue:,} on this server.")
    return _keep("ok", None, "Ready. Translations stay on this server.")


def _keep(state, label, said):
    with _lock:
        if (STATE["state"], STATE["said"]) != (state, said):
            STATE["at"] = int(time.time())
        STATE.update(state=state, label=label, said=said)
    return STATE


def card():
    code = language()
    if STATE["state"] in ("ok", "working") and code:
        n = STATE["missing"]
        note = f"No films still without {LANGUAGES[code]}" if not n else f"{n:,} {'film' if n == 1 else 'films'} still without {LANGUAGES[code]}"
    else:
        note = STATE["said"]
    out = {"value": STATE["week"], "label": "translated this week", "note": note[:80], "status": STATE["state"],
           "updated": STATE["at"] or None}
    if STATE["label"]:
        out["status_label"] = STATE["label"]
    return {k: v for k, v in out.items() if v is not None}


def translate_now():
    """Asks Lingarr to translate up to 10 films still without the language, on this server."""
    code = language()
    if not code:
        raise ValueError("Choose the language to translate into first")
    todo = missing(code)[:BATCH]
    if not todo:
        return {"said": f"No films are waiting for {LANGUAGES[code]}"}
    call("/api/translate/bulk", {"mediaIds": todo, "targetLanguage": code, "mediaType": "Movie"})
    return {"said": f"Asked Lingarr to translate {len(todo)} {'film' if len(todo) == 1 else 'films'} into {LANGUAGES[code]}"}


def loop():
    time.sleep(int(os.environ.get("FIRST_SECONDS", "15")))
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

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/health":
            return self._send(200, {"ok": True, "state": STATE["state"]})
        if path == "/card":
            return self._send(200, card())
        return self._send(404, {"error": "Not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        raw = (self.headers.get("Content-Length") or "0").strip()
        if not (raw.isascii() and raw.isdigit()):  # rfile.read(-1) would wait for the sender to close
            return self._send(400, {"error": "The request's Content-Length is not a whole number"})
        self.rfile.read(min(int(raw), 65536))
        if path != "/translate":  # only Starboard reaches it: the helper is on the plug-in's own network
            return self._send(404, {"error": "Not found"})
        try:
            return self._send(200, translate_now())
        except ValueError as e:
            return self._send(400, {"error": str(e)})
        except Exception as e:  # noqa: BLE001
            return self._send(502, {"error": f"Lingarr did not answer: {_why(e)}"})


def main():
    threading.Thread(target=loop, daemon=True).start()
    ThreadingHTTPServer(("", PORT), Handler).serve_forever(poll_interval=60)  # wakes once a minute, not twice a second


if __name__ == "__main__":
    main()
