"""Approved procedural memory backed by the unified MemoryStore."""

import json

from .store import MemoryStore


class ProceduralMemory:
    def __init__(self, db_path=None, store=None):
        self.store = store or MemoryStore(db_path=db_path)

    def create(
        self, procedure_id, trigger_text, steps,
        required_tools=None, scope="global", approved=False
    ):
        if not approved:
            raise PermissionError("Procedure approval is required")
        if not procedure_id or not trigger_text or not steps:
            raise ValueError("procedure_id, trigger_text and steps are required")

        content = json.dumps({
            "trigger_text": trigger_text,
            "steps": steps,
            "required_tools": required_tools or [],
            "scope": scope,
            "approved": True,
        })

        return self.store.upsert_keyed(
            user_id="__procedures__",
            type="procedural",
            key=procedure_id,
            content=content,
            importance=1.0,
            confidence=1.0,
            source="approved_procedure",
        )

    def read(self, procedure_id, scope=None):
        record = self.store.get_by_key(
            "__procedures__", "procedural", procedure_id
        )
        if not record:
            return None

        data = json.loads(record["content"])
        if scope is not None and data.get("scope") not in (scope, "global"):
            return None

        return {"id": procedure_id, **data}

    def search(self, query, scope=None, limit=10):
        records = self.store.list_active(
            "__procedures__", types=["procedural"]
        )
        terms = str(query or "").casefold().split()
        results = []

        for record in records:
            data = json.loads(record["content"])
            if scope is not None and data.get("scope") not in (scope, "global"):
                continue

            searchable = (
                data.get("trigger_text", "") + " " +
                " ".join(data.get("steps", []))
            ).casefold()

            if all(term in searchable for term in terms):
                results.append({"id": record["key"], **data})

        return results[:limit]

    def update(
        self, procedure_id, trigger_text, steps,
        required_tools=None, scope="global", approved=False
    ):
        if not approved:
            raise PermissionError("Procedure approval is required")
        if not self.read(procedure_id):
            return None

        content = json.dumps({
            "trigger_text": trigger_text,
            "steps": steps,
            "required_tools": required_tools or [],
            "scope": scope,
            "approved": True,
        })

        return self.store.upsert_keyed(
            user_id="__procedures__",
            type="procedural",
            key=procedure_id,
            content=content,
            importance=1.0,
            confidence=1.0,
            source="approved_procedure",
        )

    def delete(self, procedure_id, approved=False):
        if not approved:
            raise PermissionError("Procedure approval is required")

        record = self.read(procedure_id)
        if not record:
            return False

        existing = self.store.get_by_key(
            "__procedures__", "procedural", procedure_id
        )
        return self.store.soft_delete("__procedures__", existing["id"])
