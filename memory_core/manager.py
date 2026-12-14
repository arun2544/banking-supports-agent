"""Central CRUD manager across all Banking Support Agent memory stores."""

from __future__ import annotations

import re
from datetime import datetime, timezone

from .db import init_db, transaction
from .episodic import EpisodicMemory
from .procedural import ProceduralMemory
from .semantic import SemanticMemory

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_non_empty(name: str, value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class MemoryManager:
    """Unified public CRUD interface for semantic, episodic, procedural, knowledge, and extraction logs."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)
        self.semantic = SemanticMemory(db_path=self.db_path)
        self.episodic = EpisodicMemory(db_path=self.db_path)
        self.procedural = ProceduralMemory(db_path=self.db_path)

    # ------------------------------------------------------------------
    # Semantic memory operations (delegated)
    # ------------------------------------------------------------------

    def create_semantic(
        self,
        user_id: str,
        key: str,
        value: str,
        source_message_id: str | None = None,
    ) -> int:
        return self.semantic.create(
            user_id=user_id,
            key=key,
            value=value,
            source_message_id=source_message_id,
        )

    def read_semantic(self, user_id: str, key: str | None = None) -> list[dict]:
        return self.semantic.read(user_id=user_id, key=key)

    def update_semantic(self, user_id: str, key: str, value: str) -> bool:
        return self.semantic.update(user_id=user_id, key=key, value=value)

    def delete_semantic(self, user_id: str, key: str) -> bool:
        return self.semantic.delete(user_id=user_id, key=key)

    # ------------------------------------------------------------------
    # Episodic memory operations (delegated)
    # ------------------------------------------------------------------

    def create_episodic(
        self,
        user_id: str,
        session_id: str,
        message_id: str,
        event: str,
        importance: int = 1,
    ) -> int:
        return self.episodic.create(
            user_id=user_id,
            session_id=session_id,
            source_message_id=message_id,
            event=event,
            importance=importance,
        )

    def read_episodic(
        self,
        user_id: str,
        limit: int = 20,
        session_id: str | None = None,
    ) -> list[dict]:
        return self.episodic.read(user_id=user_id, limit=limit, session_id=session_id)

    def search_episodic(
        self,
        user_id: str,
        query: str,
        limit: int = 10,
    ) -> list[dict]:
        return self.episodic.search(user_id=user_id, query=query, limit=limit)

    def update_episodic(
        self,
        user_id: str,
        episode_id: int,
        event: str,
        importance: int | None = None,
    ) -> bool:
        return self.episodic.update(
            user_id=user_id,
            episode_id=episode_id,
            event=event,
            importance=importance,
        )

    def delete_episodic(self, user_id: str, episode_id: int) -> bool:
        return self.episodic.delete(user_id=user_id, episode_id=episode_id)

    # ------------------------------------------------------------------
    # Procedural memory operations (delegated)
    # ------------------------------------------------------------------

    def create_procedural(
        self,
        procedure_id: str,
        trigger_text: str,
        steps: list[str],
        required_tools: list[str] | None = None,
        scope: str = "banking_support",
        approved: bool = False,
    ) -> str:
        return self.procedural.create(
            procedure_id=procedure_id,
            trigger_text=trigger_text,
            steps=steps,
            required_tools=required_tools,
            scope=scope,
            approved=approved,
        )

    def read_procedural(
        self,
        procedure_id: str | None = None,
        scope: str = "banking_support",
    ) -> list[dict]:
        return self.procedural.read(procedure_id=procedure_id, scope=scope)

    def search_procedural(
        self,
        query: str,
        scope: str = "banking_support",
        limit: int = 3,
    ) -> list[dict]:
        return self.procedural.search(query=query, scope=scope, limit=limit)

    def update_procedural(
        self,
        procedure_id: str,
        trigger_text: str,
        steps: list[str],
        required_tools: list[str] | None = None,
        scope: str = "banking_support",
        approved: bool = False,
    ) -> int:
        return self.procedural.update(
            procedure_id=procedure_id,
            trigger_text=trigger_text,
            steps=steps,
            required_tools=required_tools,
            scope=scope,
            approved=approved,
        )

    def delete_procedural(self, procedure_id: str, approved: bool = False) -> bool:
        return self.procedural.delete(procedure_id=procedure_id, approved=approved)

    # ------------------------------------------------------------------
    # Knowledge base operations
    # ------------------------------------------------------------------

    def create_knowledge(self, topic: str, content: str) -> int:
        """Create an active knowledge base entry and return its ID."""
        clean_topic = _validate_non_empty("topic", topic)
        clean_content = _validate_non_empty("content", content)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO knowledge_base (topic, content, is_active, created_at, updated_at)
                VALUES (?, ?, 1, ?, ?)
                """,
                (clean_topic, clean_content, now, now),
            )
            return int(cursor.lastrowid)

    def read_knowledge(self, query: str = "", limit: int = 10) -> list[dict]:
        """Return active knowledge base entries, optionally filtered by keyword query."""
        if limit <= 0:
            return []

        with transaction(self.db_path) as conn:
            if not isinstance(query, str) or not query.strip():
                rows = conn.execute(
                    """
                    SELECT id, topic, content, is_active, created_at, updated_at
                    FROM knowledge_base
                    WHERE is_active = 1
                    ORDER BY updated_at DESC, id DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
                return [dict(row) for row in rows]

            tokens = list(dict.fromkeys(t.lower() for t in _TOKEN_RE.findall(query)))
            if not tokens:
                return []

            clauses = " OR ".join(
                "(LOWER(topic) LIKE ? ESCAPE '\\' OR LOWER(content) LIKE ? ESCAPE '\\')"
                for _ in tokens
            )
            params: list[object] = []
            for tok in tokens:
                pattern = f"%{_escape_like(tok)}%"
                params.extend([pattern, pattern])

            rows = conn.execute(
                f"""
                SELECT id, topic, content, is_active, created_at, updated_at
                FROM knowledge_base
                WHERE is_active = 1 AND ({clauses})
                ORDER BY updated_at DESC, id DESC
                """,
                params,
            ).fetchall()

        results = [dict(row) for row in rows]
        results.sort(
            key=lambda item: (
                sum(
                    1
                    for tok in tokens
                    if tok in item["topic"].lower() or tok in item["content"].lower()
                ),
                item["updated_at"] or "",
                item["id"],
            ),
            reverse=True,
        )
        return results[:limit]

    def update_knowledge(self, knowledge_id: int, topic: str, content: str) -> bool:
        """Update an active knowledge base entry."""
        clean_topic = _validate_non_empty("topic", topic)
        clean_content = _validate_non_empty("content", content)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE knowledge_base
                SET topic = ?, content = ?, updated_at = ?
                WHERE id = ? AND is_active = 1
                """,
                (clean_topic, clean_content, now, knowledge_id),
            )
            return cursor.rowcount > 0

    def delete_knowledge(self, knowledge_id: int) -> bool:
        """Deactivate a knowledge base entry."""
        now = _utc_now()
        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE knowledge_base
                SET is_active = 0, updated_at = ?
                WHERE id = ? AND is_active = 1
                """,
                (now, knowledge_id),
            )
            return cursor.rowcount > 0

    # ------------------------------------------------------------------
    # Extraction log operations
    # ------------------------------------------------------------------

    def claim_extraction(
        self, user_id: str, session_id: str, message_id: str
    ) -> bool:
        """Claim a message for extraction, scoped to its user and session."""
        clean_user = _validate_non_empty("user_id", user_id)
        clean_session = _validate_non_empty("session_id", session_id)
        clean_message = _validate_non_empty("message_id", message_id)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            existing = conn.execute(
                """
                SELECT status, attempts FROM memory_extraction_log
                WHERE user_id = ? AND session_id = ? AND message_id = ?
                """,
                (clean_user, clean_session, clean_message),
            ).fetchone()

            if existing is None:
                conn.execute(
                    """
                    INSERT INTO memory_extraction_log (
                        user_id, session_id, message_id,
                        status, attempts, error, updated_at
                    )
                    VALUES (?, ?, ?, 'pending', 1, NULL, ?)
                    """,
                    (clean_user, clean_session, clean_message, now),
                )
                return True

            if existing["status"] in ("pending", "completed"):
                return False

            conn.execute(
                """
                UPDATE memory_extraction_log
                SET status = 'pending',
                    attempts = attempts + 1,
                    error = NULL,
                    updated_at = ?
                WHERE user_id = ? AND session_id = ? AND message_id = ?
                """,
                (now, clean_user, clean_session, clean_message),
            )
            return True

    def finish_extraction(
        self,
        user_id: str,
        session_id: str,
        message_id: str,
        error: str | None = None,
    ) -> None:
        """Mark a user-scoped extraction attempt as completed or failed."""
        clean_user = _validate_non_empty("user_id", user_id)
        clean_session = _validate_non_empty("session_id", session_id)
        clean_message = _validate_non_empty("message_id", message_id)
        status = "failed" if error is not None else "completed"
        now = _utc_now()

        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE memory_extraction_log
                SET status = ?, error = ?, updated_at = ?
                WHERE user_id = ? AND session_id = ? AND message_id = ?
                """,
                (status, error, now, clean_user, clean_session, clean_message),
            )
            if cursor.rowcount == 0:
                conn.execute(
                    """
                    INSERT INTO memory_extraction_log (
                        user_id, session_id, message_id,
                        status, attempts, error, updated_at
                    )
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                    """,
                    (clean_user, clean_session, clean_message, status, error, now),
                )

    def get_extraction_status(
        self,
        user_id: str,
        session_id: str,
        message_id: str,
    ) -> dict | None:
        """Return the extraction record for a specific user, session and message."""
        clean_user = _validate_non_empty("user_id", user_id)
        clean_session = _validate_non_empty("session_id", session_id)
        clean_message = _validate_non_empty("message_id", message_id)

        with transaction(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT user_id, session_id, message_id,
                       status, attempts, error, updated_at
                FROM memory_extraction_log
                WHERE user_id = ? AND session_id = ? AND message_id = ?
                """,
                (clean_user, clean_session, clean_message),
            ).fetchone()
        return dict(row) if row is not None else None
