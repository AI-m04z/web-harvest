"""SQLite as the run's memory: what was fetched, what was collected, what was skipped."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
    url TEXT PRIMARY KEY,
    status INTEGER,
    items INTEGER,
    fetched_at TEXT,
    next_url TEXT
);
CREATE TABLE IF NOT EXISTS items (
    unique_key TEXT PRIMARY KEY,
    page_url TEXT,
    fetched_at TEXT,
    data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_log (
    at TEXT,
    level TEXT,
    message TEXT
);
"""


class Store:
    def __init__(self, path: str | Path):
        self.path = str(path)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path)
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def log(self, level: str, message: str) -> None:
        self.conn.execute("INSERT INTO run_log VALUES (?,?,?)",
                          (datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           level, message))
        self.conn.commit()

    def page_done(self, url: str) -> bool:
        row = self.conn.execute("SELECT 1 FROM pages WHERE url = ?", (url,)).fetchone()
        return row is not None

    def record_page(self, url: str, status: int, items: int,
                    next_url: str | None = None) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO pages VALUES (?,?,?,?,?)",
            (url, status, items,
             datetime.now(timezone.utc).isoformat(timespec="seconds"), next_url))
        self.conn.commit()

    def next_url_after(self, url: str) -> str | None:
        row = self.conn.execute("SELECT next_url FROM pages WHERE url = ?", (url,)).fetchone()
        return row[0] if row else None

    def add_items(self, rows: list[dict], page_url: str, unique_by: list[str]) -> int:
        added = 0
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for row in rows:
            basis = {k: row.get(k) for k in unique_by} if unique_by else row
            key = hashlib.sha1(json.dumps(basis, sort_keys=True, ensure_ascii=False)
                               .encode("utf-8")).hexdigest()
            cursor = self.conn.execute(
                "INSERT OR IGNORE INTO items VALUES (?,?,?,?)",
                (key, page_url, stamp, json.dumps(row, ensure_ascii=False)))
            added += cursor.rowcount
        self.conn.commit()
        return added

    def items(self) -> list[dict]:
        return [json.loads(data) for (data,) in
                self.conn.execute("SELECT data FROM items ORDER BY rowid")]

    def stats(self) -> dict:
        pages = self.conn.execute("SELECT count(*), coalesce(sum(items),0) FROM pages").fetchone()
        items = self.conn.execute("SELECT count(*) FROM items").fetchone()[0]
        return {"pages": pages[0], "items_seen": pages[1], "items_kept": items,
                "duplicates_skipped": pages[1] - items}

    def log_tail(self, limit: int = 20) -> list[tuple]:
        return list(self.conn.execute(
            "SELECT at, level, message FROM run_log ORDER BY rowid DESC LIMIT ?", (limit,)))

    def close(self) -> None:
        self.conn.close()
