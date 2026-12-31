"""Time blocks (DASH-999) and shows (DASH-1000): a day or days, a start and an end on the station's clock, up to five jingles
of their own, a bed of their own and, for a show, rules on the tags of the songs. Pure logic."""
import re

import roots
import shows

MOST_JINGLES = 5
MOST_BLOCKS = 40
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MODES = ("replace", "add")


class BlockError(ValueError):
    pass


def minutes(text, what):
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(text or "").strip())
    if not m:
        raise BlockError(f"{what} is a time such as 20:00")
    return int(m.group(1)) * 60 + int(m.group(2))


def hhmm(n):
    return f"{n // 60:02d}:{n % 60:02d}"


def week_minutes(b):
    """The minutes of the week (Monday 00:00 is 0) a block covers. A block that ends before it starts runs over midnight."""
    s, e = minutes(b["start"], "Start"), minutes(b["end"], "End")
    out = set()
    for d in b["days"]:
        if s < e:
            out.update(d * 1440 + m for m in range(s, e))
        else:
            out.update((d * 1440 + m) % 10080 for m in range(s, 1440 + e))
    return out


def check(raw, existing, own_id=None):
    """A block from a request: {id, name, days, start, end, jingles, jingle_mode, bed, rules}. Raises BlockError in plain words."""
    name = re.sub(r"[\x00-\x1f<>]", "", str(raw.get("name") or "")).strip()[:60]
    if not name:
        raise BlockError("Give the block a name")
    days = sorted({d for d in (raw.get("days") or []) if isinstance(d, int) and 0 <= d <= 6})
    if not days:
        raise BlockError("Choose at least one day")
    b = {"id": own_id or "", "name": name, "days": days, "start": hhmm(minutes(raw.get("start"), "Start")), "end": hhmm(minutes(raw.get("end"), "End"))}
    if b["start"] == b["end"]:
        raise BlockError("The block must end at a different time than it starts")
    jingles = raw.get("jingles") or []
    if not isinstance(jingles, list):
        raise BlockError("Jingles is a list of folders and files")
    for p in jingles:
        try:
            roots.resolve(p)
        except roots.PlaceError as e:
            raise BlockError(str(e)) from None
    n = len(roots.audio_files(jingles))
    if n > MOST_JINGLES:
        raise BlockError(f"A block can have up to {MOST_JINGLES} jingles. The places you chose hold {n}. Choose fewer files, or a folder with {MOST_JINGLES} or fewer")
    b["jingles"] = list(dict.fromkeys(jingles))
    mode = raw.get("jingle_mode", "replace")
    if mode not in MODES:
        raise BlockError("Block jingles replace the station's jingles or play as well as them")
    b["jingle_mode"] = mode
    bed = raw.get("bed") or ""
    if bed:
        try:
            roots.resolve(bed)
        except roots.PlaceError as e:
            raise BlockError(str(e)) from None
    b["bed"] = bed
    try:
        b["rules"] = shows.check(raw.get("rules")) if raw.get("rules") else None
    except shows.RulesError as e:
        raise BlockError(str(e)) from None
    if b["rules"] and not shows.has_rules(b["rules"]):
        b["rules"] = None
    mine = week_minutes(b)
    for o in existing:
        if o["id"] != own_id and mine & week_minutes(o):
            raise BlockError(f"That time overlaps the block {o['name']}. Blocks cannot overlap")
    return b


def block_at(blocks, t, tz_offset=0):
    """The block that covers second t of the station's clock, or None. Start is included, end is not."""
    local = int(t + tz_offset)
    dow, m = (local // 86400 + 3) % 7, local % 86400 // 60  # 1 January 1970 was a Thursday
    week = dow * 1440 + m
    for b in blocks:
        if week in b.get("_cover", ()):
            return b
    return None


def prepare(blocks):
    """Adds the minutes each block covers (for block_at) to copies of the blocks."""
    return [{**b, "_cover": week_minutes(b)} for b in blocks]


def prepare_all(blocks):
    """Blocks as the planner uses them: with the minutes each covers. Their jingle_tracks and bed_tracks were read by the caller."""
    return prepare(blocks)
