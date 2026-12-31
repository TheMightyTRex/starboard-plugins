"""A small Google Cast sender: just enough of CASTV2 to start a station on the Default Media Receiver, stop it and set the
volume. Python's standard library only. Each call opens a connection, does one thing and closes; the speaker keeps
playing without us. The speaker's certificate is the speaker's own (self-signed), so it is not checked: the address is
one the owner gave and addresses.py keeps it inside the home network."""
import json
import socket
import ssl
import struct

PORT = 8009
APP_ID = "CC1AD845"  # the Default Media Receiver, which plays an address
CONNECTION, HEARTBEAT = "urn:x-cast:com.google.cast.tp.connection", "urn:x-cast:com.google.cast.tp.heartbeat"
RECEIVER, MEDIA = "urn:x-cast:com.google.cast.receiver", "urn:x-cast:com.google.cast.media"
MAX_FRAME = 256 * 1024


class CastError(Exception):
    pass


def _varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _field(num, wire, data):
    return _varint(num << 3 | wire) + data


def _text(num, s):
    b = s.encode()
    return _field(num, 2, _varint(len(b)) + b)


def encode(source, dest, namespace, payload):
    """A CastMessage: version 0, source, destination, namespace, a string payload."""
    return (_field(1, 0, _varint(0)) + _text(2, source) + _text(3, dest) + _text(4, namespace)
            + _field(5, 0, _varint(0)) + _text(6, json.dumps(payload, separators=(",", ":"))))


def decode(data):
    """A CastMessage back into {source, dest, namespace, payload (parsed JSON or {})}."""
    out, i = {}, 0
    while i < len(data):
        key, i = _read_varint(data, i)
        num, wire = key >> 3, key & 7
        if wire == 0:
            val, i = _read_varint(data, i)
        elif wire == 2:
            n, i = _read_varint(data, i)
            val, i = data[i:i + n], i + n
        else:
            raise CastError("A message from the speaker was not understood")
        out[num] = val
    try:
        payload = json.loads(out.get(6, b"{}").decode())
    except ValueError:
        payload = {}
    return {"source": out.get(2, b"").decode(), "dest": out.get(3, b"").decode(), "namespace": out.get(4, b"").decode(),
            "payload": payload if isinstance(payload, dict) else {}}


def _read_varint(data, i):
    shift = n = 0
    while True:
        if i >= len(data):
            raise CastError("A message from the speaker was cut short")
        b = data[i]
        i += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            return n, i
        shift += 7
        if shift > 63:
            raise CastError("A message from the speaker was not understood")


class Session:
    def __init__(self, host, port=PORT, timeout=8):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # the speaker's own certificate, for an address the owner gave
        try:
            raw = socket.create_connection((host, port), timeout=timeout)
            self.sock = ctx.wrap_socket(raw)
        except OSError as e:
            raise CastError("The speaker did not answer. Check it is on and on the same network.") from e
        self.sock.settimeout(timeout)
        self.rid = 0
        self.send("sender-0", "receiver-0", CONNECTION, {"type": "CONNECT"})

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def send(self, source, dest, namespace, payload):
        data = encode(source, dest, namespace, payload)
        try:
            self.sock.sendall(struct.pack(">I", len(data)) + data)
        except OSError as e:
            raise CastError("The speaker stopped answering") from e

    def read(self):
        head = self._exactly(4)
        n = struct.unpack(">I", head)[0]
        if n > MAX_FRAME:
            raise CastError("A message from the speaker was too long")
        return decode(self._exactly(n))

    def _exactly(self, n):
        buf = b""
        while len(buf) < n:
            try:
                piece = self.sock.recv(n - len(buf))
            except OSError as e:
                raise CastError("The speaker did not answer in time") from e
            if not piece:
                raise CastError("The speaker closed the connection")
            buf += piece
        return buf

    def ask(self, dest, namespace, payload, want):
        """Send a request and return the first answer of a type in want (a tuple); ping and other talk is skipped."""
        self.rid += 1
        self.send("sender-0", dest, namespace, {**payload, "requestId": self.rid})
        for _ in range(40):
            m = self.read()
            if m["namespace"] == HEARTBEAT and m["payload"].get("type") == "PING":
                self.send("sender-0", m["source"], HEARTBEAT, {"type": "PONG"})
            elif m["payload"].get("type") in want:
                return m["payload"]
            elif m["payload"].get("type") in ("LAUNCH_ERROR", "LOAD_FAILED", "LOAD_CANCELLED", "INVALID_REQUEST"):
                raise CastError("The speaker refused: " + str(m["payload"].get("reason") or m["payload"].get("type")).replace("_", " ").lower())
        raise CastError("The speaker did not answer")

    def status(self):
        return self.ask("receiver-0", RECEIVER, {"type": "GET_STATUS"}, ("RECEIVER_STATUS",)).get("status", {})


def _app(status):
    for a in status.get("applications") or []:
        if a.get("appId") == APP_ID:
            return a
    return None


def play(host, url, title, content_type="audio/mpeg", port=PORT, timeout=8):
    s = Session(host, port, timeout)
    try:
        app = _app(s.status())
        if not app:
            st = s.ask("receiver-0", RECEIVER, {"type": "LAUNCH", "appId": APP_ID}, ("RECEIVER_STATUS",)).get("status", {})
            for _ in range(10):
                app = _app(st)
                if app:
                    break
                st = s.status()
        if not app:
            raise CastError("The speaker did not start its player")
        dest = app.get("transportId") or app.get("sessionId")
        s.send("sender-0", dest, CONNECTION, {"type": "CONNECT"})
        s.ask(dest, MEDIA, {"type": "LOAD", "autoplay": True, "media": {
            "contentId": url, "streamType": "LIVE", "contentType": content_type,
            "metadata": {"metadataType": 3, "title": title}}}, ("MEDIA_STATUS",))
    finally:
        s.close()


def stop(host, port=PORT, timeout=8):
    s = Session(host, port, timeout)
    try:
        app = _app(s.status())
        if app:
            s.send("sender-0", "receiver-0", RECEIVER, {"type": "STOP", "sessionId": app.get("sessionId"), "requestId": 99})
    finally:
        s.close()


def set_volume(host, level, port=PORT, timeout=8):
    s = Session(host, port, timeout)
    try:
        s.ask("receiver-0", RECEIVER, {"type": "SET_VOLUME", "volume": {"level": max(0.0, min(1.0, float(level)))}}, ("RECEIVER_STATUS",))
    finally:
        s.close()


def state(host, port=PORT, timeout=8):
    """{'playing': bool, 'volume': 0 to 100}"""
    s = Session(host, port, timeout)
    try:
        st = s.status()
        return {"playing": bool(_app(st)), "volume": round(float((st.get("volume") or {}).get("level", 0)) * 100)}
    finally:
        s.close()
