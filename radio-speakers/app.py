"""Radio speakers: send a station from Radio to a Chromecast, a Sonos or another DLNA speaker on your home network. Python's
standard library only. Off until you add a speaker; nothing plays until you choose Play.

- The speaker fetches the station itself from Radio's own /stream/<id> address (Radio plug-in), so this plug-in carries no
  audio. A Chromecast needs that address to start with https://.
- Speakers are added by IP address: a plug-in has no way to listen for them on the network, so there is no search.
  AirPlay, rooms that play in step and anything else go to Music Assistant, which this plug-in links to.
"""
import json
import os
import re
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import speakers
from page import PAGE
from sbplugin import BadRequest, before_update, after_update, fetch, keep, read_json_body, remember, setting

LOOPBACK = os.environ.get("ALLOW_LOOPBACK") == "1"  # for the tests only
STATIC = {"/ds-tokens.css": ("ds-tokens.css", "text/css"), "/ds-components.css": ("ds-components.css", "text/css"),
          "/theme.js": ("theme.js", "text/javascript")}
HERE = os.path.dirname(os.path.abspath(__file__))


def mine():
    s = remember("speakers", [])
    return s if isinstance(s, list) else []


def radio():
    return str(setting("radio_address", "") or "").strip().rstrip("/")


def assistant():
    a = str(setting("music_assistant_address", "") or "").strip()
    return a if re.match(r"^https?://[^\s<>\"']+$", a) else ""


def stations():
    base = radio()
    if not base.startswith(("http://", "https://")):
        raise BadRequest("Set Radio's address in this plug-in's settings first")
    try:
        got = fetch(base + "/api/stations", timeout=10)
    except Exception:  # noqa: BLE001
        raise BadRequest("Radio did not answer at that address. Check the address and that Radio is turned on") from None
    return [{"id": s["id"], "name": s.get("name", "Station"), "group": s.get("group", "")} for s in (got or {}).get("stations", [])
            if isinstance(s, dict) and re.fullmatch(r"[0-9a-f]{12}", str(s.get("id", "")))]


def station_url(sid):
    return f"{radio()}/stream/{sid}"


def warning():
    if not radio():
        return "Radio's address is not set. Set it in this plug-in's settings, so a speaker knows where to fetch a station."
    if not radio().startswith("https://"):
        return "Radio's address is not an https:// address, so a Chromecast cannot play from it. Sonos and DLNA speakers can."
    return ""


def card():
    n = len(mine())
    return {"value": n, "label": "speakers" if n != 1 else "speaker", "note": "Nothing plays until you choose Play",
            "status": "idle", "status_label": "Ready"}


def link_page():
    link = assistant()
    items = [{"id": "ma", "title": "Music Assistant", "address": link, "state": "ok", "state_label": "Open", "actions": []}] if link else []
    return {"type": "list", "title": "AirPlay and rooms that play in step",
            "intro": "Radio speakers does not do AirPlay or synchronised rooms. Music Assistant does, and can play a Radio station. Set its address in this plug-in's settings.",
            "items": items}


def one(sid):
    s = speakers.lookup(mine(), sid)
    if not s:
        raise BadRequest("That speaker is not in your list")
    return s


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
            if path == "/assistant-link":
                return self._json(200, link_page())
            if path == "/api/speakers":
                return self._json(200, {"speakers": mine(), "kinds": speakers.KINDS, "warning": warning(), "assistant": assistant()})
            if path == "/api/stations":
                return self._json(200, {"stations": stations()})
            if path == "/api/state":
                try:
                    return self._json(200, speakers.state(one((q.get("id") or [""])[0])))
                except speakers.SpeakerError as e:
                    raise BadRequest(str(e)) from None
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
                if path == "/api/speakers/add":
                    s = speakers.make(body.get("name"), str(body.get("kind") or ""), body.get("address"), LOOPBACK)
                    keep("speakers", speakers.add(mine(), s))
                    return self._json(200, {"said": f"{s['name']} added", "id": s["id"]})
                if path == "/api/speakers/remove":
                    keep("speakers", speakers.remove(mine(), str(body.get("id") or "")))
                    return self._json(200, {"said": "Removed"})
                s = one(str(body.get("id") or ""))
                if path == "/api/play":
                    sid = str(body.get("station") or "")
                    known = {x["id"]: x for x in stations()}  # only a station that is in Radio's list
                    if sid not in known:
                        raise BadRequest("That station is not in Radio's list")
                    speakers.play(s, station_url(sid), known[sid]["name"])
                    return self._json(200, {"said": f"Playing {known[sid]['name']} on {s['name']}"})
                if path == "/api/stop":
                    speakers.stop(s)
                    return self._json(200, {"said": f"Stopped {s['name']}"})
                if path == "/api/volume":
                    try:
                        level = int(body.get("level"))
                    except (TypeError, ValueError):
                        raise BadRequest("Volume is a number from 0 to 100") from None
                    speakers.volume(s, level)
                    return self._json(200, {"said": f"Volume on {s['name']} is {max(0, min(100, level))}"})
            except speakers.SpeakerError as e:
                raise BadRequest(str(e)) from None
            return self._json(404, {"error": "Not found"})
        except BadRequest as e:
            return self._json(400, {"error": f"{e}"[:200]})
        except Exception as e:  # noqa: BLE001
            return self._json(502, {"error": f"{e}"[:200]})


def main():
    port = int(os.environ.get("PORT", "8080"))
    print(f"Listening on {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever(poll_interval=60)  # inside its own container  # nosec B104


if __name__ == "__main__":
    main()
