"""Semantic memory operations backed by the unified MemoryStore."""

from .store import MemoryStore


class SemanticMemory:
    def __init__(self, store=None):
        self.store = store or MemoryStore()

    def create(self, user_id, key, value, source=None):
        if not user_id or not key or not value:
            raise ValueError("user_id, key and value are required")

        status, memory_id = self.store.upsert_keyed(
            user_id=user_id,
            type="semantic",
            key=key,
            content=str(value),
            source=source,
            importance=0.8,
            confidence=1.0,
        )
        return {"status": status, "id": memory_id}

    def read(self, user_id, key):
        return self.store.get_by_key(user_id, "semantic", key)

    def update(self, user_id, key, value):
        if not value:
            raise ValueError("value is required")

        existing = self.read(user_id, key)
        if not existing:
            return None

        return self.store.update_content(
            user_id, existing["id"], str(value)
        )

    def delete(self, user_id, key):
        existing = self.read(user_id, key)
        if not existing:
            return False

        return self.store.soft_delete(user_id, existing["id"])
