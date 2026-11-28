#!/usr/bin/env python3
"""Checks style-library/index.json: only licences on the allow list (one for the entry, or one per part), the exact credit line, a maker,
a source link and a reviewer, packs that exist with the sha256 and size listed, each a pack with a pack.json and a LICENCE.txt that carries
every part's licence and credit line, and a preview. A link entry has a name, a maker and an https link and is never hosted."""
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "style-library")
ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
MAX = 25 * 1024 * 1024

# David, 28 November 2026: besides MIT, licences that allow reuse when credit is given. Each id with the address its text lives at; a
# LICENCE.txt must carry the id or the address for every part.
ALLOWED = {
    "MIT": "https://opensource.org/license/mit",
    "Apache-2.0": "https://www.apache.org/licenses/LICENSE-2.0",
    "BSD-2-Clause": "https://opensource.org/license/bsd-2-clause",
    "BSD-3-Clause": "https://opensource.org/license/bsd-3-clause",
    "ISC": "https://opensource.org/license/isc-license-txt",
    "CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "Unlicense": "https://unlicense.org/",
    "CC-BY-3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
    "OFL-1.1": "https://openfontlicense.org/open-font-license-official-text/",
}
# Share-alike and copyleft: a link entry only, until the owner decides. NonCommercial, NoDerivatives and unknown licences are never listed.
LINK_ONLY = {"CC-BY-SA-3.0", "CC-BY-SA-4.0", "GPL-2.0", "GPL-3.0", "AGPL-3.0", "LGPL-2.1", "LGPL-3.0"}
# An unknown or missing licence (David, 28 November 2026: the work may be personal and for personal use): a link entry only, never hosted or
# redistributed from this public repository. Its credit line and its maker are optional.
UNKNOWN = ("Unknown", "", None)
LICENCE_FILES = ("LICENCE.txt", "LICENSE.txt", "LICENCE.md", "LICENSE.md", "LICENSE", "LICENCE")


def parts_of(s):
    """The parts of an entry as a list of (name, licence id, credit line): one for a single licence, or one per part."""
    if s.get("licences") is not None:
        got = s.get("licences")
        if not isinstance(got, list) or not got:
            return None
        return [(str(p.get("part") or "").strip() if isinstance(p, dict) else "", p.get("licence") if isinstance(p, dict) else None,
                 str(p.get("credit") or "").strip() if isinstance(p, dict) else "") for p in got]
    return [("", s.get("licence"), str(s.get("credits") or "").strip())]


def problems(root=ROOT):
    try:
        with open(os.path.join(root, "index.json"), encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        return [f"index.json cannot be read: {e}"]
    out, seen = [], set()
    for s in doc.get("styles") or []:
        sid = str(s.get("id"))
        where = f"{sid}:"
        if not ID.match(sid) or sid in seen:
            out.append(f"{where} the id is not a name of letters, numbers and hyphens, or it is listed twice")
        seen.add(sid)
        link = s.get("kind") == "link"
        parts = parts_of(s)
        if s.get("licence") is not None and s.get("licences") is not None:
            out.append(f"{where} give one licence for the whole entry or a list of parts, not both")
        if parts is None:
            out.append(f"{where} licences must be a list with one item for each part")
            parts = []
        for name, lic, credit in parts:
            label = f"{where} {name + ': ' if name else ''}"
            if lic in UNKNOWN:
                if not link:
                    out.append(f"{label}an unknown licence is link only: it is never hosted in a pack")
                continue
            if lic in ALLOWED or (link and lic in LINK_ONLY):
                pass
            elif lic in LINK_ONLY:
                out.append(f"{label}{lic} is link only, so it cannot be hosted in a pack")
            else:
                out.append(f"{label}the licence {lic!r} is not on the allowed list ({', '.join(ALLOWED)})")
            if not credit:
                out.append(f"{label}the credit line is empty")
            if s.get("licences") is not None and not name:
                out.append(f"{where} each part needs a name")
        unknown = link and all(p[1] in UNKNOWN for p in parts)
        for k in ("name", "maker"):
            if k == "maker" and unknown:
                continue
            if not str(s.get(k) or "").strip():
                out.append(f"{where} {k} is empty")
        src = s.get("link") if link else s.get("source")
        if not str(src or "").startswith("https://"):
            out.append(f"{where} {'link' if link else 'source'} needs an https link to where the style came from")
        if not (isinstance(s.get("reviewed"), dict) and s["reviewed"].get("by") and re.match(r"^\d{4}-\d{2}-\d{2}$", str(s["reviewed"].get("on")))):
            out.append(f"{where} it has not been read: reviewed needs by and on")
        if s.get("kind") == "link":
            if s.get("file") or s.get("sha256") or s.get("size"):
                out.append(f"{where} a link entry is never downloaded: it has no file, size or sha256")
            continue
        if s.get("kind", "pack") != "pack":
            out.append(f"{where} kind is pack or link")
            continue
        path = os.path.join(root, str(s.get("file", "")))
        if not re.match(r"^packs/[a-z0-9][a-z0-9.-]{1,60}\.zip$", str(s.get("file", ""))) or not os.path.isfile(path):
            out.append(f"{where} the zip is not at packs/<name>.zip")
            continue
        data = open(path, "rb").read()
        if len(data) > MAX or len(data) != s.get("size"):
            out.append(f"{where} the size is not the file's size, or it is over 25 MB")
        if hashlib.sha256(data).hexdigest() != s.get("sha256"):
            out.append(f"{where} the sha256 is not the file's")
        try:
            with zipfile.ZipFile(path) as z:
                names = z.namelist()
            lic_name = next((n for n in names if n in LICENCE_FILES), None)
            if "pack.json" not in names or not lic_name:
                out.append(f"{where} the zip needs a pack.json and a LICENCE.txt")
            else:
                with zipfile.ZipFile(path) as z:
                    text = z.read(lic_name).decode("utf-8", "replace")
                for name, lic, credit in parts:
                    label = f"{where} {name + ': ' if name else ''}"
                    if credit and credit not in text:
                        out.append(f"{label}the credit line is not in the pack's LICENCE.txt, word for word")
                    if lic in ALLOWED and lic.lower() not in text.lower() and ALLOWED[lic].lower() not in text.lower():
                        out.append(f"{label}the pack's LICENCE.txt does not carry the {lic} licence (its id or its link)")
            if any(n.startswith("/") or ".." in n.split("/") for n in names):
                out.append(f"{where} the zip has a path outside itself")
        except zipfile.BadZipFile:
            out.append(f"{where} the zip cannot be opened")
        if not os.path.isfile(os.path.join(root, str(s.get("preview", "")))) or not str(s.get("preview", "")).startswith("previews/"):
            out.append(f"{where} the preview is not at previews/<name>.png")
    return out


if __name__ == "__main__":
    found = problems()
    print("\n".join(found) if found else "The style library is fine")
    sys.exit(1 if found else 0)
