"""Radio: find radio stations, keep your own list and play them in a web page, on your home network. Python's standard
library only. Nothing plays until you choose a station.

- Radio Browser (radio-browser.info) finds stations (directory.py). Your list is kept in the data folder (stations.py).
- Every station plays through this plug-in's /stream/<id> (proxy.py), so a plain http:// station works inside an https://
  page and a Chromecast gets an https:// address. Set Web address to the https:// address you reach this plug-in at.
- It rests when idle ("start": "when_needed"): the proxy and the page cost nothing while nobody listens.
"""
import json
import os
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import directory
import lists
import proxy
import stations
from listen import LISTEN
from page import PAGE
from sbplugin import BadRequest, before_update, after_update, fetch, keep, read_json_body, remember, setting

LOOPBACK = os.environ.get("ALLOW_LOOPBACK") == "1"  # for the tests only
STATIC = {"/ds-tokens.css": ("ds-tokens.css", "text/css"), "/ds-components.css": ("ds-components.css", "text/css"),
          "/theme.js": ("theme.js", "text/javascript")}  # fixed names: no path from a request is ever opened
HERE = os.path.dirname(os.path.abspath(__file__))
_titles = {}
_lock = threading.Lock()


def mine():
    s = remember("stations", [])
    return s if isinstance(s, list) else []


def lan_allowed():
    return str(setting("lan_stations", "false")).lower() in ("true", "1", "yes", "on")


def most():
    try:
        return max(1, min(32, int(setting("listeners", proxy.MOST_LISTENERS))))
    except (TypeError, ValueError):
        return proxy.MOST_LISTENERS


def address():
    return str(setting("address", "") or "").strip().rstrip("/")


def casting():
    return setting("casting", True) is not False


def speakers_link():
    a = str(setting("speakers_address", "") or "").strip()
    return a if re.match(r"^https?://[^\s<>\"']+$", a) else ""


def warning():
    a = address()
    if a.startswith("https://"):
        return ""
    return ("Web address is not set to an https:// address. Stations with an http:// address will not play in an https:// page, "
            "and a Chromecast needs https://. Set Web address in this plug-in's settings.")


def jellyfin_stream(sid, host=""):
    """A station's address for Jellyfin, which reaches this plug-in from the server: its own setting, else the address of the request."""
    base = str(setting("jellyfin_address", "") or "").strip().rstrip("/") or (f"http://{host}" if host else "")
    return f"{base}/stream/{sid}"


def player_page():
    home = os.environ.get("STARBOARD_HOME_ADDRESS", "").rstrip("/")
    link = address() or home or "http://<this server>:<its port>"
    return {"type": "list", "title": "Open the player",
            "intro": "Open this address on a phone or computer to find stations and listen. Nothing plays until you choose a station.",
            "items": [{"id": "player", "title": "Radio player", "address": link, "state": "ok", "state_label": "Home network only",
                       "actions": []}]}


def stream_url(sid, host=""):
    """An address of this plug-in for a station: the Web address when it is set, else the address the request came to."""
    base = address() or (f"http://{host}" if host else "")
    return f"{base}/stream/{sid}"


def card():
    n = len(mine())
    return {"value": n, "label": "stations" if n != 1 else "station",
            "note": f"{proxy.listeners()} listening now" if proxy.listeners() else "Nobody is listening",
            "status": "running" if proxy.listeners() else "idle", "status_label": "Playing" if proxy.listeners() else "Ready"}


def add_station(body):
    sid = str(body.get("id") or "")
    if sid:
        s = stations.lookup(sid, mine())
        if not s:
            raise BadRequest("That station is no longer in the search. Search again")
    else:
        try:
            s = stations.make(body.get("url"), body.get("name"), body.get("group"))
        except stations.StationError as e:
            raise BadRequest(str(e)) from None
    try:
        keep("stations", stations.add(mine(), s))
    except stations.StationError as e:
        raise BadRequest(str(e)) from None
    return {"said": f"{s['name']} added", "id": s["id"]}


def search(q):
    f = lambda k: (q.get(k) or [""])[0]  # noqa: E731
    try:
        return {"stations": directory.search(fetch, f("name"), f("country"), f("tag"))}
    except (directory.DirectoryError, ValueError) as e:
        raise BadRequest(str(e)) from None


class Handler(BaseHTTPRequestHandler):
    timeout = 60
    protocol_version = "HTTP/1.0"  # a stream ends by closing

    def log_message(self, *a):
        pass

    def _json(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _bytes(self, status, kind, data):
        self.send_response(status)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802
        url = urllib.parse.urlparse(self.path)
        path, q = url.path, urllib.parse.parse_qs(url.query)
        try:
            if path in ("/", "/index.html"):
                return self._bytes(200, "text/html", PAGE.encode())
            if path == "/listen":
                return self._bytes(200, "text/html", LISTEN.encode())
            if path in STATIC:
                name, kind = STATIC[path]
                try:
                    with open(os.path.join(HERE, name), "rb") as f:
                        return self._bytes(200, kind, f.read())
                except OSError:
                    return self._json(404, {"error": "Not found"})
            if path == "/health":
                return self._json(200, {"ok": True})
            if path in ("/stations.m3u", "/stations.pls"):
                make = lists.to_m3u if path.endswith("m3u") else lists.to_pls
                data = make(mine(), lambda i: stream_url(i, self.headers.get("Host", ""))).encode()
                self.send_response(200)
                self.send_header("Content-Type", "audio/x-mpegurl" if path.endswith("m3u") else "audio/x-scpls")
                self.send_header("Content-Disposition", f'attachment; filename="stations.{path[-3:]}"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                return None
            if path == "/livetv.m3u":
                data = lists.to_livetv(mine(), lambda i: jellyfin_stream(i, self.headers.get("Host", ""))).encode()
                self.send_response(200)
                self.send_header("Content-Type", "audio/x-mpegurl")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(data)
                return None
            m = re.fullmatch(r"/rest/(ping|getLicense|getInternetRadioStations)(?:\.view)?", path)
            if m:
                kind = {"ping": "ping", "getLicense": "license", "getInternetRadioStations": "radio"}[m.group(1)]
                fmt = "json" if (q.get("f") or [""])[0] == "json" else "xml"
                ctype, body = lists.subsonic(kind, mine(), lambda i: stream_url(i, self.headers.get("Host", "")), fmt)
                return self._bytes(200, ctype, body.encode())
            if path.startswith("/rest/"):
                ctype, body = lists.error_xml(70, "Radio only has internet radio stations")
                return self._bytes(200, ctype, body.encode())
            if path == "/player-link":
                return self._json(200, player_page())
            if path == "/card":
                return self._json(200, card())
            if path == "/api/stations":
                return self._json(200, {"stations": mine(), "groups": stations.groups_of(mine()), "warning": warning(),
                                       "casting": casting(), "stream_base": address(), "speakers": speakers_link()})
            if path == "/api/search":
                return self._json(200, search(q))
            m = re.fullmatch(r"/now/([0-9a-f]{12})", path)
            if m:
                with _lock:
                    return self._json(200, {"title": _titles.get(m.group(1), "")})
            m = re.fullmatch(r"/stream/([0-9a-f]{12})", path)
            if m:
                return self.stream(m.group(1))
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
            if path == "/api/stations/add":
                return self._json(200, add_station(body))
            if path == "/api/import":
                new, added, skipped = lists.import_into(mine(), str(body.get("text") or ""))
                keep("stations", new)
                return self._json(200, {"said": f"{added} added" + (f", {skipped} skipped (already there, or not a station)" if skipped else ""), "added": added})
            if path == "/api/stations/remove":
                keep("stations", stations.remove(mine(), str(body.get("id") or "")))
                return self._json(200, {"said": "Removed"})
            if path == "/api/stations/group":
                keep("stations", stations.regroup(mine(), str(body.get("id") or ""), body.get("group")))
                return self._json(200, {"said": "Group changed"})
            if path == "/api/vote":
                s = stations.lookup(str(body.get("id") or ""), mine())
                try:
                    return self._json(200, {"said": directory.vote(fetch, s and s.get("uuid"))})
                except directory.DirectoryError as e:
                    raise BadRequest(str(e)) from None
            return self._json(404, {"error": "Not found"})
        except BadRequest as e:
            return self._json(400, {"error": f"{e}"[:200]})
        except Exception as e:  # noqa: BLE001
            return self._json(502, {"error": f"{e}"[:200]})

    def stream(self, sid):
        s = stations.lookup(sid, mine())
        if not s:
            return self._json(404, {"error": "That station is not in your list or the search"})
        if not proxy.join(sid, most()):
            return self._json(503, {"error": "Too many people are listening at once"})
        conn = None
        try:
            try:
                r, conn = proxy.open_station(s["url"], lan_allowed(), LOOPBACK)
            except proxy.ProxyError as e:
                return self._json(502, {"error": str(e)})
            self.send_response(200)
            self.send_header("Content-Type", r.getheader("Content-Type") or "audio/mpeg")
            for h in proxy.KEEP[1:]:
                if r.getheader(h):
                    self.send_header(h, r.getheader(h)[:200])
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")  # a Chromecast fetches from another origin
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if s.get("uuid"):
                threading.Thread(target=directory.click, args=(fetch, s["uuid"]), daemon=True).start()
            if self.command == "HEAD":
                return None

            def title(t):
                with _lock:
                    _titles[sid] = t
                    if len(_titles) > 200:
                        _titles.pop(next(iter(_titles)))
            proxy.relay(r, self.wfile.write, title)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            if conn:
                conn.close()
            proxy.leave(sid)
            with _lock:
                if sid not in proxy._listeners:
                    _titles.pop(sid, None)
        return None


def main():
    port = int(os.environ.get("PORT", "8080"))
    print(f"Listening on {port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever(poll_interval=60)  # inside its own container  # nosec B104


if __name__ == "__main__":
    main()
