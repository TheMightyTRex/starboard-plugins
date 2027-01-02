"""Radio (DASH-873, R2): the station list, Radio Browser search, and the stream proxy that lets a plain http:// station play
inside an https:// page and gives a Chromecast an https:// address. Stations here are small servers made for the test."""
import importlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

RADIO = os.path.join(ROOT, "radio")
AUDIO = bytes(range(256)) * 80  # 20,480 bytes standing for a station's sound
EVERY = 4096


def station_server():
    """A station: /plain (no titles), /icy (a title every 4096 bytes), /go (a redirect to /plain), /list.m3u (a
    playlist naming /plain), /bad (404)."""
    host = {}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):  # noqa: N802
            base = f"http://127.0.0.1:{host['port']}"
            if self.path == "/go":
                self.send_response(302)
                self.send_header("Location", base + "/plain")
                self.end_headers()
            elif self.path == "/list.m3u":
                body = f"#EXTM3U\n{base}/plain\n".encode()
                self.send_response(200)
                self.send_header("Content-Type", "audio/x-mpegurl")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif self.path in ("/plain", "/icy"):
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("icy-name", "Test FM")
                icy = self.path == "/icy" and self.headers.get("Icy-MetaData") == "1"
                if icy:
                    self.send_header("icy-metaint", str(EVERY))
                self.end_headers()
                for i in range(0, len(AUDIO), EVERY):
                    self.wfile.write(AUDIO[i:i + EVERY])
                    if icy:
                        meta = b"StreamTitle='Artist - Song';"
                        meta += b"\x00" * (-len(meta) % 16)
                        self.wfile.write(bytes([len(meta) // 16]) + meta)
            else:
                self.send_response(404)
                self.end_headers()

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    host["port"] = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{host['port']}"


def load():
    tmp = tempfile.TemporaryDirectory()
    run, data = os.path.join(tmp.name, "run"), os.path.join(tmp.name, "data")
    os.makedirs(run)
    os.makedirs(data)
    with open(os.path.join(run, "settings.json"), "w") as f:
        json.dump({}, f)
    os.environ.update(PLUGIN_RUN=run, PLUGIN_DATA=data, ALLOW_LOOPBACK="1")
    sys.path.insert(0, RADIO)
    for name in ("sbplugin", "stations", "proxy", "directory", "cache", "favourites", "lists", "page", "listen", "app"):
        sys.modules.pop(name, None)
    app = importlib.import_module("app")
    sys.path.remove(RADIO)
    app._tmp, app._run = tmp, run
    return app


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.station, cls.base = station_server()
        cls.app = load()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.station.shutdown()
        os.environ.pop("ALLOW_LOOPBACK", None)

    def setUp(self):
        self.app.keep("stations", [])
        self.app.proxy._listeners.clear()

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def get(self, path):
        try:
            with urllib.request.urlopen(self.url + path, timeout=10) as r:
                return r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(), e.headers

    def add(self, path, name="Test"):
        code, d = self.post("/api/stations/add", {"url": self.base + path, "name": name})
        self.assertEqual(code, 200, d)
        return d["id"]


class List(Case):
    def test_add_remove_and_group(self):
        sid = self.add("/plain", "One")
        self.assertEqual(self.post("/api/stations/add", {"url": self.base + "/plain"})[0], 400)  # twice
        self.post("/api/stations/group", {"id": sid, "group": "Jazz"})
        d = json.loads(self.get("/api/stations")[1])
        self.assertEqual((d["stations"][0]["group"], d["groups"]), ("Jazz", ["Jazz"]))
        self.post("/api/stations/remove", {"id": sid})
        self.assertEqual(json.loads(self.get("/api/stations")[1])["stations"], [])

    def test_only_web_addresses_without_passwords(self):
        for bad in ("", "ftp://a/b", "file:///etc/passwd", "http://u:p@host/x", "javascript:alert(1)", "http://host:99999/x"):
            self.assertEqual(self.post("/api/stations/add", {"url": bad})[0], 400, bad)

    def test_the_page_and_files(self):
        code, body, h = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"<audio", body)
        self.assertNotIn(b'src="http://', body)
        self.assertIn("text/html", h["Content-Type"])
        self.assertEqual(self.get("/health")[0], 200)
        self.assertEqual(json.loads(self.get("/card")[1])["value"], 0)

    def test_listen_page_and_the_casting_setting(self):
        code, body, h = self.get("/listen")
        self.assertEqual(code, 200)
        self.assertIn(b"cast_sender.js", body)
        self.assertIn(b"api/stations", body)
        self.assertNotIn(b'<script src="https://', body)  # Google's script is added only when Cast is selected
        d = json.loads(self.get("/api/stations")[1])
        self.assertTrue(d["casting"])
        self.assertEqual(d["stream_base"], "")
        real = self.app.setting
        self.app.setting = lambda k, d=None: {"casting": False, "address": "https://radio.example/"}.get(k, d)
        try:
            d = json.loads(self.get("/api/stations")[1])
            self.assertFalse(d["casting"])
            self.assertEqual(d["stream_base"], "https://radio.example")
        finally:
            self.app.setting = real

    def test_a_warning_until_the_web_address_is_https(self):
        self.assertIn("https://", json.loads(self.get("/api/stations")[1])["warning"])
        real = self.app.setting
        self.app.setting = lambda k, d=None: {"address": "https://radio.example/"}.get(k, d)
        try:
            self.assertEqual(json.loads(self.get("/api/stations")[1])["warning"], "")
            self.assertEqual(self.app.stream_url("abc"), "https://radio.example/stream/abc")
        finally:
            self.app.setting = real


class Proxy(Case):
    def test_plain_http_station_is_passed_through_with_cast_headers(self):
        sid = self.add("/plain")
        code, body, h = self.get("/stream/" + sid)
        self.assertEqual((code, body), (200, AUDIO))
        self.assertEqual(h["Content-Type"], "audio/mpeg")
        self.assertEqual(h["Access-Control-Allow-Origin"], "*")
        self.assertEqual(h["icy-name"], "Test FM")

    def test_titles_are_read_and_taken_out_of_the_audio(self):
        sid = self.add("/icy")
        code, body, h = self.get("/stream/" + sid)
        self.assertEqual((code, body), (200, AUDIO))
        self.assertNotIn("icy-metaint", {k.lower() for k in h.keys()})
        self.assertEqual(json.loads(self.get("/now/" + sid)[1])["title"], "")  # forgotten once nobody listens

    def test_redirects_and_playlists_are_followed(self):
        for path in ("/go", "/list.m3u"):
            sid = self.add(path)
            self.assertEqual(self.get("/stream/" + sid)[1], AUDIO, path)

    def test_a_station_that_fails_gives_a_plain_reason(self):
        sid = self.add("/bad")
        code, body, _ = self.get("/stream/" + sid)
        self.assertEqual(code, 502)
        self.assertIn("404", json.loads(body)["error"])

    def test_only_known_stations_are_played(self):
        self.assertEqual(self.get("/stream/000000000000")[0], 404)
        self.assertEqual(self.get("/stream/http://127.0.0.1:1/x")[0], 404)

    def test_too_many_listeners(self):
        sid = self.add("/plain")
        for _ in range(8):
            self.assertTrue(self.app.proxy.join(sid))
        self.assertEqual(self.get("/stream/" + sid)[0], 503)

    def test_addresses_inside_the_network_are_refused(self):
        proxy = self.app.proxy
        for ip in ("127.0.0.1", "::1", "169.254.169.254", "0.0.0.0", "10.0.0.5", "192.168.1.9", "172.16.0.1", "fd00::1", "::ffff:10.0.0.1"):
            self.assertFalse(proxy.allowed_ip(__import__("ipaddress").ip_address(ip)), ip)
        for ip in ("8.8.8.8", "2606:4700::1111"):
            self.assertTrue(proxy.allowed_ip(__import__("ipaddress").ip_address(ip)), ip)
        ip = __import__("ipaddress").ip_address
        self.assertTrue(proxy.allowed_ip(ip("192.168.1.9"), lan=True))
        self.assertFalse(proxy.allowed_ip(ip("169.254.169.254"), lan=True))
        self.assertFalse(proxy.allowed_ip(ip("127.0.0.1"), lan=True))

    def test_refused_without_the_test_switch(self):
        with self.assertRaises(self.app.proxy.ProxyError):
            self.app.proxy.open_station(self.base + "/plain")  # 127.0.0.1 is inside the network


class Lists(Case):
    def test_m3u_and_pls_carry_this_plug_ins_addresses_not_the_stations(self):
        sid = self.add("/plain", "Jazz FM")
        self.post("/api/stations/group", {"id": sid, "group": "Jazz"})
        code, body, h = self.get("/stations.m3u")
        text = body.decode()
        self.assertEqual(code, 200)
        self.assertIn("audio/x-mpegurl", h["Content-Type"])
        self.assertIn(f'#EXTINF:-1 group-title="Jazz",Jazz FM\nhttp://127.0.0.1:{self.server.server_address[1]}/stream/{sid}', text)
        self.assertNotIn(self.base, text)
        pls = self.get("/stations.pls")[1].decode()
        self.assertIn(f"File1=http://127.0.0.1:{self.server.server_address[1]}/stream/{sid}", pls)
        self.assertIn("NumberOfEntries=1", pls)

    def test_the_web_address_is_used_when_it_is_set(self):
        sid = self.add("/plain")
        real = self.app.setting
        self.app.setting = lambda k, d=None: {"address": "https://radio.example"}.get(k, d)
        try:
            self.assertIn(f"https://radio.example/stream/{sid}", self.get("/stations.m3u")[1].decode())
            self.assertIn(f"https://radio.example/stream/{sid}", self.get("/rest/getInternetRadioStations.view")[1].decode())
        finally:
            self.app.setting = real

    def test_import_reads_m3u_and_pls_and_skips_what_is_not_a_station(self):
        text = '#EXTM3U\n#EXTINF:-1 group-title="News",Daily\nhttp://a.example/x\nftp://b.example/y\nhttp://a.example/x\n'
        code, d = self.post("/api/import", {"text": text})
        self.assertEqual((code, d["added"]), (200, 1))
        self.assertIn("skipped", d["said"])
        s = json.loads(self.get("/api/stations")[1])["stations"][0]
        self.assertEqual((s["name"], s["group"]), ("Daily", "News"))
        self.assertEqual(self.post("/api/import", {"text": "[playlist]\nFile1=http://c.example/1\nTitle1=Two\n"})[1]["added"], 1)
        self.assertEqual(self.post("/api/import", {"text": "javascript:alert(1)\nfile:///etc/passwd"})[1]["added"], 0)

    def test_jellyfin_gets_radio_channels_with_plug_in_addresses(self):
        sid = self.add("/plain", "Jazz FM")
        text = self.get("/livetv.m3u")[1].decode()
        self.assertIn(f'tvg-id="radio-{sid}" tvg-name="Jazz FM" radio="true"', text)
        self.assertIn(f"http://127.0.0.1:{self.server.server_address[1]}/stream/{sid}", text)
        self.assertNotIn(self.base, text)
        real = self.app.setting
        self.app.setting = lambda k, d=None: {"jellyfin_address": "http://192.168.1.20:8798/"}.get(k, d)
        try:
            self.assertIn(f"\nhttp://192.168.1.20:8798/stream/{sid}\n", self.get("/livetv.m3u")[1].decode())
        finally:
            self.app.setting = real

    def test_subsonic_lists_stations_as_xml_and_json(self):
        sid = self.add("/plain", "Jazz & Blues")
        code, body, h = self.get("/rest/getInternetRadioStations.view?u=a&p=b&v=1.16.1&c=app")
        self.assertEqual(code, 200)
        import xml.etree.ElementTree as ET
        root = ET.fromstring(body)
        ns = "{http://subsonic.org/restapi}"
        self.assertEqual(root.get("status"), "ok")
        st = root.find(f"{ns}internetRadioStations/{ns}internetRadioStation")
        self.assertEqual((st.get("id"), st.get("name")), (sid, "Jazz & Blues"))
        self.assertTrue(st.get("streamUrl").endswith("/stream/" + sid))
        j = json.loads(self.get("/rest/getInternetRadioStations?f=json")[1])["subsonic-response"]
        self.assertEqual(j["internetRadioStations"]["internetRadioStation"][0]["id"], sid)
        self.assertEqual(ET.fromstring(self.get("/rest/ping.view")[1]).get("status"), "ok")
        self.assertIn(b'valid="true"', self.get("/rest/getLicense.view")[1])
        self.assertIn(b'status="failed"', self.get("/rest/getAlbumList2.view")[1])


class Icy(unittest.TestCase):
    def setUp(self):
        self.app = load()

    def test_relay_strips_titles(self):
        proxy = self.app.proxy
        meta = b"StreamTitle='A - B';"
        meta += b"\x00" * (-len(meta) % 16)
        raw = b"a" * 10 + bytes([len(meta) // 16]) + meta + b"b" * 10 + b"\x00" + b"c" * 3

        class R:
            def __init__(self):
                self.f = io.BytesIO(raw)

            def getheader(self, n, d=None):
                return "10" if n == "icy-metaint" else d

            def read(self, n):
                return self.f.read(n)
        out, titles = [], []
        proxy.relay(R(), out.append, titles.append)
        self.assertEqual(b"".join(out), b"a" * 10 + b"b" * 10 + b"c" * 3)
        self.assertEqual(titles, ["A - B"])

    def test_split_title_and_first_stream(self):
        p = self.app.proxy
        self.assertEqual(p.split_title(b"StreamTitle='x y';StreamUrl='';\x00\x00"), "x y")
        self.assertEqual(p.split_title(b"nothing"), "")
        self.assertEqual(p.first_stream("[playlist]\nFile1=http://a/b\n", "http://z/"), "http://a/b")
        self.assertEqual(p.first_stream("#EXTM3U\n/rel\n", "http://z/"), None)


class Directory(unittest.TestCase):
    def setUp(self):
        self.app = load()

    def test_search_lists_working_stations_and_registers_them(self):
        d, st = self.app.directory, self.app.stations
        calls = []

        def fetch(url, headers=None, timeout=0):
            calls.append((url, headers))
            return [{"stationuuid": "u1", "name": "Jazz FM", "url_resolved": "http://a.example/live", "lastcheckok": 1,
                     "country": "UK", "codec": "MP3", "bitrate": 128, "tags": "jazz", "favicon": "https://a.example/l.png"},
                    {"stationuuid": "u2", "name": "Dead", "url_resolved": "http://b.example/x", "lastcheckok": 0},
                    {"stationuuid": "u3", "name": "Odd", "url_resolved": "ftp://c.example/x", "lastcheckok": 1}]
        found = d.search(fetch, tag="jazz")
        self.assertEqual([s["name"] for s in found], ["Jazz FM"])
        self.assertIn("Starboard-Radio", calls[0][1]["User-Agent"])
        self.assertIn("hidebroken=true", calls[0][0])
        self.assertIsNotNone(st.lookup(found[0]["id"], []))
        with self.assertRaises(d.DirectoryError):
            d.search(fetch)

    def test_falls_back_to_the_next_server_and_votes_are_limited(self):
        d = self.app.directory
        seen = []

        def fetch(url, headers=None, timeout=0):
            seen.append(url)
            if len(seen) == 1:
                raise OSError("down")
            return []
        d._get(fetch, "/x", ["https://one", "https://two"])
        self.assertEqual(seen, ["https://one/x", "https://two/x"])
        d._voted.clear()
        self.assertIn("Thank you", d.vote(lambda *a, **k: {}, "u9", now=1000))
        self.assertIn("a few minutes", d.vote(lambda *a, **k: {}, "u9", now=1100))
        self.assertIn("Thank you", d.vote(lambda *a, **k: {}, "u9", now=1700))


if __name__ == "__main__":
    unittest.main()
