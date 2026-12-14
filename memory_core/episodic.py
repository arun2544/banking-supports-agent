"""Episodic memory store for timestamped user interactions and events."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from .db import init_db, transaction

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")
_SENSITIVE_EVENT_PATTERNS = (
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
    re.compile(
        r"\b(?:password|passwd|pin|otp|cvv|cvc)\s*(?:is|:|=|#)\s*\S+",
        re.IGNORECASE,
    ),
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_non_empty(name: str, value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _ensure_event_safe(event: str) -> None:
    for pattern in _SENSITIVE_EVENT_PATTERNS:
        if pattern.search(event):
            raise ValueError("Sensitive banking or authentication data cannot be stored.")


class EpisodicMemory:
    """User-scoped episodic memory store backed by SQLite."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def create(
        self,
        user_id: str,
        session_id: str,
        source_message_id: str,
        event: str,
        importance: int = 1,
    ) -> int:
        """Create an episodic event, deduplicating on (user_id, source_message_id, event)."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        clean_session_id = _validate_non_empty("session_id", session_id)
        clean_msg_id = _validate_non_empty("source_message_id", source_message_id)
        clean_event = _validate_non_empty("event", event)
        _ensure_event_safe(clean_event)

        if isinstance(importance, bool) or not isinstance(importance, int):
            raise ValueError("importance must be an integer.")
        safe_importance = max(1, importance)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT OR IGNORE INTO episodic_memories (
                    user_id, session_id, source_message_id, event, importance, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_user_id,
                    clean_session_id,
                    clean_msg_id,
                    clean_event,
                    safe_importance,
                    now,
                ),
            )
            if cursor.rowcount > 0:
                return int(cursor.lastrowid)

            existing = conn.execute(
                """
                SELECT id FROM episodic_memories
                WHERE user_id = ? AND source_message_id = ? AND event = ?
                """,
                (clean_user_id, clean_msg_id, clean_event),
            ).fetchone()
            return int(existing["id"])

    def read(
        self,
        user_id: str,
        limit: int = 20,
        session_id: str | None = None,
    ) -> list[dict]:
        """Return recent episodic events for a user ordered by timestamp descending."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        if limit <= 0:
            return []

        with transaction(self.db_path) as conn:
            if session_id is not None:
                clean_session_id = _validate_non_empty("session_id", session_id)
                rows = conn.execute(
                    """
                    SELECT id, user_id, session_id, source_message_id, event, importance, created_at
                    FROM episodic_memories
                    WHERE user_id = ? AND session_id = ?
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (clean_user_id, clean_session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, user_id, session_id, source_message_id, event, importance, created_at
                    FROM episodic_memories
                    WHERE user_id = ?
                    ORDER BY created_at DESC, id DESC
                    LIMIT ?
                    """,
                    (clean_user_id, limit),
                ).fetchall()
        return [dict(row) for row in rows]

    def search(self, user_id: str, query: str, limit: int = 10) -> list[dict]:
        """Search user episodic memories by keyword, sorted by importance and recency."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        if limit <= 0 or not isinstance(query, str) or not query.strip():
            return []

        tokens = list(dict.fromkeys(t.lower() for t in _TOKEN_RE.findall(query)))
        if not tokens:
            return []

        like_clauses = " OR ".join("LOWER(event) LIKE ? ESCAPE '\\'" for _ in tokens)
        params: list[object] = [clean_user_id]
        params.extend(f"%{_escape_like(tok)}%" for tok in tokens)
        params.append(limit)

        sql = f"""
            SELECT id, user_id, session_id, source_message_id, event, importance, created_at
            FROM episodic_memories
            WHERE user_id = ? AND ({like_clauses})
            ORDER BY importance DESC, created_at DESC, id DESC
            LIMIT ?
        """
        with transaction(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(row) for row in rows]

    def update(
        self,
        user_id: str,
        episode_id: int,
        event: str,
        importance: int | None = None,
    ) -> bool:
        """Update an episodic memory record scoped by user_id."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        clean_event = _validate_non_empty("event", event)
        _ensure_event_safe(clean_event)

        with transaction(self.db_path) as conn:
            if importance is not None:
                if isinstance(importance, bool) or not isinstance(importance, int):
                    raise ValueError("importance must be an integer.")
                safe_importance = max(1, importance)
                cursor = conn.execute(
                    """
                    UPDATE episodic_memories
                    SET event = ?, importance = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (clean_event, safe_importance, episode_id, clean_user_id),
                )
            else:
                cursor = conn.execute(
                    """
                    UPDATE episodic_memories
                    SET event = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (clean_event, episode_id, clean_user_id),
                )
            return cursor.rowcount > 0

    def delete(self, user_id: str, episode_id: int) -> bool:
        """Delete an episodic memory record scoped by user_id."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                DELETE FROM episodic_memories
                WHERE id = ? AND user_id = ?
                """,
                (episode_id, clean_user_id),
            )
            return cursor.rowcount > 0
