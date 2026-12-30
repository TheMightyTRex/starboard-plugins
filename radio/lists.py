"""Station lists other players read: M3U and PLS to download and to import, and the small part of Subsonic's API that
holds internet radio stations, so a Subsonic phone app plays your stations.

Every list carries addresses of this plug-in (/stream/<id>), never the station's own, so each works from an https:// page,
on a phone and on a Chromecast, and a list shared with another app reveals no station's address.
"""
import re
import urllib.parse
from xml.sax.saxutils import escape, quoteattr

import stations

SUBSONIC_VERSION = "1.16.1"
MOST_IMPORT = 500


def _line(text):
    return " ".join(str(text).replace("\r", " ").replace("\n", " ").split())


def to_m3u(mine, url_of):
    out = ["#EXTM3U"]
    for s in mine:
        attrs = f' tvg-logo="{_line(s["logo"]).replace(chr(34), "")}"' if s.get("logo") else ""
        if s.get("group"):
            attrs += f' group-title="{_line(s["group"]).replace(chr(34), "")}"'
        out.append(f"#EXTINF:-1{attrs},{_line(s['name'])}")
        out.append(url_of(s["id"]))
    return "\n".join(out) + "\n"


def to_livetv(mine, url_of):
    """The channel list Jellyfin's Live TV reads from an M3U tuner: each station a radio channel, in the owner's order."""
    out = ["#EXTM3U"]
    for s in mine:
        q = lambda v: _line(v).replace('"', "")  # noqa: E731
        logo = f' tvg-logo="{q(s["logo"])}"' if s.get("logo") else ""
        group = f' group-title="{q(s["group"])}"' if s.get("group") else ""
        out.append(f'#EXTINF:-1 tvg-id="radio-{s["id"]}" tvg-name="{q(s["name"])}" radio="true"{logo}{group},{_line(s["name"])}')
        out.append(url_of(s["id"]))
    return "\n".join(out) + "\n"


def to_pls(mine, url_of):
    out = ["[playlist]"]
    for i, s in enumerate(mine, 1):
        out += [f"File{i}={url_of(s['id'])}", f"Title{i}={_line(s['name'])}", f"Length{i}=-1"]
    return "\n".join(out + [f"NumberOfEntries={len(mine)}", "Version=2"]) + "\n"


def parse(text):
    """Stations from an M3U or PLS file: a list of (address, name, group, logo). Only http and https addresses are kept."""
    text = str(text)[:2_000_000]
    out, pending = [], None
    files, titles = {}, {}
    for raw in text.splitlines():
        line = raw.strip()
        if line.lower().startswith("#extinf"):
            g, lg = re.search(r'group-title="([^"]*)"', line), re.search(r'tvg-logo="([^"]*)"', line)
            pending = (line.rpartition(",")[2].strip(), g.group(1) if g else "", lg.group(1) if lg else "")
        elif m := re.match(r"(?i)file(\d+)=(.*)", line):
            files[int(m.group(1))] = m.group(2).strip()
        elif m := re.match(r"(?i)title(\d+)=(.*)", line):
            titles[int(m.group(1))] = m.group(2).strip()
        elif re.match(r"(?i)https?://", line):
            out.append((line, *(pending or ("", "", ""))))
            pending = None
    for n in sorted(files):
        out.append((files[n], titles.get(n, ""), "", ""))
    return [o for o in out if re.match(r"(?i)https?://", o[0])][:MOST_IMPORT]


def import_into(mine, text):
    """(new list, how many were added, how many were skipped)."""
    added = skipped = 0
    for url, name, group, logo in parse(text):
        try:
            mine = stations.add(mine, stations.make(url, name, group, logo))
            added += 1
        except stations.StationError:
            skipped += 1
    return mine, added, skipped


# Subsonic ---------------------------------------------------------------------------------------------------------
def subsonic(kind, mine, url_of, fmt="xml"):
    """(content type, body) for a Subsonic call. kind: ping, license or radio. No password is asked for: the plug-in is on
    the home network, like the other lists."""
    if fmt == "json":
        import json
        body = {"status": "ok", "version": SUBSONIC_VERSION, "type": "starboard-radio", "serverVersion": "0.2.0", "openSubsonic": True}
        if kind == "license":
            body["license"] = {"valid": True}
        if kind == "radio":
            body["internetRadioStations"] = {"internetRadioStation": [
                {"id": s["id"], "name": s["name"], "streamUrl": url_of(s["id"])} for s in mine]}
        return "application/json", json.dumps({"subsonic-response": body})
    head = (f'<?xml version="1.0" encoding="UTF-8"?>\n<subsonic-response xmlns="http://subsonic.org/restapi" status="ok" '
            f'version="{SUBSONIC_VERSION}" type="starboard-radio" serverVersion="0.2.0" openSubsonic="true"')
    if kind == "license":
        return "text/xml", head + '><license valid="true"/></subsonic-response>'
    if kind == "radio":
        rows = "".join(f"<internetRadioStation id={quoteattr(s['id'])} name={quoteattr(s['name'])} streamUrl={quoteattr(url_of(s['id']))}/>"
                       for s in mine)
        return "text/xml", head + f"><internetRadioStations>{rows}</internetRadioStations></subsonic-response>"
    return "text/xml", head + "/>"


def error_xml(code, words):
    return "text/xml", (f'<?xml version="1.0" encoding="UTF-8"?>\n<subsonic-response xmlns="http://subsonic.org/restapi" status="failed" '
                        f'version="{SUBSONIC_VERSION}"><error code="{code}" message={quoteattr(words)}/></subsonic-response>')
