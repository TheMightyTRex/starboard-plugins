"""The speaker list, and one set of actions over the three kinds: Cast, Sonos and other DLNA players."""
import hashlib

import addresses
import castv2
import upnp

KINDS = {"cast": "Chromecast or Google Cast", "sonos": "Sonos", "dlna": "Other DLNA speaker"}
MOST = 20


class SpeakerError(ValueError):
    pass


def make(name, kind, address, loopback=False):
    if kind not in KINDS:
        raise SpeakerError("Choose Chromecast, Sonos or Other DLNA speaker")
    try:
        if kind == "cast":
            ip, port, path = addresses.split(address, castv2.PORT, loopback)
        elif kind == "sonos":
            ip, port, path = addresses.split(address, upnp.SONOS_PORT, loopback)
            path = path if path not in ("", "/") else upnp.SONOS_PATH
        else:
            ip, port, path = addresses.split(address, 80, loopback)
            if path in ("", "/"):
                raise SpeakerError("A DLNA speaker needs the address of its description file, such as http://192.168.1.50:49152/description.xml")
    except addresses.AddressError as e:
        raise SpeakerError(str(e)) from None
    return {"id": hashlib.sha256(f"{kind}|{ip}|{port}".encode()).hexdigest()[:12], "name": addresses.safe_name(name, KINDS[kind]),
            "kind": kind, "host": ip, "port": port, "path": path}


def add(items, s):
    if any(i["id"] == s["id"] for i in items):
        raise SpeakerError("That speaker is already in your list")
    if len(items) >= MOST:
        raise SpeakerError(f"The list holds {MOST} speakers at most")
    return items + [s]


def remove(items, sid):
    return [i for i in items if i["id"] != sid]


def lookup(items, sid):
    return next((i for i in items if i["id"] == sid), None)


def _control(s):
    return upnp.describe(s["host"], s["port"], s["path"])


def play(s, url, title):
    try:
        if s["kind"] == "cast":
            if not url.startswith("https://"):
                raise SpeakerError("A Chromecast needs an https:// address for the station. Set Radio's web address first.")
            castv2.play(s["host"], url, title, port=s["port"])
        else:
            upnp.play(s["host"], s["port"], _control(s), url, title, sonos=s["kind"] == "sonos")
    except (castv2.CastError, upnp.UpnpError) as e:
        raise SpeakerError(str(e)) from None


def stop(s):
    try:
        if s["kind"] == "cast":
            castv2.stop(s["host"], port=s["port"])
        else:
            upnp.stop(s["host"], s["port"], _control(s))
    except (castv2.CastError, upnp.UpnpError) as e:
        raise SpeakerError(str(e)) from None


def volume(s, level):
    try:
        if s["kind"] == "cast":
            castv2.set_volume(s["host"], int(level) / 100, port=s["port"])
        else:
            upnp.set_volume(s["host"], s["port"], _control(s), level)
    except (castv2.CastError, upnp.UpnpError, ValueError) as e:
        raise SpeakerError(str(e)) from None


def state(s):
    try:
        return castv2.state(s["host"], port=s["port"]) if s["kind"] == "cast" else upnp.state(s["host"], s["port"], _control(s))
    except (castv2.CastError, upnp.UpnpError) as e:
        raise SpeakerError(str(e)) from None
