"""Procedural memory store for versioned, approved support workflows."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from .db import init_db, transaction

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_non_empty(name: str, value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string.")
    return value.strip()


def _validate_str_list(name: str, items: list[str] | None, *, allow_empty: bool) -> list[str]:
    if items is None:
        if allow_empty:
            return []
        raise ValueError(f"{name} must not be empty.")
    if not isinstance(items, list):
        raise ValueError(f"{name} must be a list of strings.")
    cleaned = []
    for item in items:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"All entries in {name} must be non-empty strings.")
        cleaned.append(item.strip())
    if not allow_empty and not cleaned:
        raise ValueError(f"{name} must contain at least one entry.")
    return cleaned


def _row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "version": row["version"],
        "scope": row["scope"],
        "trigger_text": row["trigger_text"],
        "steps": json.loads(row["steps_json"] or "[]"),
        "required_tools": json.loads(row["required_tools_json"] or "[]"),
        "is_active": bool(row["is_active"]),
        "updated_at": row["updated_at"],
    }


class ProceduralMemory:
    """Approved, versioned workflow store backed by SQLite."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def create(
        self,
        procedure_id: str,
        trigger_text: str,
        steps: list[str],
        required_tools: list[str] | None = None,
        scope: str = "banking_support",
        approved: bool = False,
    ) -> str:
        """Insert version 1 of an approved procedure and return its ID."""
        if not approved:
            raise PermissionError("Procedural memory creation requires explicit approval.")

        clean_id = _validate_non_empty("procedure_id", procedure_id)
        clean_trigger = _validate_non_empty("trigger_text", trigger_text)
        clean_scope = _validate_non_empty("scope", scope)
        clean_steps = _validate_str_list("steps", steps, allow_empty=False)
        clean_tools = _validate_str_list("required_tools", required_tools, allow_empty=True)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            existing = conn.execute(
                "SELECT 1 FROM procedural_memories WHERE id = ? LIMIT 1",
                (clean_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(f"Procedure '{clean_id}' already exists; use update().")

            conn.execute(
                """
                INSERT INTO procedural_memories (
                    id, version, scope, trigger_text, steps_json,
                    required_tools_json, is_active, updated_at
                )
                VALUES (?, 1, ?, ?, ?, ?, 1, ?)
                """,
                (
                    clean_id,
                    clean_scope,
                    clean_trigger,
                    json.dumps(clean_steps),
                    json.dumps(clean_tools),
                    now,
                ),
            )
        return clean_id

    def read(
        self,
        procedure_id: str | None = None,
        scope: str = "banking_support",
    ) -> list[dict]:
        """Return latest active procedure(s) with JSON fields decoded into lists."""
        clean_scope = _validate_non_empty("scope", scope)
        with transaction(self.db_path) as conn:
            if procedure_id is not None:
                clean_id = _validate_non_empty("procedure_id", procedure_id)
                rows = conn.execute(
                    """
                    SELECT id, version, scope, trigger_text, steps_json,
                           required_tools_json, is_active, updated_at
                    FROM procedural_memories
                    WHERE id = ? AND scope = ? AND is_active = 1
                    ORDER BY version DESC
                    LIMIT 1
                    """,
                    (clean_id, clean_scope),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT p.id, p.version, p.scope, p.trigger_text, p.steps_json,
                           p.required_tools_json, p.is_active, p.updated_at
                    FROM procedural_memories p
                    INNER JOIN (
                        SELECT id, MAX(version) AS max_version
                        FROM procedural_memories
                        WHERE scope = ? AND is_active = 1
                        GROUP BY id
                    ) latest
                    ON p.id = latest.id AND p.version = latest.max_version
                    WHERE p.scope = ? AND p.is_active = 1
                    ORDER BY p.updated_at DESC, p.id ASC
                    """,
                    (clean_scope, clean_scope),
                ).fetchall()
        return [_row_to_dict(row) for row in rows]

    def search(
        self,
        query: str,
        scope: str = "banking_support",
        limit: int = 3,
    ) -> list[dict]:
        """Return active procedures whose trigger_text matches query keywords."""
        if limit <= 0 or not isinstance(query, str) or not query.strip():
            return []

        tokens = set(t.lower() for t in _TOKEN_RE.findall(query))
        if not tokens:
            return []

        procedures = self.read(scope=scope)
        scored: list[tuple[int, str, dict]] = []
        for proc in procedures:
            trigger_tokens = set(t.lower() for t in _TOKEN_RE.findall(proc["trigger_text"]))
            overlap = len(tokens & trigger_tokens)
            if overlap > 0:
                scored.append((overlap, proc["updated_at"] or "", proc))

        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [item[2] for item in scored[:limit]]

    def update(
        self,
        procedure_id: str,
        trigger_text: str,
        steps: list[str],
        required_tools: list[str] | None = None,
        scope: str = "banking_support",
        approved: bool = False,
    ) -> int:
        """Create a new approved version of a procedure and deactivate previous active ones."""
        if not approved:
            raise PermissionError("Procedural memory update requires explicit approval.")

        clean_id = _validate_non_empty("procedure_id", procedure_id)
        clean_trigger = _validate_non_empty("trigger_text", trigger_text)
        clean_scope = _validate_non_empty("scope", scope)
        clean_steps = _validate_str_list("steps", steps, allow_empty=False)
        clean_tools = _validate_str_list("required_tools", required_tools, allow_empty=True)
        now = _utc_now()

        with transaction(self.db_path) as conn:
            row = conn.execute(
                "SELECT MAX(version) AS max_version FROM procedural_memories WHERE id = ?",
                (clean_id,),
            ).fetchone()
            if row is None or row["max_version"] is None:
                raise ValueError(f"Procedure '{clean_id}' does not exist.")

            new_version = int(row["max_version"]) + 1
            conn.execute(
                """
                UPDATE procedural_memories
                SET is_active = 0, updated_at = ?
                WHERE id = ? AND is_active = 1
                """,
                (now, clean_id),
            )
            conn.execute(
                """
                INSERT INTO procedural_memories (
                    id, version, scope, trigger_text, steps_json,
                    required_tools_json, is_active, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    clean_id,
                    new_version,
                    clean_scope,
                    clean_trigger,
                    json.dumps(clean_steps),
                    json.dumps(clean_tools),
                    now,
                ),
            )
        return new_version

    def delete(self, procedure_id: str, approved: bool = False) -> bool:
        """Deactivate all active versions of an approved procedure."""
        if not approved:
            raise PermissionError("Procedural memory deletion requires explicit approval.")

        clean_id = _validate_non_empty("procedure_id", procedure_id)
        now = _utc_now()
        with transaction(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE procedural_memories
                SET is_active = 0, updated_at = ?
                WHERE id = ? AND is_active = 1
                """,
                (now, clean_id),
            )
            return cursor.rowcount > 0
