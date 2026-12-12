
"""MemoryManager: the single facade for long-term memory."""

import logging
import re

from . import retrieval, guard
from .config import cfg
from .store import MemoryStore
from .utils import latest_human_text
from .extractor import extract_candidates
from .llm import get_llm

log = logging.getLogger("memory")

_TRIVIAL = {
    "hi", "hello", "hey", "thanks", "thank you",
    "ok", "okay", "bye", "yes", "no",
}


def _key(k: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", k.strip().lower()).strip("_")


def _get_delete_key(text: str) -> str | None:
    """Identify natural-language requests to forget a known preference."""
    text = text.lower()

    delete_words = (
        "forget",
        "delete",
        "remove",
        "clear",
        "don't remember",
        "do not remember",
        "stop remembering",
        "no longer remember",
    )

    if not any(word in text for word in delete_words):
        return None

    # Map natural language to the stored memory key.
    if "language" in text:
        return "preferred_language"

    return None


class MemoryManager:
    def __init__(self, store: MemoryStore | None = None, extractor=None):
        self.store = store or MemoryStore()
        self._extractor = extractor

    # ---------- READ ----------

    def build_context(self, user_id: str, query: str) -> str:
        core, episodic = retrieval.retrieve(self.store, user_id, query)
        return retrieval.format_block(core, episodic)

    # ---------- WRITE ----------

    @staticmethod
    def should_extract(messages) -> bool:
        text = latest_human_text(messages).strip().lower()
        return len(text.split()) >= 4 and text not in _TRIVIAL

    def remember_turn(
        self,
        user_id: str,
        session_id: str,
        messages,
    ) -> list[tuple[str, str]]:
        """Extract, add, update, or delete memories."""
        try:
            text = latest_human_text(messages)

            # Handle natural-language deletion requests first.
            delete_key = _get_delete_key(text)

            if delete_key:
                count = self.store.delete_by_key(
                    user_id,
                    delete_key,
                    "user_request",
                )

                log.info(
                    "Deleted %s memories for key %s",
                    count,
                    delete_key,
                )

                return [
                    ("DELETE" if count else "NOOP", delete_key)
                ]

            if not self.should_extract(messages):
                return []

            if self._extractor is None:
                self._extractor = extract_candidates

            results = []

            for candidate in self._extractor(messages):
                action = self.apply(
                    user_id,
                    candidate,
                    source=f"session:{session_id}",
                )
                results.append((action, candidate.content))

            return results

        except Exception:
            log.exception("memory write failed")
            return []

    def apply(self, user_id: str, c, source: str = "") -> str:
        """Reconcile one candidate: ADD / UPDATE / NOOP / DELETE / SKIP."""

        if c.action == "delete":
            if not c.key:
                return "SKIP"

            count = self.store.delete_by_key(
                user_id,
                _key(c.key),
                "user_request",
            )

            return "DELETE" if count else "NOOP"

        ok, reason = guard.is_safe_to_store(c.content)

        if not ok or c.importance < cfg.MIN_IMPORTANCE_TO_STORE:
            log.info(
                "Memory skipped: %s",
                reason if not ok else "low_importance",
            )
            return "SKIP"

        ttl = (
            c.ttl_days
            if c.ttl_days is not None
            else (
                cfg.EPISODIC_TTL_DAYS
                if c.type == "episodic"
                else None
            )
        )

        kwargs = {
            "tags": c.tags,
            "importance": c.importance,
            "source": source,
            "ttl_days": ttl,
        }

        if c.type in ("semantic", "procedural") and c.key:
            action, _ = self.store.upsert_keyed(
                user_id,
                c.type,
                _key(c.key),
                c.content,
                **kwargs,
            )
            return action

        # Keyless / episodic: near-duplicate check.
        new_tokens = retrieval.tokens(c.content)

        for memory in self.store.list_active(user_id, [c.type]):
            old_tokens = retrieval.tokens(memory["content"])

            if (
                new_tokens
                and old_tokens
                and len(new_tokens & old_tokens)
                / len(new_tokens | old_tokens) >= 0.7
            ):
                self.store.touch([memory["id"]])
                return "NOOP"

        self.store.add(
            user_id,
            c.type,
            c.content,
            **kwargs,
        )

        return "ADD"

    # ---------- MAINTENANCE ----------

    def maintenance(self):
        self.store.purge()

        for user_id in self.store.all_user_ids():
            memories = self.store.list_active(user_id)

            for memory in memories:
                if (
                    memory["type"] == "episodic"
                    and retrieval._age_days(memory["created_at"])
                    > cfg.DECAY_ARCHIVE_AGE_DAYS
                    and retrieval.value_score(memory)
                    < cfg.DECAY_ARCHIVE_SCORE
                ):
                    self.store.soft_delete(
                        user_id,
                        memory["id"],
                        "decayed",
                    )

            try:
                self.consolidate_episodic(user_id)
            except Exception:
                log.exception("consolidation failed")

        for user_id in self.store.users_over_capacity(
            cfg.MAX_MEMORIES_PER_USER
        ):
            memories = sorted(
                self.store.list_active(user_id),
                key=retrieval.value_score,
            )

            excess = len(memories) - cfg.MAX_MEMORIES_PER_USER

            for memory in memories[:excess]:
                self.store.soft_delete(
                    user_id,
                    memory["id"],
                    "capacity",
                )

    def consolidate_episodic(self, user_id: str):
        """Merge older episodic memories into one semantic summary."""

        old = [
            memory
            for memory in self.store.list_active(
                user_id,
                ["episodic"],
            )
            if retrieval._age_days(memory["created_at"])
            > cfg.CONSOLIDATE_OLDER_THAN_DAYS
        ]

        if len(old) < cfg.CONSOLIDATE_MIN_COUNT:
            return

        from langchain_core.messages import HumanMessage, SystemMessage

        bullets = "\n".join(
            f"- {memory['content']}" for memory in old
        )

        summary = get_llm().invoke([
            SystemMessage(
                content=(
                    "Summarize these past banking-support interactions "
                    "into ONE sentence about recurring topics. "
                    "No numbers, amounts or account details."
                )
            ),
            HumanMessage(content=bullets),
        ]).content.strip()

        ok, _ = guard.is_safe_to_store(summary)

        if not ok:
            return

        self.store.upsert_keyed(
            user_id,
            "semantic",
            "support_history_summary",
            summary,
            importance=0.5,
            tags=["history"],
            source="consolidation",
        )

        for memory in old:
            self.store.soft_delete(
                user_id,
                memory["id"],
                "consolidated",
            )
