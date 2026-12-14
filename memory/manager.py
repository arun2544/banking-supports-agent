
"""Coordinates long-term memory retrieval, extraction and maintenance."""

import logging
import re
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage, SystemMessage

from . import guard, retrieval
from .config import cfg
from .extractor import extract_candidates
from .llm import get_llm
from .store import MemoryStore

log = logging.getLogger("memory")

TRIVIAL = {
    "hi", "hello", "hey", "thanks", "thank you",
    "ok", "okay", "bye", "yes", "no",
}


def _key(value):
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def _get_delete_key(text):
    text = text.lower()
    requests = (
        "forget", "delete", "remove", "clear",
        "don't remember", "do not remember",
        "stop remembering", "no longer remember",
    )

    if any(word in text for word in requests) and "language" in text:
        return "preferred_language"

    return None


def _message_metadata(message):
    """Return a stable message ID and timezone-aware UTC timestamp."""

    if isinstance(message, dict):
        metadata = message.get("additional_kwargs") or {}
        message_id = (
            message.get("id")
            or message.get("message_id")
            or metadata.get("message_id")
        )
        created_at = message.get("created_at") or metadata.get("created_at")
    else:
        metadata = getattr(message, "additional_kwargs", {}) or {}
        message_id = getattr(message, "id", None) or metadata.get("message_id")
        created_at = (
            getattr(message, "created_at", None)
            or metadata.get("created_at")
        )

    if not message_id or not created_at:
        raise ValueError("Every message needs a stable ID and created_at timestamp.")

    dt = (
        created_at
        if isinstance(created_at, datetime)
        else datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
    )

    if dt.tzinfo is None:
        raise ValueError("Message timestamps must include a timezone.")

    timestamp = dt.astimezone(timezone.utc).isoformat(timespec="microseconds")
    return str(message_id), timestamp


def _cursor_key(message):
    message_id, timestamp = _message_metadata(message)
    return timestamp, message_id


def get_unprocessed_messages(messages, checkpoint):
    """Return messages newer than the saved timestamp and message ID."""

    ordered = sorted(messages or [], key=_cursor_key)

    if not checkpoint:
        return ordered

    cursor = (
        checkpoint["last_extracted_at"],
        checkpoint["last_message_id"],
    )

    return [message for message in ordered if _cursor_key(message) > cursor]


def _human_texts(messages):
    texts = []

    for message in messages:
        if isinstance(message, dict):
            if message.get("role") in ("user", "human"):
                texts.append(str(message.get("content", "")))
        elif isinstance(message, HumanMessage):
            texts.append(str(message.content))

    return texts


class MemoryManager:

    def __init__(self, store=None, extractor=None):
        self.store = store or MemoryStore()
        self._extractor = extractor

    def build_context(self, user_id, query):
        core, episodic = retrieval.retrieve(self.store, user_id, query)
        return retrieval.format_block(core, episodic)

    @staticmethod
    def should_extract(messages):
        return any(
            len(text.strip().split()) >= 4
            and text.strip().lower() not in TRIVIAL
            for text in _human_texts(messages)
        )

    def remember_turn(self, user_id, session_id, messages):
        """Process only new messages and checkpoint after successful processing."""

        try:
            if not messages:
                return []

            checkpoint = self.store.get_extraction_checkpoint(user_id, session_id)
            new_messages = get_unprocessed_messages(messages, checkpoint)

            if not new_messages:
                return []

            log.info(
                "Processing %s new messages for user=%s session=%s",
                len(new_messages), user_id, session_id,
            )

            results = []

            for text in _human_texts(new_messages):
                key = _get_delete_key(text)
                if key:
                    count = self.store.delete_by_key(user_id, key, "user_request")
                    results.append(("DELETE" if count else "NOOP", key))

            if self.should_extract(new_messages):
                extractor = (
                    self._extractor
                    if self._extractor is not None
                    else extract_candidates
                )

                for candidate in extractor(new_messages):
                    action = self.apply(
                        user_id, candidate, source=f"session:{session_id}"
                    )
                    results.append((action, candidate.content))

            message_id, timestamp = _message_metadata(new_messages[-1])

            self.store.update_extraction_checkpoint(
                user_id=user_id,
                session_id=session_id,
                message_id=message_id,
                extracted_at=timestamp,
            )

            log.info(
                "Checkpoint updated: user=%s session=%s message=%s",
                user_id, session_id, message_id,
            )

            return results

        except Exception:
            log.exception(
                "Memory extraction failed for user=%s session=%s",
                user_id, session_id,
            )
            return []

    def apply(self, user_id, c, source=""):
        """Store a candidate as ADD, UPDATE, NOOP, DELETE or SKIP."""

        if c.action == "delete":
            if not c.key:
                return "SKIP"

            count = self.store.delete_by_key(
                user_id, _key(c.key), "user_request"
            )
            return "DELETE" if count else "NOOP"

        safe, reason = guard.is_safe_to_store(c.content)

        if not safe or c.importance < cfg.MIN_IMPORTANCE_TO_STORE:
            log.info("Memory skipped: %s", reason if not safe else "low_importance")
            return "SKIP"

        ttl = c.ttl_days
        if ttl is None and c.type == "episodic":
            ttl = cfg.EPISODIC_TTL_DAYS

        options = {
            "tags": c.tags,
            "importance": c.importance,
            "source": source,
            "ttl_days": ttl,
        }

        if c.type in ("semantic", "procedural") and c.key:
            action, _ = self.store.upsert_keyed(
                user_id, c.type, _key(c.key), c.content, **options
            )
            return action

        new_tokens = retrieval.tokens(c.content)

        for memory in self.store.list_active(user_id, [c.type]):
            old_tokens = retrieval.tokens(memory["content"])

            if (
                new_tokens
                and old_tokens
                and len(new_tokens & old_tokens) / len(new_tokens | old_tokens) >= 0.7
            ):
                self.store.touch([memory["id"]], user_id=user_id)
                return "NOOP"

        self.store.add(user_id, c.type, c.content, **options)
        return "ADD"

    def maintenance(self):
        self.store.purge()

        for user_id in self.store.all_user_ids():
            for memory in self.store.list_active(user_id):
                if (
                    memory["type"] == "episodic"
                    and retrieval._age_days(memory["created_at"])
                    > cfg.DECAY_ARCHIVE_AGE_DAYS
                    and retrieval.value_score(memory) < cfg.DECAY_ARCHIVE_SCORE
                ):
                    self.store.soft_delete(user_id, memory["id"], "decayed")

            try:
                self.consolidate_episodic(user_id)
            except Exception:
                log.exception("Episodic consolidation failed for user=%s", user_id)

        for user_id in self.store.users_over_capacity(cfg.MAX_MEMORIES_PER_USER):
            memories = sorted(
                self.store.list_active(user_id),
                key=retrieval.value_score,
            )
            excess = len(memories) - cfg.MAX_MEMORIES_PER_USER

            for memory in memories[:excess]:
                self.store.soft_delete(user_id, memory["id"], "capacity")

    def consolidate_episodic(self, user_id):
        """Consolidate older episodic memories into a semantic summary."""

        old = [
            memory
            for memory in self.store.list_active(user_id, ["episodic"])
            if retrieval._age_days(memory["created_at"])
            > cfg.CONSOLIDATE_OLDER_THAN_DAYS
        ]

        if len(old) < cfg.CONSOLIDATE_MIN_COUNT:
            return

        bullets = "\n".join(f"- {memory['content']}" for memory in old)

        summary = get_llm().invoke([
            SystemMessage(content=(
                "Summarize these past banking-support interactions into "
                "ONE sentence about recurring topics. No numbers, amounts "
                "or account details."
            )),
            HumanMessage(content=bullets),
        ]).content.strip()

        safe, _ = guard.is_safe_to_store(summary)

        if not safe:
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
            self.store.soft_delete(user_id, memory["id"], "consolidated")
