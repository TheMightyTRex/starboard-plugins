"""The cache: one SQLite file in the plug-in's own data folder, with a full-text index (FTS5).

Bounded: at most `max_items` audiobooks (the oldest by date go first), no descriptions and no pictures, only the fields the
pages show. Nothing here touches the network.
"""
import json
import os
import re
import sqlite3
import threading
import time

import abbparse as parse

STOPWORDS = frozenset("a an and are as at be by for from in is it of on or the to with".split())
SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
  id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT UNIQUE NOT NULL, title TEXT NOT NULL, author TEXT DEFAULT '', narrator TEXT DEFAULT '',
  series TEXT DEFAULT '', series_no REAL, language TEXT DEFAULT '', categories TEXT DEFAULT '', format TEXT DEFAULT '', bitrate TEXT DEFAULT '',
  abridged TEXT DEFAULT '', size INTEGER DEFAULT 0, posted TEXT DEFAULT '', infohash TEXT DEFAULT '', trackers TEXT DEFAULT '',
  cover TEXT DEFAULT '', url TEXT DEFAULT '', seen INTEGER DEFAULT 0, detail INTEGER DEFAULT 0, sharer TEXT DEFAULT '');
CREATE INDEX IF NOT EXISTS items_posted ON items (posted DESC, id);
CREATE INDEX IF NOT EXISTS items_series ON items (series);
CREATE TABLE IF NOT EXISTS people (item INTEGER NOT NULL, name TEXT NOT NULL, PRIMARY KEY (item, name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS people_name ON people (name);
CREATE TABLE IF NOT EXISTS cats (item INTEGER NOT NULL, name TEXT NOT NULL, PRIMARY KEY (item, name)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS cats_name ON cats (name);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(title, author, narrator, series, categories, tokenize='unicode61 remove_diacritics 2');
"""
RANK = "bm25(search, 10.0, 6.0, 3.0, 6.0, 1.0)"
WORD = re.compile(r"[^\W_]+", re.UNICODE)


def words(q):
    """The search words: every word that is not a stop word (all of them when there is nothing else)."""
    found = [w.lower() for w in WORD.findall(q or "")][:12]
    return [w for w in found if w not in STOPWORDS] or found


def people(author):
    """'A, B & C' as ['A', 'B', 'C']."""
    out = []
    for p in re.split(r"\s*(?:,|&|;|\band\b|\bwith\b)\s*", author or ""):
        p = p.strip(" .")
        if 2 < len(p) <= 80 and p.lower() not in ("various", "various authors", "unknown") and p not in out:
            out.append(p)
    return out[:8]


class Store:
    def __init__(self, path):
        self.path = path
        self._local = threading.local()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self.db().executescript(SCHEMA)
        if "sharer" not in [r["name"] for r in self.db().execute("PRAGMA table_info(items)")]:
            self.db().execute("ALTER TABLE items ADD COLUMN sharer TEXT DEFAULT ''")  # a cache made before 0.2.0

    def db(self):
        c = getattr(self._local, "c", None)
        if c is None:
            c = self._local.c = sqlite3.connect(self.path, timeout=30)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=DELETE")  # not WAL: it needs shared memory, which some file systems lack (disk I/O error on the pool)
            c.execute("PRAGMA synchronous=NORMAL")
            c.execute("PRAGMA cache_size=-2000")  # 2 MB of page cache for each connection
        return c

    # meta -----------------------------------------------------------------------------------------------------
    def get(self, key, default=None):
        r = self.db().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        try:
            return json.loads(r["value"]) if r else default
        except ValueError:
            return default

    def put(self, key, value):
        with self.db() as c:
            c.execute("INSERT INTO meta (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))

    # items ----------------------------------------------------------------------------------------------------
    def known(self, slugs):
        marks = ",".join("?" * len(slugs))
        return {r["slug"] for r in self.db().execute(f"SELECT slug FROM items WHERE slug IN ({marks})", list(slugs))} if slugs else set()

    def upsert(self, site, it, now=None):
        """Adds or updates one listing row (dict from parse.listing) and, when it has them, the details. Returns 'new' or 'same'."""
        now = int(now or time.time())
        db = self.db()
        title, author, series, number = parse.split_title(it.get("title"), it.get("author", ""))
        row = db.execute("SELECT * FROM items WHERE slug=?", (it["slug"],)).fetchone()
        cats = it.get("categories") or (row["categories"].split("|") if row and row["categories"] else [])
        fields = {"title": title or it.get("title") or it["slug"], "author": author, "narrator": it.get("narrator") or (row["narrator"] if row else ""),
                  "series": series, "series_no": number, "language": it.get("language") or (row["language"] if row else ""),
                  "categories": "|".join(cats), "format": it.get("format") or (row["format"] if row else ""),
                  "bitrate": it.get("bitrate") or (row["bitrate"] if row else ""), "abridged": it.get("abridged") or (row["abridged"] if row else ""),
                  "size": it.get("size") or (row["size"] if row else 0), "posted": it.get("posted") or (row["posted"] if row else ""),
                  "cover": it.get("cover") or (row["cover"] if row else ""), "sharer": it.get("sharer") or (row["sharer"] if row else ""), "url": f"{site}/abss/{it['slug']}/"}
        if row and (not author or (row["detail"] and not it.get("author"))):
            fields["author"] = row["author"]  # a listing's guess never replaces the author a details page gave
        if "infohash" in it:
            fields.update(infohash=it["infohash"], trackers=json.dumps(it.get("trackers") or []), detail=now)
        with db:
            if row:
                sets = ", ".join(f"{k}=?" for k in fields)
                db.execute(f"UPDATE items SET {sets} WHERE id=?", [*fields.values(), row["id"]])
                item_id, state = row["id"], "same"
            else:
                fields.update(slug=it["slug"], seen=now)
                cur = db.execute(f"INSERT INTO items ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})", list(fields.values()))
                item_id, state = cur.lastrowid, "new"
            db.execute("DELETE FROM people WHERE item=?", (item_id,))
            db.executemany("INSERT OR IGNORE INTO people (item, name) VALUES (?, ?)", [(item_id, p) for p in people(fields["author"])])
            db.execute("DELETE FROM cats WHERE item=?", (item_id,))
            db.executemany("INSERT OR IGNORE INTO cats (item, name) VALUES (?, ?)", [(item_id, c) for c in cats])
            db.execute("DELETE FROM search WHERE rowid=?", (item_id,))
            db.execute("INSERT INTO search (rowid, title, author, narrator, series, categories) VALUES (?, ?, ?, ?, ?, ?)",
                       (item_id, fields["title"], fields["author"], fields["narrator"], fields["series"], " ".join(cats)))
        return state

    def mark_detail(self, slug, now=None):
        with self.db() as c:
            c.execute("UPDATE items SET detail=? WHERE slug=?", (int(now or time.time()), slug))

    def count(self):
        return self.db().execute("SELECT COUNT(*) FROM items").fetchone()[0]

    def trim(self, keep):
        """Keeps the `keep` newest by date; the rest go. Returns how many went."""
        extra = self.count() - keep
        if extra <= 0:
            return 0
        ids = [r["id"] for r in self.db().execute("SELECT id FROM items ORDER BY posted ASC, id DESC LIMIT ?", (extra,))]
        with self.db() as c:
            for table, col in (("people", "item"), ("cats", "item"), ("search", "rowid"), ("items", "id")):
                c.executemany(f"DELETE FROM {table} WHERE {col}=?", [(i,) for i in ids])
        return len(ids)

    def clear(self):
        with self.db() as c:
            for t in ("items", "people", "cats", "search"):
                c.execute(f"DELETE FROM {t}")
            c.execute("DELETE FROM meta WHERE key IN ('cursor', 'catchup')")
        self.db().execute("VACUUM")

    def all_of(self, names):
        """SQL for 'in every one of these categories' (names matched without regard to capitals): (sql, args). Empty names match nothing."""
        names = [n.lower() for n in names if n]
        if not names:
            return "0", []
        marks = ",".join("?" * len(names))
        return (f"items.id IN (SELECT item FROM cats WHERE lower(name) IN ({marks}) GROUP BY item HAVING COUNT(DISTINCT lower(name)) = {len(names)})", names)

    def without_links(self, limit, names=None, only=False):
        """The newest audiobooks with no details fetched yet: (slug, url). Those in every category of `names` come first;
        with `only`, only those."""
        cond, args = self.all_of(names or [])
        where = f"detail=0{' AND ' + cond if only else ''}"
        return [(r["slug"], r["url"]) for r in self.db().execute(
            f"SELECT slug, url FROM items WHERE {where} ORDER BY CASE WHEN {cond} THEN 1 ELSE 0 END DESC, posted DESC, id ASC LIMIT ?",
            [*args, *args, limit] if only else [*args, limit])]

    def comedy(self, names, limit=24, offset=0):
        """(rows, total) of the audiobooks in every category of `names`, newest first."""
        cond, args = self.all_of(names)
        total = self.db().execute(f"SELECT COUNT(*) FROM items WHERE {cond}", args).fetchone()[0]
        rows = self.db().execute(f"SELECT * FROM items WHERE {cond} ORDER BY posted DESC, id LIMIT ? OFFSET ?", [*args, int(limit), int(offset)]).fetchall()
        return rows, total

    def by_id(self, item_id):
        return self.db().execute("SELECT * FROM items WHERE id=?", (item_id,)).fetchone()

    # reading --------------------------------------------------------------------------------------------------
    def match(self, q):
        """The FTS expression for the words: every one must be there; the last may be the start of a word."""
        ws = words(q)
        if not ws:
            return ""
        parts = [f'"{w}"' for w in ws]
        if len(ws[-1]) >= 3:
            parts[-1] = f'"{ws[-1]}"*'
        return " AND ".join(parts)

    def find(self, q="", author="", series="", category="", order="newest", limit=24, offset=0, series_only=False):
        """(rows, total). With words: best match first. Without: newest first, or by series number inside a series.
        series_only keeps only audiobooks that belong to a series."""
        where, args, join = [], [], ""
        expr = self.match(q) if q else ""
        if q and not expr:
            return [], 0
        if expr:
            join = " JOIN search ON search.rowid = items.id"
            where.append("search MATCH ?")
            args.append(expr)
        if author:
            where.append("items.id IN (SELECT item FROM people WHERE name = ?)")
            args.append(author)
        if series:
            where.append("items.series = ?")
            args.append(series)
        elif series_only:
            where.append("items.series != ''")
        if category:
            where.append("items.id IN (SELECT item FROM cats WHERE name = ?)")
            args.append(category)
        sql_where = (" WHERE " + " AND ".join(where)) if where else ""
        if expr and order != "newest":
            sort = f"{RANK}, items.posted DESC, items.id"
        elif series and not expr:
            sort = "items.series_no IS NULL, items.series_no, items.posted DESC, items.id"
        else:
            sort = "items.posted DESC, items.id"
        total = self.db().execute(f"SELECT COUNT(*) FROM items{join}{sql_where}", args).fetchone()[0]
        rows = self.db().execute(f"SELECT items.* FROM items{join}{sql_where} ORDER BY {sort} LIMIT ? OFFSET ?", [*args, int(limit), int(offset)]).fetchall()
        return rows, total

    def groups(self, kind, limit=60, offset=0, q="", series_only=False):
        """Categories, authors or series with how many audiobooks each has: (rows of (name, count), total).
        series_only counts only audiobooks that belong to a series."""
        mine = " WHERE item IN (SELECT id FROM items WHERE series != '')" if series_only else ""
        if kind == "categories":
            base, name = f"SELECT name, COUNT(*) AS n FROM cats{mine}", "name"
        elif kind == "authors":
            base, name = f"SELECT name, COUNT(*) AS n FROM people{mine}", "name"
        else:
            base, name = "SELECT series AS name, COUNT(*) AS n FROM items WHERE series != ''", "series"
        cond = ""
        args = []
        if q:
            cond = (" AND " if "WHERE" in base else " WHERE ") + f"{name} LIKE ? ESCAPE '\\'"
            args.append("%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
        grouped = f"{base}{cond} GROUP BY {name}"
        total = self.db().execute(f"SELECT COUNT(*) FROM ({grouped})", args).fetchone()[0]
        rows = self.db().execute(f"{grouped} ORDER BY n DESC, {name} COLLATE NOCASE LIMIT ? OFFSET ?", [*args, int(limit), int(offset)]).fetchall()
        return [(r["name"], r["n"]) for r in rows], total

    def size_on_disk(self):
        try:
            return sum(os.path.getsize(self.path + s) for s in ("", "-wal", "-shm") if os.path.exists(self.path + s))
        except OSError:
            return 0
