"""The stream proxy: a station's audio, passed through the plug-in's own address.

Why: a plain http:// station cannot play inside an https:// page (the browser blocks it as mixed content), and a
Chromecast takes only https:// addresses. Played through here, every station has the plug-in's own address, which is
https:// when the plug-in is reached through an https:// address (the Web address setting).

What it guards:
- Only a station's address from the list or a search, never one from a request (stations.py).
- Every address, and every redirect, is looked up first and refused when it points inside the network (loopback,
  link-local, private ranges, and Starboard's own), unless the owner allows stations on the home network. The
  connection then goes to the address that was checked, so a name that changes its answer cannot slip past.
- At most MOST_LISTENERS at once, and each ends when the station stops sending.
- ICY titles (the song names a station sends inside the audio) are read here and taken out, so the player gets clean
  audio and shows the title itself.
"""
import http.client
import ipaddress
import socket
import ssl
import threading
import urllib.parse

AGENT = "Starboard-Radio/0.1 (+https://github.com/TheMightyTRex/starboard-plugins)"
REDIRECTS = 4
CONNECT_SECONDS = 10
READ_SECONDS = 20
CHUNK = 8192
MOST_LISTENERS = 8
PLAYLISTS = ("audio/x-mpegurl", "audio/mpegurl", "application/vnd.apple.mpegurl", "audio/x-scpls", "application/pls+xml")
KEEP = ("content-type", "icy-name", "icy-genre", "icy-br", "icy-description")

_lock = threading.Lock()
_listeners = {}


class ProxyError(Exception):
    """A reason, in plain words, a station could not be played."""


def allowed_ip(ip, lan=False):
    """False for an address that is inside the network. lan=True lets private ranges through, never loopback,
    link-local (which holds cloud metadata services) or unspecified ones."""
    if ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast or ip.is_reserved:
        return False
    if getattr(ip, "ipv4_mapped", None):
        return allowed_ip(ip.ipv4_mapped, lan)
    return True if lan and ip.is_private else ip.is_global


def resolve(host, port, lan=False, loopback=False):
    """The first address of host that may be connected to. Raises ProxyError when none may."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        raise ProxyError("The station's address could not be found") from None
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if loopback or allowed_ip(ip, lan):
            return str(ip)
    raise ProxyError("That station's address is inside your network, which stations are not allowed to be. "
                     "Turn on Stations on your home network if it is your own")


class Pinned(http.client.HTTPConnection):
    """Connects to one checked address, and for https checks the certificate against the name."""

    def __init__(self, host, port, ip, secure):
        super().__init__(host, port, timeout=CONNECT_SECONDS)
        self.ip, self.secure = ip, secure

    def connect(self):
        sock = socket.create_connection((self.ip, self.port), timeout=CONNECT_SECONDS)
        if self.secure:
            ctx = ssl.create_default_context()
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            sock = ctx.wrap_socket(sock, server_hostname=self.host)
        sock.settimeout(READ_SECONDS)
        self.sock = sock


def first_stream(text, base):
    """The first station address in an M3U or PLS playlist, or None."""
    for line in str(text).splitlines():
        line = line.strip()
        if line.lower().startswith("file1="):
            line = line[6:].strip()
        if line.lower().startswith(("http://", "https://")):
            return urllib.parse.urljoin(base, line)
    return None


def open_station(url, lan=False, loopback=False):
    """(response, connection) for a station's audio: redirects followed (each one checked) and a playlist address
    resolved to the stream it names."""
    playlists = 0
    for _ in range(REDIRECTS + 3):
        p = urllib.parse.urlsplit(url)
        secure = p.scheme == "https"
        port = p.port or (443 if secure else 80)
        ip = resolve(p.hostname, port, lan, loopback)
        conn = Pinned(p.hostname, port, ip, secure)
        path = (p.path or "/") + (f"?{p.query}" if p.query else "")
        try:
            conn.request("GET", path, headers={"User-Agent": AGENT, "Icy-MetaData": "1", "Accept": "*/*",
                                               "Host": p.netloc})
            r = conn.getresponse()
        except (OSError, http.client.HTTPException, ssl.SSLError) as e:
            conn.close()
            raise ProxyError(f"The station did not answer ({type(e).__name__})") from None
        if r.status in (301, 302, 303, 307, 308) and r.getheader("Location"):
            url = urllib.parse.urljoin(url, r.getheader("Location"))
            conn.close()
            if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
                raise ProxyError("The station sent you somewhere that is not a web address")
            continue
        if r.status != 200:
            conn.close()
            raise ProxyError(f"The station answered {r.status}")
        kind = (r.getheader("Content-Type") or "").split(";")[0].strip().lower()
        if kind in PLAYLISTS and playlists < 2:
            body = r.read(65536).decode("utf-8", "replace")
            conn.close()
            nxt = first_stream(body, url)
            if not nxt:
                raise ProxyError("The playlist the station gave holds no stream")
            playlists += 1
            url = nxt
            continue
        return r, conn
    raise ProxyError("The station sent you round too many times")


def split_title(meta):
    """The StreamTitle of an ICY metadata block, or ''."""
    text = meta.rstrip(b"\x00").decode("utf-8", "replace")
    start = text.find("StreamTitle='")
    if start < 0:
        return ""
    start += len("StreamTitle='")
    end = text.find("';", start)
    return " ".join(text[start:end if end >= 0 else len(text)].split())[:200]


def read_exactly(r, n):
    out = b""
    while len(out) < n:
        chunk = r.read(n - len(out))
        if not chunk:
            break
        out += chunk
    return out


def relay(r, write, on_title=None):
    """Sends the station's audio to write(bytes), ICY titles removed and passed to on_title(title). Ends when the
    station stops or write raises (a listener who left)."""
    every = int(r.getheader("icy-metaint") or 0)
    if not 0 < every <= 1 << 20:
        while True:
            chunk = r.read(CHUNK)
            if not chunk:
                return
            write(chunk)
    while True:
        left = every
        while left > 0:
            chunk = r.read(min(CHUNK, left))
            if not chunk:
                return
            write(chunk)
            left -= len(chunk)
        size = r.read(1)
        if not size:
            return
        if size[0]:
            meta = read_exactly(r, size[0] * 16)
            title = split_title(meta)
            if title and on_title:
                on_title(title)


def join(sid, most=MOST_LISTENERS):
    """Counts a listener in. False when there are already `most`."""
    with _lock:
        if sum(_listeners.values()) >= most:
            return False
        _listeners[sid] = _listeners.get(sid, 0) + 1
        return True


def leave(sid):
    with _lock:
        _listeners[sid] = _listeners.get(sid, 1) - 1
        if _listeners[sid] <= 0:
            _listeners.pop(sid, None)


def listeners():
    with _lock:
        return sum(_listeners.values())
