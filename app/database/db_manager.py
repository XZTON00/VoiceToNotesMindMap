from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any, Optional

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")
CURRENT_SCHEMA_VERSION = 1


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DatabaseManager:
    """Thread-safe singleton wrapper around the app's SQLite database."""

    _instance: Optional["DatabaseManager"] = None
    _lock = threading.Lock()

    def __new__(cls, db_path: str = "notes.db"):
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance._init_connection(db_path)
                cls._instance = instance
            return cls._instance

    def _init_connection(self, db_path: str) -> None:
        self.db_path = db_path
        self._local = threading.local()
        self._ensure_schema()

    @property
    def conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, "conn"):
            connection = sqlite3.connect(self.db_path, check_same_thread=False)
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            self._local.conn = connection
        return self._local.conn

    def _ensure_schema(self) -> None:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as handle:
            script = handle.read()
        self.conn.executescript(script)
        row = self.conn.execute("SELECT version FROM schema_version").fetchone()
        if row is None:
            self.conn.execute("INSERT INTO schema_version (version) VALUES (?)", (CURRENT_SCHEMA_VERSION,))
            self.conn.commit()

    def execute(self, query: str, params: tuple = ()) -> sqlite3.Cursor:
        cur = self.conn.execute(query, params)
        self.conn.commit()
        return cur

    def query(self, query: str, params: tuple = ()) -> list[sqlite3.Row]:
        return self.conn.execute(query, params).fetchall()

    def query_one(self, query: str, params: tuple = ()) -> Optional[sqlite3.Row]:
        return self.conn.execute(query, params).fetchone()

    def log_history(self, action: str, entity_type: str, entity_id: Optional[int], details: str = "") -> None:
        self.execute(
            "INSERT INTO history (action, entity_type, entity_id, details, timestamp) VALUES (?, ?, ?, ?, ?)",
            (action, entity_type, entity_id, details, utc_now()),
        )

    def close(self) -> None:
        if hasattr(self._local, "conn"):
            self._local.conn.close()
            del self._local.conn

    def reopen(self) -> None:
        """Drop this thread's connection and reconnect (used after restoring a backup file)."""
        self.close()
        self._ensure_schema()

    @classmethod
    def reset_instance(cls) -> None:
        with cls._lock:
            if cls._instance is not None:
                cls._instance.close()
            cls._instance = None


class BaseRepository:
    def __init__(self, db: Optional[DatabaseManager] = None):
        self.db = db or DatabaseManager()

    @staticmethod
    def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict[str, Any]]:
        return dict(row) if row is not None else None

    @staticmethod
    def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict[str, Any]]:
        return [dict(row) for row in rows]
