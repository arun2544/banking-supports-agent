"""SQLite database foundation for the Banking Support Agent memory layer."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

DEFAULT_DB_PATH = os.environ.get("BANKING_MEMORY_DB_PATH", "memory.db")
DEFAULT_BUSY_TIMEOUT_MS = 5000
DEFAULT_CONNECT_TIMEOUT_S = 30.0


def _resolve_db_path(db_path: str | Path | None = None) -> str:
    """Resolve the SQLite database path and ensure parent directories exist."""
    raw = db_path if db_path is not None else DEFAULT_DB_PATH
    path_str = str(raw)
    if path_str != ":memory:" and not path_str.startswith("file:"):
        parent = Path(path_str).expanduser().resolve().parent
        parent.mkdir(parents=True, exist_ok=True)
        return str(Path(path_str).expanduser())
    return path_str


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    """Create and configure a SQLite connection for memory operations."""
    resolved = _resolve_db_path(db_path)
    is_uri = resolved.startswith("file:")
    conn = sqlite3.connect(
        resolved,
        timeout=DEFAULT_CONNECT_TIMEOUT_S,
        uri=is_uri,
        check_same_thread=False,
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(f"PRAGMA busy_timeout = {DEFAULT_BUSY_TIMEOUT_MS};")
    return conn


@contextmanager
def transaction(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Provide a transactional SQLite connection that commits or rolls back safely."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: str | None = None) -> None:
    """Initialize all required memory tables and indexes if they do not exist."""
    with transaction(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS semantic_memories (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                source_message_id TEXT,
                created_at TEXT,
                updated_at TEXT,
                UNIQUE(user_id, key)
            );

            CREATE TABLE IF NOT EXISTS episodic_memories (
                id INTEGER PRIMARY KEY,
                user_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                source_message_id TEXT NOT NULL,
                event TEXT NOT NULL,
                importance INTEGER DEFAULT 1,
                created_at TEXT,
                UNIQUE(user_id, source_message_id, event)
            );

            CREATE TABLE IF NOT EXISTS procedural_memories (
                id TEXT NOT NULL,
                version INTEGER NOT NULL,
                scope TEXT,
                trigger_text TEXT,
                steps_json TEXT,
                required_tools_json TEXT,
                is_active INTEGER DEFAULT 1,
                updated_at TEXT,
                PRIMARY KEY(id, version)
            );

            CREATE TABLE IF NOT EXISTS knowledge_base (
                id INTEGER PRIMARY KEY,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                is_active INTEGER DEFAULT 1,
                created_at TEXT,
                updated_at TEXT
            );

            CREATE TABLE IF NOT EXISTS memory_extraction_log (
                user_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                message_id TEXT NOT NULL,
                status TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                error TEXT,
                updated_at TEXT,
                PRIMARY KEY (user_id, session_id, message_id)
            );

            CREATE INDEX IF NOT EXISTS idx_extraction_status
                ON memory_extraction_log(user_id, status);
            """
        )


class MemoryDB:
    """Object-oriented wrapper around database connection and initialization."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path

    def get_connection(self) -> sqlite3.Connection:
        """Return a configured SQLite connection."""
        return get_connection(self.db_path)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection."""
        with transaction(self.db_path) as conn:
            yield conn

    def init_db(self) -> None:
        """Create all memory tables and indexes."""
        init_db(self.db_path)
