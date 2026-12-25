from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any


class SQLiteStore:
    """Small durable JSON-record store for standalone UNX2 deployments."""

    def __init__(self, database_path: str | Path | None = None):
        configured = database_path or os.getenv("UNX2_DATABASE_PATH", "data/unx2.db")
        self.database_path = str(configured)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS records (
                    collection TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (collection, record_id)
                )
            """)
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_records_collection_updated "
                "ON records(collection, updated_at)"
            )

    def _connect(self):
        connection = sqlite3.connect(self.database_path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 15000")
        if self.database_path != ":memory:":
            connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def put(self, collection: str, record_id: str, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with self._lock, self._connect() as connection:
            connection.execute("""
                INSERT INTO records(collection, record_id, payload)
                VALUES (?, ?, ?)
                ON CONFLICT(collection, record_id) DO UPDATE SET
                    payload = excluded.payload,
                    updated_at = CURRENT_TIMESTAMP
            """, (collection, record_id, encoded))

    def get(self, collection: str, record_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            ).fetchone()
        return json.loads(row["payload"]) if row else None

    def list(self, collection: str) -> list[dict[str, Any]]:
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM records WHERE collection = ? ORDER BY created_at, record_id",
                (collection,),
            ).fetchall()
        return [json.loads(row["payload"]) for row in rows]

    def health(self) -> dict[str, str]:
        with self._connect() as connection:
            connection.execute("SELECT 1").fetchone()
        return {"engine": "sqlite", "status": "connected", "path": self.database_path}


default_store = SQLiteStore()
