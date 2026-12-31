"""DLNA and Sonos speakers: UPnP AVTransport (set the address, play, stop) and RenderingControl (volume), over plain
HTTP on the home network. Python's standard library only. The device description names the control addresses, and a
control address on any other computer than the speaker is refused."""
import http.client
import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin, urlsplit
from xml.sax.saxutils import escape

SONOS_PORT, SONOS_PATH = 1400, "/xml/device_description.xml"
AV, RC = "urn:schemas-upnp-org:service:AVTransport:1", "urn:schemas-upnp-org:service:RenderingControl:1"
LIMIT = 256 * 1024


class UpnpError(Exception):
    pass


def _http(host, port, method, path, body=None, headers=None, timeout=8):
    c = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read(LIMIT)
        return r.status, data
    except (OSError, http.client.HTTPException) as e:
        raise UpnpError("The speaker did not answer. Check it is on and on the same network.") from e
    finally:
        c.close()


def parse_description(xml, base):
    """{service type: control url} for AVTransport and RenderingControl, each on the same computer as the description."""
    if re.search(rb"<!(DOCTYPE|ENTITY)", xml, re.I):
        raise UpnpError("The speaker's description was not understood")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        raise UpnpError("The speaker's description was not understood") from None
    where = urlsplit(base)
    out = {}
    for el in root.iter():
        if el.tag.endswith("}service") or el.tag == "service":
            kids = {k.tag.split("}")[-1]: (k.text or "").strip() for k in el}
            kind = kids.get("serviceType", "")
            if kind in (AV, RC) and kids.get("controlURL"):
                full = urlsplit(urljoin(base, kids["controlURL"]))
                if full.hostname == where.hostname and (full.port or 80) == (where.port or 80):
                    out[kind] = full.path + (("?" + full.query) if full.query else "")
    return out


def describe(host, port, path):
    status, xml = _http(host, port, "GET", path or "/")
    if status != 200:
        raise UpnpError("The speaker did not give its description")
    found = parse_description(xml, f"http://{host}:{port}{path or '/'}")
    if AV not in found:
        raise UpnpError("That device cannot play an address (it has no AVTransport service)")
    return found


def soap(host, port, control, service, action, args, timeout=8):
    inner = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in args)
    body = ('<?xml version="1.0" encoding="utf-8"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{service}">{inner}</u:{action}></s:Body></s:Envelope>').encode()
    status, data = _http(host, port, "POST", control, body, {"Content-Type": 'text/xml; charset="utf-8"', "SOAPACTION": f'"{service}#{action}"'}, timeout)
    if status != 200:
        raise UpnpError("The speaker refused: " + _fault(data))
    return data


def _fault(data):
    m = re.search(rb"<errorDescription>([^<]{1,80})", data)
    return m.group(1).decode(errors="replace") if m else "no reason given"


def sonos_uri(url):
    """Sonos plays a radio stream from x-rincon-mp3radio://host/path (the http:// or https:// start is replaced)."""
    return "x-rincon-mp3radio://" + re.sub(r"^https?://", "", url)


def didl(title, url):
    return ('<DIDL-Lite xmlns="urn:schemas-upnp-org:metadata-1-0/DIDL-Lite/" xmlns:dc="http://purl.org/dc/elements/1.1/" '
            'xmlns:upnp="urn:schemas-upnp-org:metadata-1-0/upnp/"><item id="1" parentID="0" restricted="1">'
            f'<dc:title>{escape(title)}</dc:title><upnp:class>object.item.audioItem.audioBroadcast</upnp:class>'
            f'<res protocolInfo="http-get:*:audio/mpeg:*">{escape(url)}</res></item></DIDL-Lite>')


def play(host, port, control, url, title, sonos=False):
    uri = sonos_uri(url) if sonos else url
    soap(host, port, control[AV], AV, "SetAVTransportURI", [("InstanceID", 0), ("CurrentURI", uri), ("CurrentURIMetaData", didl(title, uri))])
    soap(host, port, control[AV], AV, "Play", [("InstanceID", 0), ("Speed", 1)])


def stop(host, port, control):
    soap(host, port, control[AV], AV, "Stop", [("InstanceID", 0)])


def set_volume(host, port, control, level):
    if RC not in control:
        raise UpnpError("That speaker has no volume control here")
    soap(host, port, control[RC], RC, "SetVolume", [("InstanceID", 0), ("Channel", "Master"), ("DesiredVolume", max(0, min(100, int(level))))])


def state(host, port, control):
    out = {"playing": False, "volume": None}
    t = soap(host, port, control[AV], AV, "GetTransportInfo", [("InstanceID", 0)])
    out["playing"] = b"<CurrentTransportState>PLAYING" in t
    if RC in control:
        v = re.search(rb"<CurrentVolume>(\d+)<", soap(host, port, control[RC], RC, "GetVolume", [("InstanceID", 0), ("Channel", "Master")]))
        out["volume"] = int(v.group(1)) if v else None
    return out
