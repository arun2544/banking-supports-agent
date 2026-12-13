
"""SQLite long-term memory store.

Supports CRUD, keyed updates, soft deletion, TTL,
audit logging, user-level data isolation,
and per-session extraction checkpoints.
"""

import json
import re
import sqlite3
import uuid

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from .config import cfg


SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    type TEXT NOT NULL,
    key TEXT,
    content TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '[]',
    importance REAL NOT NULL DEFAULT 0.5,
    confidence REAL NOT NULL DEFAULT 0.8,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'active',
    supersedes TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    last_accessed TEXT,
    access_count INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_mem_user
ON memories(user_id, status, type);

CREATE INDEX IF NOT EXISTS idx_mem_key
ON memories(user_id, type, key, status);

CREATE TABLE IF NOT EXISTS memory_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT,
    memory_id TEXT,
    action TEXT,
    reason TEXT,
    ts TEXT
);

-- Tracks the last successfully processed message per session.
CREATE TABLE IF NOT EXISTS extraction_checkpoints (
    user_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    last_message_id TEXT NOT NULL,
    last_extracted_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, session_id)
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _iso(days: float = 0) -> str:
    return (
        datetime.now(timezone.utc) + timedelta(days=days)
    ).isoformat(timespec="microseconds")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower())


class MemoryStore:

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or cfg.MEMORY_DB_PATH

        with self._conn() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.db_path, timeout=10)
        conn.row_factory = sqlite3.Row

        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _row(row) -> dict:
        data = dict(row)
        data["tags"] = json.loads(data.get("tags") or "[]")
        return data

    def _audit(
        self,
        conn,
        user_id,
        memory_id,
        action,
        reason="",
    ):
        conn.execute(
            """
            INSERT INTO memory_audit
            (user_id, memory_id, action, reason, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, memory_id, action, reason, _now()),
        )

    # ---------------- EXTRACTION CHECKPOINTS ----------------

    def get_extraction_checkpoint(
        self,
        user_id: str,
        session_id: str,
    ) -> dict | None:
        """Return the last successfully processed message for a session."""

        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT last_message_id, last_extracted_at
                FROM extraction_checkpoints
                WHERE user_id=? AND session_id=?
                """,
                (user_id, session_id),
            ).fetchone()

        return dict(row) if row else None

    def update_extraction_checkpoint(
        self,
        user_id: str,
        session_id: str,
        message_id: str,
        extracted_at: str,
    ) -> None:
        """Save the latest successfully processed message.

        The checkpoint only moves forward. Older messages cannot
        overwrite a newer checkpoint.
        """

        now = _now()

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO extraction_checkpoints (
                    user_id,
                    session_id,
                    last_message_id,
                    last_extracted_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(user_id, session_id)
                DO UPDATE SET
                    last_message_id=excluded.last_message_id,
                    last_extracted_at=excluded.last_extracted_at,
                    updated_at=excluded.updated_at

                WHERE
                    excluded.last_extracted_at >
                    extraction_checkpoints.last_extracted_at

                    OR (
                        excluded.last_extracted_at =
                        extraction_checkpoints.last_extracted_at

                        AND excluded.last_message_id >
                        extraction_checkpoints.last_message_id
                    )
                """,
                (
                    user_id,
                    session_id,
                    message_id,
                    extracted_at,
                    now,
                ),
            )

    # ---------------- CREATE ----------------

    def add(
        self,
        user_id,
        type,
        content,
        key=None,
        tags=None,
        importance=0.5,
        confidence=0.8,
        source=None,
        ttl_days=None,
        supersedes=None,
    ) -> str:

        memory_id = "mem_" + uuid.uuid4().hex[:12]
        now = _now()

        expires = (
            _iso(ttl_days)
            if ttl_days is not None
            else None
        )

        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO memories(
                    id, user_id, type, key, content, tags,
                    importance, confidence, source, supersedes,
                    created_at, updated_at, last_accessed, expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    memory_id,
                    user_id,
                    type,
                    key,
                    content.strip(),
                    json.dumps(tags or []),
                    importance,
                    confidence,
                    source,
                    supersedes,
                    now,
                    now,
                    now,
                    expires,
                ),
            )

            self._audit(conn, user_id, memory_id, "add")

        return memory_id

    # ---------------- UPDATE ----------------

    def upsert_keyed(
        self,
        user_id,
        type,
        key,
        content,
        **kwargs,
    ) -> tuple[str, str]:

        existing = self.get_by_key(user_id, type, key)

        if existing:
            if _norm(existing["content"]) == _norm(content):
                self.touch([existing["id"]])
                return "NOOP", existing["id"]

            new_id = self.add(
                user_id,
                type,
                content,
                key=key,
                supersedes=existing["id"],
                **kwargs,
            )

            self._set_status(
                user_id,
                existing["id"],
                "superseded",
                f"replaced by {new_id}",
            )

            return "UPDATE", new_id

        return "ADD", self.add(
            user_id,
            type,
            content,
            key=key,
            **kwargs,
        )

    def update_content(self, user_id, memory_id, content) -> bool:
        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE memories
                SET content=?, updated_at=?
                WHERE id=? AND user_id=? AND status='active'
                """,
                (content.strip(), _now(), memory_id, user_id),
            )

            if cur.rowcount:
                self._audit(
                    conn,
                    user_id,
                    memory_id,
                    "update",
                )

            return cur.rowcount > 0

    def touch(self, ids):
        if not ids:
            return

        with self._conn() as conn:
            conn.executemany(
                """
                UPDATE memories
                SET last_accessed=?,
                    access_count=access_count+1
                WHERE id=?
                """,
                [(_now(), memory_id) for memory_id in ids],
            )

    def _set_status(
        self,
        user_id,
        memory_id,
        status,
        reason="",
    ):
        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE memories
                SET status=?, updated_at=?
                WHERE id=? AND user_id=?
                """,
                (status, _now(), memory_id, user_id),
            )

            if cur.rowcount:
                self._audit(
                    conn,
                    user_id,
                    memory_id,
                    status,
                    reason,
                )

    # ---------------- READ ----------------

    def get_by_key(self, user_id, type, key):
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT *
                FROM memories
                WHERE user_id=?
                  AND type=?
                  AND key=?
                  AND status='active'
                  AND (expires_at IS NULL OR expires_at>?)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id, type, key, _now()),
            ).fetchone()

        return self._row(row) if row else None

    def list_active(self, user_id, types=None) -> list[dict]:

        query = """
            SELECT *
            FROM memories
            WHERE user_id=?
              AND status='active'
              AND (expires_at IS NULL OR expires_at>?)
        """

        args = [user_id, _now()]

        if types:
            query += (
                f" AND type IN ({','.join('?' * len(types))})"
            )
            args += list(types)

        with self._conn() as conn:
            rows = conn.execute(query, args).fetchall()

        return [self._row(row) for row in rows]

    def all_user_ids(self) -> list[str]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT user_id
                FROM memories
                WHERE status='active'
                """
            ).fetchall()

        return [row[0] for row in rows]

    def users_over_capacity(self, cap) -> list[str]:
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT user_id
                FROM memories
                WHERE status='active'
                GROUP BY user_id
                HAVING COUNT(*)>?
                """,
                (cap,),
            ).fetchall()

        return [row[0] for row in rows]

    # ---------------- DELETE ----------------

    def soft_delete(
        self,
        user_id,
        memory_id,
        reason="user_request",
    ) -> bool:

        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE memories
                SET status='deleted', updated_at=?
                WHERE id=?
                  AND user_id=?
                  AND status='active'
                """,
                (_now(), memory_id, user_id),
            )

            if cur.rowcount:
                self._audit(
                    conn,
                    user_id,
                    memory_id,
                    "delete",
                    reason,
                )

            return cur.rowcount > 0

    def delete_by_key(
        self,
        user_id,
        key,
        reason="user_request",
    ) -> int:
        """Delete a keyed memory and related episodic memories."""

        deleted = 0
        related_phrase = key.replace("_", " ")

        for memory in self.list_active(user_id):

            is_matching_key = memory["key"] == key

            is_related_episodic = (
                memory["type"] == "episodic"
                and related_phrase in memory["content"].lower()
            )

            if is_matching_key or is_related_episodic:
                if self.soft_delete(
                    user_id,
                    memory["id"],
                    reason,
                ):
                    deleted += 1

        return deleted

    def forget_all(self, user_id) -> int:
        """Hard-delete all memories belonging to one user."""

        with self._conn() as conn:
            count = conn.execute(
                "DELETE FROM memories WHERE user_id=?",
                (user_id,),
            ).rowcount

            self._audit(
                conn,
                user_id,
                None,
                "forget_all",
                f"{count} rows",
            )

        return count

    # ---------------- MAINTENANCE ----------------

    def purge(self):
        """Remove expired and old deleted/superseded records."""

        now = _now()

        with self._conn() as conn:

            conn.execute(
                """
                UPDATE memories
                SET status='deleted', updated_at=?
                WHERE status='active'
                  AND expires_at IS NOT NULL
                  AND expires_at<=?
                """,
                (now, now),
            )

            conn.execute(
                """
                DELETE FROM memories
                WHERE status='deleted' AND updated_at<=?
                """,
                (_iso(-cfg.SOFT_DELETE_GRACE_DAYS),),
            )

            conn.execute(
                """
                DELETE FROM memories
                WHERE status='superseded' AND updated_at<=?
                """,
                (_iso(-cfg.SUPERSEDED_RETENTION_DAYS),),
            )
