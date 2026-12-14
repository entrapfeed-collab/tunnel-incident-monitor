"""SQLite storage: every article seen (kept or rejected), grouped incidents, translation cache."""
import json
import os
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
  url TEXT PRIMARY KEY, title TEXT, title_en TEXT, summary TEXT, published TEXT, first_seen TEXT,
  source_name TEXT, source_domain TEXT, lang TEXT, feed TEXT, edition_country TEXT,
  relevant INTEGER, reason TEXT, score INTEGER, types TEXT, tunnel TEXT, country TEXT,
  country_evidence TEXT, dead INTEGER, hurt INTEGER, anchors TEXT, incident_id INTEGER
);
CREATE INDEX IF NOT EXISTS ix_articles_incident ON articles(incident_id);
CREATE INDEX IF NOT EXISTS ix_articles_title ON articles(title);
CREATE TABLE IF NOT EXISTS incidents (
  id INTEGER PRIMARY KEY AUTOINCREMENT, first_published TEXT, last_published TEXT, country TEXT,
  tunnel TEXT, types TEXT, dead INTEGER, hurt INTEGER, headline TEXT, headline_en TEXT,
  n_sources INTEGER, langs TEXT, updated TEXT
);
CREATE TABLE IF NOT EXISTS translations (text TEXT PRIMARY KEY, src TEXT, en TEXT, created TEXT);
"""


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Store:
    def __init__(self, path: str):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # translations
    def cached_translation(self, text):
        r = self.db.execute("SELECT en FROM translations WHERE text=?", (text,)).fetchone()
        return r["en"] if r else None

    def save_translation(self, text, src, en):
        self.db.execute("INSERT OR REPLACE INTO translations VALUES (?,?,?,?)", (text, src, en, now_iso()))

    # articles
    def seen(self, url: str, title: str) -> bool:
        return self.db.execute("SELECT 1 FROM articles WHERE url=? OR (title=? AND title<>'')", (url, title)).fetchone() is not None

    def add_article(self, a: dict):
        cols = ["url", "title", "title_en", "summary", "published", "first_seen", "source_name", "source_domain",
                "lang", "feed", "edition_country", "relevant", "reason", "score", "types", "tunnel", "country",
                "country_evidence", "dead", "hurt", "anchors", "incident_id"]
        row = dict(a)
        row["first_seen"] = row.get("first_seen") or now_iso()
        row["types"] = json.dumps(row.get("types") or [])
        row["anchors"] = json.dumps(sorted(row.get("anchors") or []))
        self.db.execute(f"INSERT OR IGNORE INTO articles ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                        [row.get(c) for c in cols])

    def set_incident(self, url, incident_id):
        self.db.execute("UPDATE articles SET incident_id=? WHERE url=?", (incident_id, url))

    def articles_for(self, incident_id):
        return [self._art(r) for r in self.db.execute(
            "SELECT * FROM articles WHERE incident_id=? ORDER BY published", (incident_id,))]

    @staticmethod
    def _art(r):
        d = dict(r)
        d["types"] = json.loads(d["types"] or "[]")
        d["anchors"] = set(json.loads(d["anchors"] or "[]"))
        return d

    # incidents
    def new_incident(self) -> int:
        cur = self.db.execute("INSERT INTO incidents (updated) VALUES (?)", (now_iso(),))
        return cur.lastrowid

    def save_incident(self, inc: dict):
        self.db.execute(
            "UPDATE incidents SET first_published=?, last_published=?, country=?, tunnel=?, types=?, dead=?, hurt=?,"
            " headline=?, headline_en=?, n_sources=?, langs=?, updated=? WHERE id=?",
            (inc["first_published"], inc["last_published"], inc["country"], inc["tunnel"], json.dumps(inc["types"]),
             inc["dead"], inc["hurt"], inc["headline"], inc["headline_en"], inc["n_sources"],
             json.dumps(inc["langs"]), now_iso(), inc["id"]))

    def recent_incidents(self, since_iso: str | None):
        q = "SELECT * FROM incidents WHERE headline IS NOT NULL"
        args = ()
        if since_iso:
            q += " AND (last_published IS NULL OR last_published >= ?)"
            args = (since_iso,)
        out = []
        for r in self.db.execute(q + " ORDER BY COALESCE(first_published, updated) DESC", args):
            d = dict(r)
            d["types"] = json.loads(d["types"] or "[]")
            d["langs"] = json.loads(d["langs"] or "[]")
            out.append(d)
        return out

    def stats(self):
        r = self.db.execute("SELECT COUNT(*) n, SUM(relevant) k FROM articles").fetchone()
        i = self.db.execute("SELECT COUNT(*) n FROM incidents WHERE headline IS NOT NULL").fetchone()
        return {"articles_seen": r["n"], "articles_kept": r["k"] or 0, "incidents": i["n"]}

    def commit(self):
        self.db.commit()
