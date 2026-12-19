"""What a channel shows, read from Jellyfin: series, films, collections, playlists, genres and decades, and the clips
for its breaks. Asked only when a channel changes and once a night, never while anyone watches."""
import re
import time
import urllib.parse

import three_d
import tv_words

MAX_ENTRIES = 5000  # the most programmes in one channel's line-up
PAGE = 200
FIELDS = "Overview,PremiereDate,Genres,MediaStreams,ProductionYear,ParentBackdropItemId,Path,Video3DFormat"  # 0.5.5: 3D
VIDEO_TYPES = "Movie,Episode"
KINDS = {"series": "Series", "film": "Film", "collection": "Collection", "playlist": "Playlist", "genre": "Genre",
         "decade": "Decade", "person": "Actor or director", "studio": "Studio or network"}
ID = re.compile(r"^[0-9a-fA-F-]{32,36}$")


def _q(**params):
    return urllib.parse.urlencode({k: v for k, v in params.items() if v not in (None, "")})


def _pages(jf, path, **params):
    """Every item of a Jellyfin list, a page at a time, so no answer is over a few hundred kilobytes."""
    start = 0
    while True:
        got = jf(f"{path}?{_q(StartIndex=start, Limit=PAGE, **params)}") or {}
        items = got.get("Items") or []
        yield from items
        start += len(items)
        if not items or start >= int(got.get("TotalRecordCount") or 0) or start >= MAX_ENTRIES:
            return


def entry(item):
    """One programme in a line-up, from a Jellyfin item. None for an item with no length (nothing to play)."""
    ticks = item.get("RunTimeTicks") or 0
    if ticks <= 0 or item.get("IsFolder"):
        return None
    audio = [s for s in item.get("MediaStreams") or [] if s.get("Type") == "Audio"]
    # The sound track as FFmpeg numbers it inside the file (0.5.4, owner, 19 November 2026: Late ink showed only the
    # fallback slate). Jellyfin's Index counts external files too (an .srt beside the video is often 0), so it is not
    # the file's own stream number; the default track's place among the file's own sound tracks is, as 0:a:N.
    inside = sorted((s for s in audio if not s.get("IsExternal")), key=lambda s: s.get("Index") or 0)
    default = next((s for s in inside if s.get("IsDefault")), inside[0] if inside else None)
    # Each of those tracks' languages (0.6.0), kept only when there is a choice, so the station's language can pick
    # its track as the programme plays (sound_for), and a change of language needs no new read of the line-up.
    langs = [str(s.get("Language") or "").strip().lower() for s in inside] if len(inside) > 1 else []
    episode = item.get("Type") == "Episode"
    out = {"id": item["Id"], "dur": round(ticks / 1e7, 2), "kind": "Episode" if episode else "Movie",
           "title": (item.get("SeriesName") if episode else item.get("Name")) or item.get("Name") or "Programme",
           "group": item.get("SeriesId") if episode else item["Id"],
           "plot": (item.get("Overview") or "")[:400], "year": item.get("ProductionYear"),
           "premiere": (item.get("PremiereDate") or "")[:10], "genres": (item.get("Genres") or [])[:3],
           "art": item["Id"], "backdrop": item.get("ParentBackdropItemId") or item.get("SeriesId") or item["Id"],
           "audio_n": inside.index(default) if default else None, "has_audio": bool(inside),
           "three_d": three_d.said(item)}  # 0.5.5: why Jellyfin or the file name says it is 3D, or ""
    if any(langs):
        out["audio_langs"] = langs
    hdr = hdr_transfer(item.get("MediaStreams") or [])
    if hdr:  # 1.0.1: tone mapped to normal colour where the channel converts (stream.TONE_MAP)
        out["hdr"] = hdr
    subs = subtitle_tracks(item.get("MediaStreams") or [])
    if subs:  # 1.0.1: for the channel's subtitle rules (playback.py)
        out["subs"] = subs
    if described_tracks(inside):  # 0.7.0: kept only when the file has one, for audio description on promos
        out["audio_ad"] = described_tracks(inside)
    if episode:
        out.update({"ep": item.get("Name") or "", "s": item.get("ParentIndexNumber"), "e": item.get("IndexNumber")})
    return out


# A sound track that is audio description, by its name, as the Audio description plug-ins read it (their rules.json,
# described_track): "English (Audio Description)", "AD", "Descriptive audio", "DVS". A commentary never counts.
TRACK_AD = re.compile(r"(?i)(?:\baudio[ ._-]?descri(?:ption|bed)\b|\bdescriptive[ ._-]?(?:audio|video)\b|\bdescribed\b|\bDVS\b|(?:^|[\s\[(._-])AD(?:$|[\s\])._-]))")
COMMENTARY = re.compile(r"(?i)comment(?:ary)?")


HDR_TRANSFERS = ("smpte2084", "arib-std-b67")  # PQ (HDR10, HDR10+, Dolby Vision with an HDR10 base) and HLG


def hdr_transfer(streams):
    """The colour transfer of a programme's picture when it is HDR (1.0.1, DASH-846): smpte2084 or arib-std-b67, else ""."""
    video = next((s for s in streams if s.get("Type") == "Video"), None) or {}
    t = str(video.get("ColorTransfer") or "").lower()
    return t if t in HDR_TRANSFERS else ""


def subtitle_tracks(streams):
    """A programme's subtitle tracks (1.0.1, DASH-842): Jellyfin's Index (which its subtitle address wants), the track's place
    among the file's own subtitle tracks as FFmpeg numbers them (0:s:N, None for a file beside the video), its language,
    forced, default, and whether it is text (picture subtitles can only be drawn from inside the file). At most 20."""
    subs = [s for s in streams if s.get("Type") == "Subtitle"]
    inside = sorted((s for s in subs if not s.get("IsExternal")), key=lambda s: s.get("Index") or 0)
    out = []
    for s in subs[:20]:
        if not isinstance(s.get("Index"), int):
            continue
        out.append({"i": s["Index"], "n": inside.index(s) if s in inside else None, "lang": str(s.get("Language") or "").strip().lower(),
                    "forced": bool(s.get("IsForced")), "default": bool(s.get("IsDefault")), "text": bool(s.get("IsTextSubtitleStream"))})
    return out


def described_tracks(streams):
    """Which of the file's own sound tracks are audio description: their places among them (0:a:N)."""
    out = []
    for n, s in enumerate(streams):
        words = " ".join(str(s.get(k) or "") for k in ("Title", "DisplayTitle", "Comment"))
        if TRACK_AD.search(words) and not COMMENTARY.search(words):
            out.append(n)
    return out


def sound_for(e, lang="en", described=False):
    """Which of the file's own sound tracks to play (0:a:N): the first in the station's language (0.6.0, owner,
    21 November 2026), else the default track (audio_n, 0.5.4), else None. Jellyfin gives languages as ISO 639-2,
    such as fre or fra, ger or deu (tv_words.SOUND_CODES).

    described (0.7.0, audio description on promos): a described track first, in the station's language when one is,
    else any described track; a programme with none plays as before."""
    codes = tv_words.sound_codes(lang)
    if described and e.get("audio_ad"):
        langs = e.get("audio_langs") or []
        return next((n for n in e["audio_ad"] if n < len(langs) and langs[n] in codes), e["audio_ad"][0])
    for n, code in enumerate(e.get("audio_langs") or []):
        if code in codes:
            return n
    return e.get("audio_n")


def _episodes(jf, series_id, fields=FIELDS):
    items = _pages(jf, "/Items", ParentId=series_id, IncludeItemTypes="Episode", Recursive="true", IsMissing="false",
                   SortBy="ParentIndexNumber,IndexNumber,SortName", Fields=fields)
    return (i for i in items if (i.get("ParentIndexNumber") or 0) != 0)  # specials (series 0) are left out


def _expand(jf, items, fields=FIELDS):
    """Films as they are, series as their episodes in aired order. A page at a time, so only a page is held at once."""
    for i in items:
        if i.get("Type") == "Series":
            yield from _episodes(jf, i["Id"], fields)
        elif i.get("Type") in ("Movie", "Episode", "Video", "MusicVideo"):
            yield i


def source_items(jf, source, fields=FIELDS):
    kind, value = source.get("kind"), source.get("id") or source.get("value")
    if kind == "series":
        return _episodes(jf, value, fields)
    if kind == "film":
        got = jf(f"/Items?{_q(Ids=value, Fields=fields)}") or {}
        return got.get("Items") or []
    if kind == "collection":
        return _expand(jf, _pages(jf, "/Items", ParentId=value, Fields=fields, SortBy="ProductionYear,SortName"), fields)
    if kind == "playlist":
        return _expand(jf, _pages(jf, f"/Playlists/{value}/Items", Fields=fields), fields)
    if kind == "genre":
        return _expand(jf, _pages(jf, "/Items", Genres=value, IncludeItemTypes="Movie,Series", Recursive="true",
                                  SortBy="SortName", Fields=fields), fields)
    if kind == "decade":
        start = int(value)
        years = ",".join(str(y) for y in range(start, start + 10))
        return _expand(jf, _pages(jf, "/Items", Years=years, IncludeItemTypes="Movie,Series", Recursive="true",
                                  SortBy="ProductionYear,SortName", Fields=fields), fields)
    if kind == "person":  # an actor or director (Make a channel for me, DASH-843): Jellyfin's own filter by person id
        return _expand(jf, _pages(jf, "/Items", PersonIds=value, IncludeItemTypes="Movie,Series", Recursive="true",
                                  SortBy="ProductionYear,SortName", Fields=fields), fields)
    if kind == "studio":  # a studio or television network (DASH-843): Jellyfin's own filter by studio id
        return _expand(jf, _pages(jf, "/Items", StudioIds=value, IncludeItemTypes="Movie,Series", Recursive="true",
                                  SortBy="SortName", Fields=fields), fields)
    if kind == "library":  # rules with nothing ticked (DASH-844): the whole library, films and episodes, in one paged list
        return _pages(jf, "/Items", IncludeItemTypes="Movie,Episode", Recursive="true", IsMissing="false",
                      SortBy="SeriesSortName,ParentIndexNumber,IndexNumber,SortName", Fields=fields)
    return []


def lineup(jf, sources, rules=None, match="all", now=None):
    """The channel's programmes, in the order its sources give them, each once. A playlist keeps its own order, so
    each of its items is a group of its own.

    rules (DASH-844): only the programmes that match them (every rule, or any with match "any"). The fields they need are
    read with the line-up, once, and only what the line-up always had is kept. With rules and nothing ticked, the rules run
    over the whole library (its first MAX_ENTRIES films and episodes)."""
    rules = [r for r in rules or [] if r.get("field") in RULE_FIELDS]
    fields = FIELDS + "".join("," + f for f in sorted({x for r in rules for x in RULE_FIELDS[r["field"]]["needs"]}))
    if rules and not sources:
        sources = [{"kind": "library"}]
    today = (time.time() if now is None else now) / 86400
    series = _Series(jf, rules)
    out, seen = [], set()
    for src in sources:
        for item in source_items(jf, src, fields):
            if rules and item.get("Id") not in seen and not keep(rules, match, facts(item, series(item)), today):
                continue
            e = entry(item)
            if not e or e["id"] in seen:
                continue
            if src.get("kind") == "playlist":
                e["group"] = e["id"]
            seen.add(e["id"])
            out.append(e)
            if len(out) >= MAX_ENTRIES:
                return out
    return out


# Rules for what a channel shows (DASH-844, issue 341) ----------------------------------------------------------------------
# Each rule is {"field", "op", "value"} over a field Jellyfin keeps for every film and episode. "needs": the fields to ask for
# with the line-up. An episode takes its series' rating, studios (its network), cast and tags where it has none of its own.
RULE_FIELDS = {
    "kind": {"label": "Kind", "ops": {"is": "is"}, "value": "choice", "choices": {"film": "Film", "episode": "Episode"}, "needs": ()},
    "rating": {"label": "Content rating", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "Such as PG or 12A. Separate several with commas.",
               "needs": ("OfficialRating",)},
    "added": {"label": "Added to the library", "ops": {"within": "in the last", "before": "more than"}, "value": "number", "unit": "days",
              "min": 1, "max": 3650, "needs": ("DateCreated",)},
    "runtime": {"label": "Running time", "ops": {"under": "under", "over": "at least"}, "value": "number", "unit": "minutes", "min": 1, "max": 600,
                "needs": ()},
    "studio": {"label": "Studio", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "Such as Pixar. Separate several with commas.",
               "needs": ("Studios",)},
    "network": {"label": "Network", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "A series' network, such as BBC One.",
                "needs": ("Studios",)},
    "actor": {"label": "Actor", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "Their name as Jellyfin has it.", "needs": ("People",)},
    "director": {"label": "Director", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "Their name as Jellyfin has it.",
                 "needs": ("People",)},
    "tag": {"label": "Tag", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "A tag from Jellyfin, such as Christmas.", "needs": ("Tags",)},
    "language": {"label": "Sound language", "ops": {"is": "is", "is_not": "is not"}, "value": "text", "hint": "A language code, such as en, fr or jpn.",
                 "needs": ()},
    "resolution": {"label": "Picture size", "ops": {"at_least": "at least", "under": "under"}, "value": "choice",
                   "choices": {"480": "480p", "720": "720p", "1080": "1080p", "2160": "4K (2160p)"}, "needs": ()},
}
MOST_RULES = 12
_SERIES_FIELDS = ("OfficialRating", "Studios", "People", "Tags")


def check_rule(raw):
    """A rule as it is kept, or ValueError in words."""
    raw = raw if isinstance(raw, dict) else {}
    field, op, value = str(raw.get("field") or ""), str(raw.get("op") or ""), str(raw.get("value") if raw.get("value") is not None else "").strip()
    spec = RULE_FIELDS.get(field)
    if not spec:
        raise ValueError("Choose what the rule is about")
    if op not in spec["ops"]:
        raise ValueError("Choose how the rule compares")
    if spec["value"] == "choice":
        if value not in spec["choices"]:
            raise ValueError("Choose one of the choices")
    elif spec["value"] == "number":
        if not value.isdigit() or not spec["min"] <= int(value) <= spec["max"]:
            raise ValueError(f"Enter a whole number of {spec['unit']} from {spec['min']} to {spec['max']}")
        value = str(int(value))
    else:
        value = ", ".join(v.strip() for v in value.split(",") if v.strip())[:120]
        if not value:
            raise ValueError(f"Enter the {spec['label'].lower()}")
    return {"field": field, "op": op, "value": value}


def rule_words(r):
    """A rule in words: "Content rating is PG or 12A", "Running time under 30 minutes"."""
    spec = RULE_FIELDS.get(r.get("field")) or {}
    if not spec:
        return "A rule this version does not know"
    v = r.get("value", "")
    if spec["value"] == "choice":
        v = spec["choices"].get(v, v)
    elif spec["value"] == "number":
        v = f"{v} {spec['unit']}" + (" ago" if r.get("op") == "before" else "")
    else:
        parts = [p.strip() for p in str(v).split(",") if p.strip()]
        v = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + f" or {parts[-1]}"
    return f"{spec['label']} {spec['ops'].get(r.get('op'), '')} {v}"


def _res(stream):
    w, h = int(stream.get("Width") or 0), int(stream.get("Height") or 0)
    return 2160 if w >= 3200 or h >= 2000 else 1080 if w >= 1800 or h >= 1000 else 720 if w >= 1200 or h >= 700 else 480 if w or h else 0


def _names(items, types=None):
    return {str(p.get("Name") or "").strip().lower() for p in items or [] if p.get("Name") and (types is None or p.get("Type") in types)}


def facts(item, series=None):
    """What the rules compare, for one film or episode (and its series), read from the line-up's own answer."""
    s = series or {}
    episode = item.get("Type") == "Episode"
    video = next((m for m in item.get("MediaStreams") or [] if m.get("Type") == "Video"), {})
    people = (item.get("People") or []) + (s.get("People") or [])
    own = _names(item.get("Studios"))
    try:
        added = time.mktime(time.strptime(str(item.get("DateCreated") or "")[:10], "%Y-%m-%d")) / 86400
    except ValueError:
        added = None
    return {"kind": "episode" if episode else "film", "rating": {str(item.get("OfficialRating") or s.get("OfficialRating") or "").strip().lower()} - {""},
            "added": added, "runtime": (item.get("RunTimeTicks") or 0) / 6e8, "studio": own or _names(s.get("Studios")),
            "network": (_names(s.get("Studios")) or own or ({str(item.get("SeriesStudio")).lower()} if item.get("SeriesStudio") else set())) if episode else set(),
            "actor": _names(people, ("Actor", "GuestStar")), "director": _names(people, ("Director",)),
            "tag": {str(t).strip().lower() for t in (item.get("Tags") or []) + (s.get("Tags") or [])},
            "language": {str(m.get("Language") or "").strip().lower() for m in item.get("MediaStreams") or [] if m.get("Type") == "Audio"} - {""},
            "resolution": _res(video)}


def _codes(v):
    v = v.strip().lower()
    for codes in tv_words.SOUND_CODES.values():
        if v in codes:
            return codes
    return {v}


def matches(r, f, today):
    """Whether one film or episode (its facts) matches one rule. `today` is the day number (days since 1970) the line-up is read."""
    field, op, v = r["field"], r["op"], r["value"]
    if field == "kind":
        return f["kind"] == v
    if field == "added":
        if f["added"] is None:
            return False
        return (today - f["added"] <= int(v)) if op == "within" else (today - f["added"] > int(v))
    if field == "runtime":
        return f["runtime"] < int(v) if op == "under" else f["runtime"] >= int(v)
    if field == "resolution":
        return bool(f["resolution"]) and (f["resolution"] >= int(v) if op == "at_least" else f["resolution"] < int(v))
    wanted = set()
    for part in str(v).split(","):
        if part.strip():
            wanted |= _codes(part) if field == "language" else {part.strip().lower()}
    hit = bool(wanted & f[field])
    return hit if op == "is" else not hit


def keep(rules, match, f, today):
    got = (matches(r, f, today) for r in rules)
    return any(got) if match == "any" else all(got)


class _Series:
    """Each series' own rating, studios, cast and tags, asked for once for each series, only when a rule needs them."""

    def __init__(self, jf, rules):
        needs = {x for r in rules for x in RULE_FIELDS[r["field"]]["needs"]} & set(_SERIES_FIELDS)
        self.jf, self.fields, self.got = jf, ",".join(sorted(needs)), {}

    def __call__(self, item):
        sid = item.get("SeriesId") if item.get("Type") == "Episode" else None
        if not sid or not self.fields:
            return None
        if sid not in self.got:
            got = self.jf(f"/Items?{_q(Ids=sid, Fields=self.fields)}") or {}
            self.got[sid] = next(iter(got.get("Items") or []), {})
        return self.got[sid]


def search(jf, kind, words):
    """Up to 8 matches for what the owner entered: [(id or value, words people read)]."""
    words = (words or "").strip()
    if not words:
        return []
    if kind == "decade":
        m = re.match(r"^(\d{2,4})s?$", words.replace("'", ""))
        if not m:
            return []
        y = int(m.group(1))
        y = y + 1900 if y < 100 else y
        y -= y % 10
        return [(str(y), f"The {y}s")]
    if kind == "decade":
        # Every decade the library has, from Jellyfin's list of years (one small answer), newest first.
        got = jf(f"/Years?{_q(IncludeItemTypes='Movie,Series', Recursive='true', SortBy='SortName')}") or {}
        decades = sorted({int(y["Name"]) // 10 * 10 for y in got.get("Items") or [] if str(y.get("Name") or "").isdigit()}, reverse=True)
        rows = [(str(d), f"The {d}s", "Decade") for d in decades if not words or words.lower() in f"the {d}s"]
        return rows[start:start + limit], len(rows)
    if kind == "genre":
        got = jf(f"/Genres?{_q(SearchTerm=words, Limit=8)}") or {}
        return [(g["Name"], g["Name"]) for g in got.get("Items") or []]
    types = {"series": "Series", "film": "Movie", "collection": "BoxSet", "playlist": "Playlist", "clips": "BoxSet,Folder,CollectionFolder"}[kind]
    got = jf(f"/Items?{_q(SearchTerm=words, IncludeItemTypes=types, Recursive='true', Limit=8, Fields='ProductionYear')}") or {}
    out = []
    for i in got.get("Items") or []:
        year = f" ({i['ProductionYear']})" if i.get("ProductionYear") and f"({i['ProductionYear']})" not in (i.get("Name") or "") else ""
        out.append((i["Id"], f"{i.get('Name') or 'Untitled'}{year}"))
    return out


BROWSE_TYPES = {"series": "Series", "film": "Movie", "collection": "BoxSet", "playlist": "Playlist"}


def browse(jf, kind, words="", start=0, limit=100):
    """A page of the library for Choose from your library (0.2.0): ([(id or name, title, detail)], how many in all).
    Every series, film, collection, playlist, genre or decade, by name, a page at a time; only those matching the
    words when there are any."""
    words = (words or "").strip()[:80]
    start = max(0, int(start or 0))
    if kind == "decade":
        # Every decade the library has, from Jellyfin's list of years (one small answer), newest first.
        got = jf(f"/Years?{_q(IncludeItemTypes='Movie,Series', Recursive='true', SortBy='SortName')}") or {}
        decades = sorted({int(y["Name"]) // 10 * 10 for y in got.get("Items") or [] if str(y.get("Name") or "").isdigit()}, reverse=True)
        rows = [(str(d), f"The {d}s", "Decade") for d in decades if not words or words.lower() in f"the {d}s"]
        return rows[start:start + limit], len(rows)
    if kind == "genre":
        got = jf(f"/Genres?{_q(SearchTerm=words, StartIndex=start, Limit=limit, SortBy='SortName', IncludeItemTypes='Movie,Series', Recursive='true')}") or {}
        return [(g["Name"], g["Name"], "Genre") for g in got.get("Items") or [] if g.get("Name")], int(got.get("TotalRecordCount") or 0)
    t = BROWSE_TYPES.get(kind, "Series")
    got = jf(f"/Items?{_q(SearchTerm=words, IncludeItemTypes=t, Recursive='true', SortBy='SortName', StartIndex=start, Limit=limit, Fields='ProductionYear,ChildCount')}") or {}
    out = []
    for i in got.get("Items") or []:
        year = i.get("ProductionYear")
        detail = KINDS.get(kind, "Series") + (f", {year}" if year else "")
        if kind in ("collection", "playlist") and i.get("ChildCount"):
            detail += f", {i['ChildCount']} items"
        out.append((i["Id"], i.get("Name") or "Untitled", detail))
    return out, int(got.get("TotalRecordCount") or 0)


def genre_counts(jf, limit=200):
    """The genres with how many films and series each has (Set up a network, Fill it for me, DASH-854): [(name, count)]."""
    got = jf(f"/Genres?{_q(IncludeItemTypes='Movie,Series', Recursive='true', Fields='ItemCounts', SortBy='SortName', Limit=limit)}") or {}
    return [(g["Name"], int(g.get("MovieCount") or 0) + int(g.get("SeriesCount") or 0)) for g in got.get("Items") or [] if g.get("Name")]


def people(jf, words="", limit=30):
    """Actors and directors for Make a channel for me (DASH-843), by Jellyfin's own search: [(id, name, detail)]."""
    words = (words or "").strip()[:80]
    if not words:
        return []
    got = jf(f"/Persons?{_q(SearchTerm=words, PersonTypes='Actor,Director', Limit=limit)}") or {}
    return [(i["Id"], i.get("Name") or "Someone", "Actor or director") for i in got.get("Items") or [] if i.get("Id")]


def studios(jf, words="", limit=60):
    """Television networks and studios for Make a channel for me (DASH-843), those with series first: [(id, name, detail)]."""
    words = (words or "").strip()[:80]
    got = jf(f"/Studios?{_q(SearchTerm=words, IncludeItemTypes='Series', Recursive='true', SortBy='SortName', Limit=limit)}") or {}
    return [(i["Id"], i.get("Name") or "Network", "Network") for i in got.get("Items") or [] if i.get("Id")]


def names(jf, ids):
    """The names of Jellyfin items by id, with their year: {id: "Name (1999)"}."""
    out = {}
    for k in range(0, len(ids), 50):
        got = jf(f"/Items?{_q(Ids=','.join(ids[k:k + 50]), Fields='ProductionYear')}") or {}
        for i in got.get("Items") or []:
            year = f" ({i['ProductionYear']})" if i.get("ProductionYear") and f"({i['ProductionYear']})" not in (i.get("Name") or "") else ""
            out[i["Id"]] = f"{i.get('Name') or 'Untitled'}{year}"
    return out


def best(matches, words):
    """The match whose name is the words entered, else the first."""
    w = (words or "").strip().lower()
    for m in matches:
        if m[1].lower() == w or re.sub(r" \(\d{4}\)$", "", m[1]).lower() == w:
            return m
    return matches[0] if matches else None


def trailers(jf, entries, most=60):
    """Jellyfin's own trailers (local trailers) of the films in a line-up, as clips for breaks."""
    out = []
    for e in [e for e in entries if e.get("kind") == "Movie"][:most]:
        try:
            got = jf(f"/Items/{e['id']}/LocalTrailers") or []
        except Exception:  # noqa: BLE001 - a film with no trailers, or an older Jellyfin
            continue
        for t in got[:1]:
            ticks = t.get("RunTimeTicks") or 0
            if 0 < ticks / 1e7 <= 600:
                out.append({"id": f"tr-{t['Id']}", "src": f"jf:{t['Id']}", "dur": round(ticks / 1e7, 2),
                            "title": f"Trailer: {e['title']}", "role": "trailer", "has_audio": True, "audio": None})
    return out
