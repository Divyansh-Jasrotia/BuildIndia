from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any


def db_path() -> Path:
    return Path(os.getenv("LEGALLINT_DB_PATH", "data/legallint.sqlite"))


def connection() -> sqlite3.Connection:
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            payload TEXT NOT NULL
        )
        """
    )
    return conn


def save_report(payload: dict[str, Any]) -> int:
    with connection() as conn:
        cursor = conn.execute("INSERT INTO reports (payload) VALUES (?)", (json.dumps(payload, default=str),))
        return int(cursor.lastrowid)


def load_report(report_id: int) -> dict[str, Any] | None:
    with connection() as conn:
        row = conn.execute("SELECT payload FROM reports WHERE id = ?", (report_id,)).fetchone()
        if row is None:
            return None
        return json.loads(row["payload"])
