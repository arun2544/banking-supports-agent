"""Semantic key-value memory store for stable user preferences."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from .db import init_db, transaction

_FORBIDDEN_KEY_PATTERN = re.compile(
    r"(password|passwd|pwd|pin|otp|cvv|cvc|token|secret|card_?number|"
    r"account_?number|routing_?number|ssn|iban|pan|security_?code)",
    re.IGNORECASE,
)
_SENSITIVE_VALUE_PATTERNS = (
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


def _ensure_not_sensitive(key: str, value: str) -> None:
    if _FORBIDDEN_KEY_PATTERN.search(key):
        raise ValueError(f"Sensitive semantic key is not allowed: {key!r}")
    for pattern in _SENSITIVE_VALUE_PATTERNS:
        if pattern.search(value):
            raise ValueError("Sensitive banking or authentication data cannot be stored.")


class SemanticMemory:
    """User-scoped key-value semantic memory backed by SQLite."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def create(
        self,
        user_id: str,
        key: str,
        value: str,
        source_message_id: str | None = None,
    ) -> int:
        """Create or update (upsert) a semantic memory and return its ID."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        clean_key = _validate_non_empty("key", key)
        clean_value = _validate_non_empty("value", value)
        _ensure_not_sensitive(clean_key, clean_value)

        now = _utc_now()
        with transaction(self.db_path) as conn:
            existing = conn.execute(
                """
                SELECT id FROM semantic_memories
                WHERE user_id = ? AND key = ?
                """,
                (clean_user_id, clean_key),
            ).fetchone()

            if existing is not None:
                conn.execute(
                    """
                    UPDATE semantic_memories
                    SET value = ?,
                        source_message_id = COALESCE(?, source_message_id),
                        updated_at = ?
                    WHERE id = ? AND user_id = ?
                    """,
                    (
                        clean_value,
                        source_message_id,
                        now,
                        existing["id"],
                        clean_user_id,
                    ),
                )
                return int(existing["id"])

            cursor = conn.execute(
                """
                INSERT INTO semantic_memories (
                    user_id, key, value, source_message_id, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    clean_user_id,
                    clean_key,
                    clean_value,
                    source_message_id,
                    now,
                    now,
                ),
            )
            return int(cursor.lastrowid)

    def read(self, user_id: str, key: str | None = None) -> list[dict]:
        """Read a specific key or all semantic memories for a user."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        with transaction(self.db_path) as conn:
            if key is not None:
                clean_key = _validate_non_empty("key", key)
                rows = conn.execute(
                    """
                    SELECT id, user_id, key, value, source_message_id, created_at, updated_at
                    FROM semantic_memories
                    WHERE user_id = ? AND key = ?
                    """,
                    (clean_user_id, clean_key),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT id, user_id, key, value, source_message_id, created_at, updated_at
                    FROM semantic_memories
                    WHERE user_id = ?
                    ORDER BY key ASC, id ASC
                    """,
                    (clean_user_id,),
                ).fetchall()
        return [dict(row) for row in rows]

    def update(self, user_id: str, key: str, value: str) -> bool:
        """Update an existing semantic memory for a user."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        clean_key = _validate_non_empty("key", key)
        clean_value = _validate_non_empty("value", value)
        _ensure_not_sensitive(clean_key, clean_value)

        now = _utc_now()
        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE semantic_memories
                SET value = ?, updated_at = ?
                WHERE user_id = ? AND key = ?
                """,
                (clean_value, now, clean_user_id, clean_key),
            )
            return cursor.rowcount > 0

    def delete(self, user_id: str, key: str) -> bool:
        """Delete a semantic memory for a user."""
        clean_user_id = _validate_non_empty("user_id", user_id)
        clean_key = _validate_non_empty("key", key)

        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                DELETE FROM semantic_memories
                WHERE user_id = ? AND key = ?
                """,
                (clean_user_id, clean_key),
            )
            return cursor.rowcount > 0
