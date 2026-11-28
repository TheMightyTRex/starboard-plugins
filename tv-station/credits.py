"""Credits for the music a channel uses (0.20.0, DASH-667): the Music block of LICENCE.txt, the music key of kit.json and the Music credits page.

The credit belongs to the track, not to the pack that suggests it. The pool record holds the exact line; it is copied word for word. A pack
that only suggests a track lists it under "Suggested music (not included)" so a reader knows where the credit would come from. A track that
travels in a pack, or a part of it baked into a short title clip, is listed under "Music" with its change line. A track with no known
licence (the owner's own upload) is never put in an export, and the export says so.
"""
import json

import pool

KIT_MUSIC_MOST = 10  # suggestions in a pack's kit.json
UNKNOWN = "Licence not known. For your own use only."


class CreditError(ValueError):
    pass


def exportable(rec):
    """Why a track may not travel, in a sentence, or "" when it may: it needs an allowed licence and a credit line."""
    if not rec or rec.get("own_use"):
        return f"{(rec or {}).get('title') or 'This track'} is your own upload ({UNKNOWN})"
    if rec.get("licence") not in pool.ALLOWED:
        return f"{rec.get('title') or rec.get('id')}: its licence ({str(rec.get('licence') or 'not known')[:30]}) is not on the allowed list"
    if not str(rec.get("credit") or "").strip():
        return f"{rec.get('title') or rec.get('id')}: it has no credit line"
    return ""


def credit_of(rec, changes=""):
    """A track's credit as lines: its own credit word for word, then the change line when it was cut."""
    lines = str(rec.get("credit") or "").strip().splitlines()
    if changes:
        lines.append(changes)
    return lines


def music_block(entries, suggested=()):
    """The Music part of LICENCE.txt. entries: [{"file", "note", "rec", "changes"}]; suggested: records not in the zip.
    Returns text ending in a new line, or "" when there is nothing to say."""
    out = []
    if entries:
        out += ["Music", "-----"]
        for e in entries:
            rec = e["rec"]
            out.append(f"{e['file']} ({e.get('note') or 'from the music pool'})")
            if rec.get("licence") and rec.get("title"):
                out.append(f"  {rec['title']}, {rec.get('maker') or ''}. Licence: {rec['licence']}.".replace(", . ", ". "))
            out += ["  " + ln for ln in credit_of(rec, e.get("changes", ""))]
            if rec.get("source"):
                out.append(f"  Source: {rec['source']}")
        out.append("")
    if suggested:
        out += ["Suggested music (not included)", "-" * 30,
                "These tracks are not in this pack. If you add one from the music pool, show its credit line:"]
        for rec in suggested:
            out.append(f"{rec.get('title') or rec.get('id')}")
            out += ["  " + ln for ln in credit_of(rec)]
            out.append(f"  Licence: {rec.get('licence')}")
        out.append("")
    return "\n".join(out)


def with_music(licence_text, block):
    """LICENCE.txt with the Music block added, or replaced when an earlier export left one."""
    text = str(licence_text or "").rstrip() + "\n"
    for head in ("\nMusic\n-----\n", "\nSuggested music (not included)\n"):
        i = text.find(head)
        if i >= 0:
            text = text[:i].rstrip() + "\n"
    return text + ("\n" + block.rstrip() + "\n" if block else "")


def suggestion(rec):
    """One suggestion as kit.json keeps it: a reference, never the file."""
    return {"pool": rec["id"], "sha256": rec.get("sha256", ""), "title": rec.get("title", ""), "licence": rec.get("licence", ""),
            "credit": str(rec.get("credit") or "").strip()}


def kit_music(own=None, suggested=(), uses=()):
    """The music key of kit.json (kit 2): the pack's own bed, up to 10 suggestions by reference with their credit text, and the uses
    (which clip, which track, From, To, fit) so a plug-in with the pool can show them again."""
    doc = {}
    if own:
        doc["own"] = own
    if suggested:
        doc["suggested"] = [suggestion(r) for r in list(suggested)[:KIT_MUSIC_MOST]]
    if uses:
        doc["uses"] = [dict(u) for u in uses]
    return doc


def page_rows(used):
    """The Music credits page: [{"title", "maker", "licence", "credit", "changes", "where": [channels], "own_use"}], one row for each
    track, in the order they are first used. used: [{"rec", "where", "changes"}]."""
    rows, seen = [], {}
    for u in used:
        rec = u["rec"]
        key = rec.get("id") or rec.get("title")
        if key in seen:
            row = seen[key]
            for w in u.get("where") or []:
                if w not in row["where"]:
                    row["where"].append(w)
            if u.get("changes") and u["changes"] not in row["changes"]:
                row["changes"].append(u["changes"])
            continue
        row = {"title": rec.get("title") or key, "maker": rec.get("maker") or "", "licence": rec.get("licence") or "",
               "credit": (UNKNOWN if rec.get("own_use") else str(rec.get("credit") or UNKNOWN)).strip(),
               "changes": [u["changes"]] if u.get("changes") else [], "where": list(u.get("where") or []), "source": rec.get("source") or "",
               "own_use": bool(rec.get("own_use"))}
        seen[key] = row
        rows.append(row)
    return rows


def plain_text(rows):
    """The credits page as one text a person can copy: each track's credit lines and its changes."""
    out = []
    for r in rows:
        if r["own_use"]:
            continue
        out += [r["credit"], *r["changes"], ""]
    return "\n".join(out).rstrip() + ("\n" if out else "")


def json_text(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
