"""Radio speakers (DASH-874, R3): Cast messages, DLNA and Sonos control, the address rules and the page's API. The
speakers here are small servers made for the test: a Cast speaker over TLS (a certificate made with openssl) and a
UPnP device."""
import importlib
import json
import os
import re
import socket
import ssl
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from helpers import ROOT  # noqa: E402

DIR = os.path.join(ROOT, "radio-speakers")
SID = "0123456789ab"


def load():
    tmp = tempfile.TemporaryDirectory()
    run, data = os.path.join(tmp.name, "run"), os.path.join(tmp.name, "data")
    os.makedirs(run)
    os.makedirs(data)
    with open(os.path.join(run, "settings.json"), "w") as f:
        json.dump({}, f)
    os.environ.update(PLUGIN_RUN=run, PLUGIN_DATA=data, ALLOW_LOOPBACK="1")
    sys.path.insert(0, DIR)
    for name in ("sbplugin", "addresses", "castv2", "upnp", "speakers", "page", "app"):
        sys.modules.pop(name, None)
    app = importlib.import_module("app")
    sys.path.remove(DIR)
    app._tmp, app._run = tmp, run
    return app


def cast_speaker(certdir):
    """A Cast speaker: answers CONNECT, GET_STATUS, LAUNCH, LOAD, SET_VOLUME and STOP, and keeps what it was sent."""
    key, crt = os.path.join(certdir, "k.pem"), os.path.join(certdir, "c.pem")
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", crt, "-days", "2", "-subj", "/CN=speaker"],
                   check=True, capture_output=True)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(crt, key)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(5)
    state = {"app": False, "volume": 0.2, "got": [], "port": sock.getsockname()[1]}
    sys.path.insert(0, DIR)
    import castv2
    sys.path.remove(DIR)

    def status():
        return {"status": {"volume": {"level": state["volume"]},
                           "applications": [{"appId": castv2.APP_ID, "transportId": "tr-1", "sessionId": "ses-1"}] if state["app"] else []}}

    def serve(conn):
        try:
            conn = ctx.wrap_socket(conn, server_side=True)
            while True:
                head = b""
                while len(head) < 4:
                    p = conn.recv(4 - len(head))
                    if not p:
                        return
                    head += p
                n = struct.unpack(">I", head)[0]
                data = b""
                while len(data) < n:
                    data += conn.recv(n - len(data))
                m = castv2.decode(data)
                p = m["payload"]
                state["got"].append((m["dest"], m["namespace"], p))
                reply = None
                if p.get("type") == "GET_STATUS":
                    reply = ("receiver-0", castv2.RECEIVER, {"type": "RECEIVER_STATUS", **status()})
                elif p.get("type") == "LAUNCH":
                    state["app"] = True
                    reply = ("receiver-0", castv2.RECEIVER, {"type": "RECEIVER_STATUS", **status()})
                elif p.get("type") == "SET_VOLUME":
                    state["volume"] = p["volume"]["level"]
                    reply = ("receiver-0", castv2.RECEIVER, {"type": "RECEIVER_STATUS", **status()})
                elif p.get("type") == "LOAD":
                    reply = ("tr-1", castv2.MEDIA, {"type": "MEDIA_STATUS", "status": []})
                elif p.get("type") == "STOP":
                    state["app"] = False
                if reply:
                    out = castv2.encode(reply[0], "sender-0", reply[1], {**reply[2], "requestId": p.get("requestId")})
                    conn.sendall(struct.pack(">I", len(out)) + out)
        except (OSError, ssl.SSLError):
            pass
        finally:
            conn.close()

    def accept():
        while True:
            try:
                c, _ = sock.accept()
            except OSError:
                return
            threading.Thread(target=serve, args=(c,), daemon=True).start()
    threading.Thread(target=accept, daemon=True).start()
    state["close"] = sock.close
    return state


def upnp_device(evil=False):
    """A DLNA renderer: /desc.xml names its services; its SOAP actions are kept."""
    state = {"actions": [], "volume": 25, "playing": False}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):  # noqa: N802
            other = "http://203.0.113.9/ctl" if evil else "/ctl/av"
            body = ('<root xmlns="urn:schemas-upnp-org:device-1-0"><device><serviceList>'
                    f'<service><serviceType>urn:schemas-upnp-org:service:AVTransport:1</serviceType><controlURL>{other}</controlURL></service>'
                    '<service><serviceType>urn:schemas-upnp-org:service:RenderingControl:1</serviceType><controlURL>/ctl/rc</controlURL></service>'
                    '</serviceList></device></root>').encode()
            if self.path == "/bomb.xml":
                body = b'<!DOCTYPE x [<!ENTITY a "aaaa">]><root/>'
            self.send_response(200 if self.path in ("/desc.xml", "/xml/device_description.xml", "/bomb.xml") else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):  # noqa: N802
            data = self.rfile.read(int(self.headers["Content-Length"])).decode()
            action = self.headers["SOAPACTION"].strip('"').split("#")[1]
            state["actions"].append((self.path, action, data))
            if action == "Play":
                state["playing"] = True
            if action == "Stop":
                state["playing"] = False
            if action == "SetVolume":
                state["volume"] = int(re.search(r"<DesiredVolume>(\d+)<", data).group(1))
            body = {"GetTransportInfo": f"<CurrentTransportState>{'PLAYING' if state['playing'] else 'STOPPED'}</CurrentTransportState>",
                    "GetVolume": f"<CurrentVolume>{state['volume']}</CurrentVolume>"}.get(action, "")
            out = f'<s:Envelope xmlns:s="x"><s:Body>{body}</s:Body></s:Envelope>'.encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    state["srv"], state["port"] = srv, srv.server_address[1]
    return state


def radio_server(stations):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):  # noqa: N802
            body = json.dumps({"stations": stations}).encode()
            self.send_response(200 if self.path == "/api/stations" else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.certs = tempfile.TemporaryDirectory()
        cls.cast = cast_speaker(cls.certs.name)
        cls.dlna = upnp_device()
        cls.radio = radio_server([{"id": SID, "name": "Test FM", "url": "http://x/y"}, {"id": "bad", "name": "No"}])
        cls.app = load()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), cls.app.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.radio_url = f"http://127.0.0.1:{cls.radio.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        for s in (cls.server, cls.radio, cls.dlna["srv"]):
            s.shutdown()
        cls.cast["close"]()
        os.environ.pop("ALLOW_LOOPBACK", None)

    def setUp(self):
        self.app.keep("speakers", [])
        self.settings({"radio_address": self.radio_url})
        self.cast.update(app=False, got=[])
        self.dlna.update(actions=[], playing=False)

    def settings(self, values):
        with open(os.path.join(self.app._run, "settings.json"), "w") as f:
            json.dump(values, f)

    def post(self, path, body):
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode(), method="POST")
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def get(self, path):
        try:
            with urllib.request.urlopen(self.url + path, timeout=15) as r:
                return r.status, json.loads(r.read()) if r.headers["Content-Type"].startswith("application/json") else r.read()
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def add(self, kind, address, name="Kitchen"):
        code, d = self.post("/api/speakers/add", {"name": name, "kind": kind, "address": address})
        self.assertEqual(code, 200, d)
        return d["id"]


class Addresses(unittest.TestCase):
    def test_only_home_ip_addresses(self):
        sys.path.insert(0, DIR)
        import addresses
        sys.path.remove(DIR)
        for ok in ("192.168.1.40", "10.0.0.5", "172.16.3.4", "169.254.1.1", "fe80::1"):
            self.assertEqual(addresses.home_ip(ok), ok)
        for bad in ("8.8.8.8", "127.0.0.1", "0.0.0.0", "224.0.0.1", "speaker.local", "", "192.168.1.1/x", "::1"):
            with self.assertRaises(addresses.AddressError, msg=bad):
                addresses.home_ip(bad)
        self.assertEqual(addresses.split("192.168.1.40", 8009), ("192.168.1.40", 8009, ""))
        self.assertEqual(addresses.split("http://192.168.1.5:49152/d.xml", 80), ("192.168.1.5", 49152, "/d.xml"))
        with self.assertRaises(addresses.AddressError):
            addresses.split("ftp://192.168.1.5", 80)


class Protocol(unittest.TestCase):
    def test_a_cast_message_round_trips(self):
        sys.path.insert(0, DIR)
        import castv2
        sys.path.remove(DIR)
        m = castv2.decode(castv2.encode("sender-0", "receiver-0", castv2.MEDIA, {"type": "LOAD", "n": "é" * 200}))
        self.assertEqual((m["source"], m["dest"], m["namespace"], m["payload"]["n"]), ("sender-0", "receiver-0", castv2.MEDIA, "é" * 200))


class Cast(Case):
    def test_play_stop_volume_and_state(self):
        sp = self.add("cast", f"127.0.0.1:{self.cast['port']}")
        # an http:// station address is refused for a Chromecast, with the reason
        code, d = self.post("/api/play", {"id": sp, "station": SID})
        self.assertEqual(code, 400)
        self.assertIn("https://", d["error"])
        https = self.radio_url.replace("http://", "https://")
        real = self.app.station_url
        self.app.station_url = lambda sid: f"{https}/stream/{sid}"  # the list still comes from the fake Radio over http
        try:
            code, d = self.post("/api/play", {"id": sp, "station": SID})
        finally:
            self.app.station_url = real
        self.assertEqual(code, 200, d)
        load_msgs = [p for _, ns, p in self.cast["got"] if p.get("type") == "LOAD"]
        self.assertEqual(len(load_msgs), 1)
        media = load_msgs[0]["media"]
        self.assertEqual((media["contentId"], media["streamType"], media["contentType"]), (f"{https}/stream/{SID}", "LIVE", "audio/mpeg"))
        self.assertEqual(self.get(f"/api/state?id={sp}")[1], {"playing": True, "volume": 20})
        self.assertEqual(self.post("/api/volume", {"id": sp, "level": 55})[0], 200)
        self.assertEqual(self.get(f"/api/state?id={sp}")[1]["volume"], 55)
        self.assertEqual(self.post("/api/stop", {"id": sp})[0], 200)
        self.assertEqual(self.get(f"/api/state?id={sp}")[1]["playing"], False)

    def test_a_speaker_that_does_not_answer_is_said_plainly(self):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        sp = self.add("cast", f"127.0.0.1:{port}", "Gone")
        code, d = self.post("/api/stop", {"id": sp})
        self.assertEqual(code, 400)
        self.assertIn("did not answer", d["error"])


class Dlna(Case):
    def test_play_stop_volume_state(self):
        sp = self.add("dlna", f"http://127.0.0.1:{self.dlna['port']}/desc.xml")
        code, d = self.post("/api/play", {"id": sp, "station": SID})
        self.assertEqual(code, 200, d)
        acts = [a for _, a, _ in self.dlna["actions"]]
        self.assertEqual(acts, ["SetAVTransportURI", "Play"])
        uri = self.dlna["actions"][0][2]
        self.assertIn(f"{self.radio_url}/stream/{SID}", uri)
        self.assertNotIn("x-rincon", uri)
        self.assertEqual(self.get(f"/api/state?id={sp}")[1], {"playing": True, "volume": 25})
        self.assertEqual(self.post("/api/volume", {"id": sp, "level": 140})[0], 200)  # held to 100
        self.assertEqual(self.get(f"/api/state?id={sp}")[1]["volume"], 100)
        self.post("/api/stop", {"id": sp})
        self.assertEqual(self.get(f"/api/state?id={sp}")[1]["playing"], False)

    def test_sonos_gets_its_own_address_form(self):
        sys.path.insert(0, DIR)
        import upnp
        sys.path.remove(DIR)
        self.assertEqual(upnp.sonos_uri("https://r.example/stream/ab"), "x-rincon-mp3radio://r.example/stream/ab")
        sp = self.add("sonos", f"127.0.0.1:{self.dlna['port']}")  # the Sonos description path is filled in
        self.assertEqual(self.post("/api/play", {"id": sp, "station": SID})[0], 200)
        self.assertIn("x-rincon-mp3radio://", self.dlna["actions"][0][2])

    def test_a_control_address_on_another_computer_is_refused(self):
        evil = upnp_device(evil=True)
        try:
            sp = self.add("dlna", f"http://127.0.0.1:{evil['port']}/desc.xml", "Evil")
            code, d = self.post("/api/play", {"id": sp, "station": SID})
            self.assertEqual(code, 400)
            self.assertEqual(evil["actions"], [])
        finally:
            evil["srv"].shutdown()

    def test_a_description_with_entities_is_refused(self):
        sp = self.add("dlna", f"http://127.0.0.1:{self.dlna['port']}/bomb.xml", "Bomb")
        self.assertEqual(self.post("/api/stop", {"id": sp})[0], 400)


class Page(Case):
    def test_list_add_remove_and_limits(self):
        self.assertEqual(self.post("/api/speakers/add", {"name": "x", "kind": "cast", "address": "8.8.8.8"})[0], 400)
        self.assertEqual(self.post("/api/speakers/add", {"name": "x", "kind": "cast", "address": "speaker.local"})[0], 400)
        self.assertEqual(self.post("/api/speakers/add", {"name": "x", "kind": "toaster", "address": "192.168.1.4"})[0], 400)
        self.assertEqual(self.post("/api/speakers/add", {"name": "x", "kind": "dlna", "address": "192.168.1.4"})[0], 400)  # no description file
        sp = self.add("cast", "192.168.1.40", "Lounge<b>")
        self.assertEqual(self.post("/api/speakers/add", {"name": "y", "kind": "cast", "address": "192.168.1.40"})[0], 400)  # twice
        d = self.get("/api/speakers")[1]
        self.assertEqual([s["name"] for s in d["speakers"]], ["Loungeb"])  # the angle brackets are taken out
        self.assertEqual(self.get("/card")[1]["value"], 1)
        self.post("/api/speakers/remove", {"id": sp})
        self.assertEqual(self.get("/api/speakers")[1]["speakers"], [])

    def test_only_a_station_in_radios_list_plays(self):
        sp = self.add("dlna", f"http://127.0.0.1:{self.dlna['port']}/desc.xml")
        self.assertEqual(self.post("/api/play", {"id": sp, "station": "ffffffffffff"})[0], 400)
        self.assertEqual(self.post("/api/play", {"id": sp, "station": "http://evil/x"})[0], 400)
        self.assertEqual(self.post("/api/play", {"id": "nope", "station": SID})[0], 400)
        self.assertEqual(self.dlna["actions"], [])

    def test_radio_address_unset_and_the_warnings(self):
        self.settings({})
        self.assertEqual(self.get("/api/stations")[0], 400)
        self.assertIn("not set", self.get("/api/speakers")[1]["warning"])
        self.settings({"radio_address": "http://192.168.1.20:8798"})
        self.assertIn("Chromecast", self.get("/api/speakers")[1]["warning"])
        self.settings({"radio_address": "https://radio.example.com"})
        self.assertEqual(self.get("/api/speakers")[1]["warning"], "")

    def test_music_assistant_link_only_for_a_web_address(self):
        self.settings({"music_assistant_address": "javascript:alert(1)"})
        self.assertEqual(self.get("/api/speakers")[1]["assistant"], "")
        self.settings({"music_assistant_address": "http://192.168.1.20:8095"})
        self.assertEqual(self.get("/assistant-link")[1]["items"][0]["address"], "http://192.168.1.20:8095")

    def test_the_page_and_health(self):
        self.assertEqual(self.get("/health")[1], {"ok": True})
        code, body = self.get("/")
        self.assertEqual(code, 200)
        self.assertIn(b"Radio speakers", body)


if __name__ == "__main__":
    unittest.main()
