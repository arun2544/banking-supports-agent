
"""SQLite long-term memory store.

Supports CRUD, atomic keyed updates, soft deletion, TTL,
audit logging, user-level isolation and extraction checkpoints.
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

CREATE TABLE IF NOT EXISTS extraction_checkpoints (
    user_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    last_message_id TEXT NOT NULL,
    last_extracted_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, session_id)
);
"""


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _iso(days=0):
    return (
        datetime.now(timezone.utc) + timedelta(days=days)
    ).isoformat(timespec="microseconds")


def _norm(value):
    return re.sub(r"\s+", " ", value.strip().lower())


class MemoryStore:

    def __init__(self, db_path=None):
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
    def _row(row):
        data = dict(row)
        data["tags"] = json.loads(data.get("tags") or "[]")
        return data

    def _audit(self, conn, user_id, memory_id, action, reason=""):
        conn.execute(
            """
            INSERT INTO memory_audit
            (user_id, memory_id, action, reason, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, memory_id, action, reason, _now()),
        )

    def _insert_memory(
        self,
        conn,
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
    ):
        memory_id = "mem_" + uuid.uuid4().hex[:12]
        now = _now()
        expires = _iso(ttl_days) if ttl_days is not None else None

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

    # EXTRACTION CHECKPOINTS

    def get_extraction_checkpoint(self, user_id, session_id):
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
        self, user_id, session_id, message_id, extracted_at
    ):
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO extraction_checkpoints (
                    user_id, session_id, last_message_id,
                    last_extracted_at, updated_at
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
                    _now(),
                ),
            )

    # CREATE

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
    ):
        with self._conn() as conn:
            return self._insert_memory(
                conn,
                user_id,
                type,
                content,
                key,
                tags,
                importance,
                confidence,
                source,
                ttl_days,
                supersedes,
            )

    # UPDATE

    def upsert_keyed(self, user_id, type, key, content, **kwargs):
        """Insert or replace a keyed memory atomically."""

        now = _now()

        with self._conn() as conn:
            existing = conn.execute(
                """
                SELECT *
                FROM memories
                WHERE user_id=? AND type=? AND key=?
                  AND status='active'
                  AND (expires_at IS NULL OR expires_at>?)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id, type, key, now),
            ).fetchone()

            if existing:
                existing = self._row(existing)

                if _norm(existing["content"]) == _norm(content):
                    conn.execute(
                        """
                        UPDATE memories
                        SET last_accessed=?,
                            access_count=access_count+1
                        WHERE id=? AND user_id=?
                        """,
                        (now, existing["id"], user_id),
                    )
                    return "NOOP", existing["id"]

                new_id = self._insert_memory(
                    conn,
                    user_id,
                    type,
                    content,
                    key=key,
                    tags=kwargs.get("tags"),
                    importance=kwargs.get("importance", 0.5),
                    confidence=kwargs.get("confidence", 0.8),
                    source=kwargs.get("source"),
                    ttl_days=kwargs.get("ttl_days"),
                    supersedes=existing["id"],
                )

                conn.execute(
                    """
                    UPDATE memories
                    SET status='superseded', updated_at=?
                    WHERE id=? AND user_id=? AND status='active'
                    """,
                    (now, existing["id"], user_id),
                )

                self._audit(
                    conn,
                    user_id,
                    existing["id"],
                    "superseded",
                    f"replaced by {new_id}",
                )

                return "UPDATE", new_id

            new_id = self._insert_memory(
                conn,
                user_id,
                type,
                content,
                key=key,
                tags=kwargs.get("tags"),
                importance=kwargs.get("importance", 0.5),
                confidence=kwargs.get("confidence", 0.8),
                source=kwargs.get("source"),
                ttl_days=kwargs.get("ttl_days"),
                supersedes=kwargs.get("supersedes"),
            )

            return "ADD", new_id

    def update_content(self, user_id, memory_id, content):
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
                self._audit(conn, user_id, memory_id, "update")

            return cur.rowcount > 0

    def update_importance(self, user_id, memory_id, importance):
        """Update importance for an active memory owned by this user."""
        if not 0.0 <= float(importance) <= 1.0:
            raise ValueError("importance must be between 0 and 1")

        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE memories
                SET importance=?, updated_at=?
                WHERE id=? AND user_id=? AND status='active'
                """,
                (float(importance), _now(), memory_id, user_id),
            )

            if cur.rowcount:
                self._audit(conn, user_id, memory_id, "update_importance")

            return cur.rowcount > 0

    def touch(self, ids, user_id):
        """Update access metadata only for memories owned by this user."""

        if not ids:
            return

        now = _now()

        with self._conn() as conn:
            conn.executemany(
                """
                UPDATE memories
                SET last_accessed=?, access_count=access_count+1
                WHERE id=? AND user_id=?
                """,
                [
                    (now, memory_id, user_id)
                    for memory_id in ids
                ],
            )

    def _set_status(self, user_id, memory_id, status, reason=""):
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
                self._audit(conn, user_id, memory_id, status, reason)

    # READ

    def get_by_key(self, user_id, type, key):
        with self._conn() as conn:
            row = conn.execute(
                """
                SELECT *
                FROM memories
                WHERE user_id=? AND type=? AND key=?
                  AND status='active'
                  AND (expires_at IS NULL OR expires_at>?)
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id, type, key, _now()),
            ).fetchone()

        return self._row(row) if row else None

    def list_active(self, user_id, types=None):
        query = """
            SELECT *
            FROM memories
            WHERE user_id=?
              AND status='active'
              AND (expires_at IS NULL OR expires_at>?)
        """
        args = [user_id, _now()]

        if types:
            query += f" AND type IN ({','.join('?' * len(types))})"
            args.extend(types)

        with self._conn() as conn:
            rows = conn.execute(query, args).fetchall()

        return [self._row(row) for row in rows]

    def all_user_ids(self):
        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT user_id
                FROM memories
                WHERE status='active'
                """
            ).fetchall()

        return [row[0] for row in rows]

    def users_over_capacity(self, cap):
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

    # DELETE

    def soft_delete(self, user_id, memory_id, reason="user_request"):
        with self._conn() as conn:
            cur = conn.execute(
                """
                UPDATE memories
                SET status='deleted', updated_at=?
                WHERE id=? AND user_id=? AND status='active'
                """,
                (_now(), memory_id, user_id),
            )

            if cur.rowcount:
                self._audit(conn, user_id, memory_id, "delete", reason)

            return cur.rowcount > 0

    def delete_by_key(self, user_id, key, reason="user_request"):
        related_phrase = key.replace("_", " ")
        now = _now()

        with self._conn() as conn:
            rows = conn.execute(
                """
                SELECT id
                FROM memories
                WHERE user_id=? AND status='active'
                  AND (expires_at IS NULL OR expires_at>?)
                  AND (
                      key=?
                      OR (
                          type='episodic'
                          AND instr(lower(content), lower(?)) > 0
                      )
                  )
                """,
                (user_id, now, key, related_phrase),
            ).fetchall()

            ids = [row["id"] for row in rows]

            if not ids:
                return 0

            placeholders = ",".join("?" for _ in ids)

            conn.execute(
                f"""
                UPDATE memories
                SET status='deleted', updated_at=?
                WHERE user_id=? AND status='active'
                  AND id IN ({placeholders})
                """,
                [now, user_id, *ids],
            )

            conn.executemany(
                """
                INSERT INTO memory_audit
                (user_id, memory_id, action, reason, ts)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (user_id, memory_id, "delete", reason, now)
                    for memory_id in ids
                ],
            )

        return len(ids)

    def forget_all(self, user_id):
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

    # MAINTENANCE

    def purge(self):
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
