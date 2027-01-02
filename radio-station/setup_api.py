"""The setup results Starboard shares between plug-ins (plug-in API 1.42): what this plug-in may read and change of Radio's.

Starboard's helper `sbplugin.starboard()` only reads, and every plug-in carries an identical copy of it, so the two small POST calls
are here: POST /api/v1/plugin/setup/read and /write with the plug-in's own key, through the socket when Starboard gives one."""
import json
import os
import urllib.error
import urllib.parse

import sbplugin


def call(path, body, timeout=15):
    data = json.dumps(body).encode()
    url = urllib.parse.urljoin(sbplugin.API, path.lstrip("/"))
    headers = {"Authorization": f"Bearer {sbplugin._key()}", "Content-Type": "application/json"}  # noqa: SLF001
    if not (sbplugin.API_SOCKET and os.path.exists(sbplugin.API_SOCKET)):
        return sbplugin.fetch(url, headers, data=body, method="POST", timeout=timeout)
    u = urllib.parse.urlsplit(url)
    c = sbplugin._SocketConnection(sbplugin.API_SOCKET, timeout)  # noqa: SLF001
    try:
        c.request("POST", u.path, body=data, headers={"User-Agent": sbplugin.AGENT, "Accept": "application/json", **headers})
        r = c.getresponse()
        out = r.read(sbplugin.MAX)
        if r.status >= 400:
            raise urllib.error.HTTPError(url, r.status, r.reason, r.headers, None)
    finally:
        c.close()
    return json.loads(out or b"null")


def radio_accepts_home_stations():
    """True, False, or None when Starboard would not say."""
    got = call("/plugin/setup/read", {})
    v = (got.get("shared") or {}).get("radio.lan_stations")
    return None if v is None else bool(v)


def turn_on_home_stations():
    call("/plugin/setup/write", {"owner": "radio", "name": "lan_stations", "value": "yes"})
