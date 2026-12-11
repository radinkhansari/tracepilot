"""Local SQLite report persistence with parameterized queries."""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4

class ReportStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")

    def save(self, report: dict) -> str:
        key = uuid4().hex
        payload = json.dumps(report, default=str, allow_nan=False)
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO reports VALUES (?, ?)", (key, payload))
        return key

    def get(self, key: str) -> dict | None:
        with sqlite3.connect(self.path) as db:
            row = db.execute("SELECT payload FROM reports WHERE id = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None
