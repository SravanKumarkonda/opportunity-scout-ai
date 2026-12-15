import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import ROOT


def now():
    return datetime.now(timezone.utc).isoformat()


class Database:
    def __init__(self, path: Path | None = None):
        self.path = path or ROOT / "data" / "scout.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS saved(id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS preferences(id TEXT PRIMARY KEY, body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS usage_checks(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            """)

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def put(self, table, key, body):
        assert table in {"runs", "saved", "preferences", "usage_checks"}
        with self.connect() as conn:
            conn.execute(f"INSERT INTO {table}(id,body) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body", (key, json.dumps(body)))

    def get(self, table, key):
        assert table in {"runs", "saved", "preferences", "usage_checks"}
        with self.connect() as conn:
            row = conn.execute(f"SELECT body FROM {table} WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def all(self, table):
        assert table in {"runs", "saved", "usage_checks"}
        with self.connect() as conn:
            rows = conn.execute(f"SELECT body FROM {table} ORDER BY rowid DESC").fetchall()
        return [json.loads(row[0]) for row in rows]

    def delete(self, table, key):
        assert table == "saved"
        with self.connect() as conn:
            conn.execute("DELETE FROM saved WHERE id=?", (key,))

    def recover_runs(self):
        from .usage import summarise
        for table in ("runs", "usage_checks"):
            for run in self.all(table):
                if run["status"] in {"queued", "running"}:
                    run.update(status="failed", error="The server restarted during this request. Start a new search or connection test.")
                    if run.get("usage"):
                        for row in run["usage"]["requests"]:
                            if row["status"] == "in_flight":
                                row["status"] = "interrupted_usage_unknown"
                        run["usage"]["summary"] = summarise(run["usage"]["requests"])
                    self.put(table, run["id"], run)
