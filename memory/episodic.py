"""Episodic memory operations backed by the unified MemoryStore."""

from .store import MemoryStore


class EpisodicMemory:
    def __init__(self, db_path=None, store=None):
        self.store = store or MemoryStore(db_path=db_path)

    def create(
        self, user_id, session_id, source_message_id, event, importance=0.5
    ):
        if not user_id or not event or not str(event).strip():
            raise ValueError("user_id and event are required")

        return self.store.add(
            user_id=user_id,
            type="episodic",
            content=str(event).strip(),
            tags=[f"session:{session_id or 'default'}"],
            importance=importance,
            confidence=1.0,
            source=source_message_id,
        )

    def read(self, user_id, limit=20, session_id=None):
        records = self.store.list_active(user_id, types=["episodic"])

        if session_id is not None:
            expected = f"session:{session_id}"
            records = [
                item for item in records
                if expected in item.get("tags", [])
            ]

        return records[:limit]

    def search(self, user_id, query, limit=10):
        if not query or not str(query).strip():
            return []

        terms = str(query).casefold().split()
        records = self.store.list_active(user_id, types=["episodic"])

        matches = [
            item for item in records
            if all(term in item.get("content", "").casefold()
                   for term in terms)
        ]
        return matches[:limit]

    def update(self, user_id, episode_id, event, importance=None):
        if not event or not str(event).strip():
            raise ValueError("event is required")

        updated = self.store.update_content(
            user_id, episode_id, str(event).strip()
        )

        if updated and importance is not None:
            self.store.update_importance(
                user_id, episode_id, importance
            )

        return updated

    def delete(self, user_id, episode_id):
        return self.store.soft_delete(user_id, episode_id)
