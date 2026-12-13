
"""MemoryManager: the single facade for long-term memory.

Responsibilities:
- Retrieve relevant long-term memories.
- Extract memories only from unprocessed messages.
- Track processed messages using timestamps and IDs.
- Advance extraction checkpoints only after successful processing.
- Reconcile, update, and delete memories.
"""

import logging
import re

from datetime import datetime, timezone

from . import retrieval, guard
from .config import cfg
from .store import MemoryStore
from .extractor import extract_candidates
from .llm import get_llm


log = logging.getLogger("memory")


_TRIVIAL = {
    "hi", "hello", "hey", "thanks", "thank you",
    "ok", "okay", "bye", "yes", "no",
}


def _key(k: str) -> str:
    return re.sub(
        r"[^a-z0-9]+", "_", k.strip().lower()
    ).strip("_")


def _get_delete_key(text: str) -> str | None:
    """Identify natural-language deletion requests."""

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

    if "language" in text:
        return "preferred_language"

    return None


# ============================================================
# MESSAGE METADATA
# ============================================================

def _message_metadata(message) -> tuple[str, str]:
    """Return a stable message ID and normalized UTC timestamp."""

    if isinstance(message, dict):
        metadata = message.get("additional_kwargs", {}) or {}

        message_id = (
            message.get("id")
            or message.get("message_id")
            or metadata.get("message_id")
        )

        created_at = (
            message.get("created_at")
            or metadata.get("created_at")
        )

    else:
        metadata = getattr(
            message, "additional_kwargs", {}
        ) or {}

        message_id = (
            getattr(message, "id", None)
            or metadata.get("message_id")
        )

        created_at = (
            getattr(message, "created_at", None)
            or metadata.get("created_at")
        )

    if not message_id or not created_at:
        raise ValueError(
            "Every message needs a stable ID and created_at timestamp."
        )

    if isinstance(created_at, datetime):
        dt = created_at
    else:
        dt = datetime.fromisoformat(
            str(created_at).replace("Z", "+00:00")
        )

    if dt.tzinfo is None:
        raise ValueError(
            "Message timestamps must include a timezone."
        )

    timestamp = dt.astimezone(timezone.utc).isoformat(
        timespec="microseconds"
    )

    return str(message_id), timestamp


def _cursor_key(message):
    """Create an ordering cursor for a message."""

    message_id, timestamp = _message_metadata(message)

    return timestamp, message_id


# ============================================================
# MESSAGE DEDUPLICATION
# ============================================================

def get_unprocessed_messages(messages, checkpoint):
    """Return only messages newer than the saved checkpoint.

    Messages are ordered by:
        1. UTC timestamp
        2. Stable message ID

    The message ID breaks ties when timestamps are identical.
    """

    if not messages:
        return []

    ordered = sorted(messages, key=_cursor_key)

    if not checkpoint:
        return ordered

    last_cursor = (
        checkpoint["last_extracted_at"],
        checkpoint["last_message_id"],
    )

    return [
        message
        for message in ordered
        if _cursor_key(message) > last_cursor
    ]


def _human_texts(messages):
    """Extract text from human messages only."""

    from langchain_core.messages import HumanMessage

    texts = []

    for message in messages:

        if isinstance(message, dict):
            role = message.get("role", "")
            content = message.get("content", "")

            if role in ("user", "human"):
                texts.append(str(content))

        elif isinstance(message, HumanMessage):
            texts.append(str(message.content))

    return texts


# ============================================================
# MEMORY MANAGER
# ============================================================

class MemoryManager:

    def __init__(
        self,
        store: MemoryStore | None = None,
        extractor=None,
    ):
        self.store = store or MemoryStore()
        self._extractor = extractor

    # ========================================================
    # READ
    # ========================================================

    def build_context(
        self,
        user_id: str,
        query: str,
    ) -> str:
        """Retrieve relevant long-term memories."""

        core, episodic = retrieval.retrieve(
            self.store,
            user_id,
            query,
        )

        return retrieval.format_block(core, episodic)

    # ========================================================
    # EXTRACTION
    # ========================================================

    @staticmethod
    def should_extract(messages) -> bool:
        """Check whether the batch contains useful user information."""

        for text in _human_texts(messages):

            cleaned = text.strip().lower()

            if (
                len(cleaned.split()) >= 4
                and cleaned not in _TRIVIAL
            ):
                return True

        return False

    def remember_turn(
        self,
        user_id: str,
        session_id: str,
        messages,
    ) -> list[tuple[str, str]]:
        """Extract and store memories from unprocessed messages.

        Workflow:
        1. Read the previous extraction checkpoint.
        2. Filter already-processed messages.
        3. Process explicit deletion requests.
        4. Extract candidates from only the new batch.
        5. Store or reconcile candidates.
        6. Advance the checkpoint after successful processing.

        If extraction or processing fails, the checkpoint is not
        advanced, allowing the batch to be retried.
        """

        try:

            if not messages:
                return []

            # STEP 1: Read the previous checkpoint.

            checkpoint = self.store.get_extraction_checkpoint(
                user_id,
                session_id,
            )

            # STEP 2: Filter already-processed messages.

            new_messages = get_unprocessed_messages(
                messages,
                checkpoint,
            )

            if not new_messages:
                log.debug(
                    "No new messages for user=%s session=%s",
                    user_id,
                    session_id,
                )
                return []

            log.info(
                "Processing %s new messages for user=%s session=%s",
                len(new_messages),
                user_id,
                session_id,
            )

            results = []

            # STEP 3: Process explicit deletion requests.

            for text in _human_texts(new_messages):

                delete_key = _get_delete_key(text)

                if delete_key:

                    count = self.store.delete_by_key(
                        user_id,
                        delete_key,
                        "user_request",
                    )

                    action = "DELETE" if count else "NOOP"

                    results.append(
                        (action, delete_key)
                    )

            # STEP 4: Extract candidate memories.

            if self.should_extract(new_messages):

                extractor = (
                    self._extractor
                    if self._extractor is not None
                    else extract_candidates
                )

                # Exceptions must propagate to the outer handler.
                # A failed extraction must not advance the checkpoint.

                candidates = extractor(new_messages)

                # STEP 5: Store or reconcile extracted memories.

                for candidate in candidates:

                    action = self.apply(
                        user_id,
                        candidate,
                        source=f"session:{session_id}",
                    )

                    results.append(
                        (action, candidate.content)
                    )

            # STEP 6: Advance checkpoint only after successful processing.

            last_message = new_messages[-1]

            message_id, timestamp = _message_metadata(
                last_message
            )

            self.store.update_extraction_checkpoint(
                user_id=user_id,
                session_id=session_id,
                message_id=message_id,
                extracted_at=timestamp,
            )

            log.info(
                "Extraction checkpoint updated: "
                "user=%s session=%s message=%s timestamp=%s",
                user_id,
                session_id,
                message_id,
                timestamp,
            )

            return results

        except Exception:

            log.exception(
                "Memory extraction failed for user=%s session=%s",
                user_id,
                session_id,
            )

            return []

    # ========================================================
    # MEMORY RECONCILIATION
    # ========================================================

    def apply(
        self,
        user_id: str,
        c,
        source: str = "",
    ) -> str:
        """Reconcile one candidate: ADD / UPDATE / NOOP / DELETE / SKIP."""

        # Explicit memory deletion.

        if c.action == "delete":

            if not c.key:
                return "SKIP"

            count = self.store.delete_by_key(
                user_id,
                _key(c.key),
                "user_request",
            )

            return "DELETE" if count else "NOOP"

        # Safety validation.

        ok, reason = guard.is_safe_to_store(c.content)

        if (
            not ok
            or c.importance < cfg.MIN_IMPORTANCE_TO_STORE
        ):

            log.info(
                "Memory skipped: %s",
                reason if not ok else "low_importance",
            )

            return "SKIP"

        # Determine memory expiration.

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

        # Keyed semantic and procedural memories.

        if c.type in ("semantic", "procedural") and c.key:

            action, _ = self.store.upsert_keyed(
                user_id,
                c.type,
                _key(c.key),
                c.content,
                **kwargs,
            )

            return action

        # Episodic / keyless near-duplicate detection.

        new_tokens = retrieval.tokens(c.content)

        for memory in self.store.list_active(
            user_id,
            [c.type],
        ):

            old_tokens = retrieval.tokens(
                memory["content"]
            )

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

    # ========================================================
    # MAINTENANCE
    # ========================================================

    def maintenance(self):

        self.store.purge()

        for user_id in self.store.all_user_ids():

            memories = self.store.list_active(user_id)

            for memory in memories:

                if (
                    memory["type"] == "episodic"
                    and retrieval._age_days(
                        memory["created_at"]
                    ) > cfg.DECAY_ARCHIVE_AGE_DAYS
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
                log.exception(
                    "Episodic consolidation failed for user=%s",
                    user_id,
                )

        # Enforce the memory capacity limit.

        for user_id in self.store.users_over_capacity(
            cfg.MAX_MEMORIES_PER_USER
        ):

            memories = sorted(
                self.store.list_active(user_id),
                key=retrieval.value_score,
            )

            excess = (
                len(memories) - cfg.MAX_MEMORIES_PER_USER
            )

            for memory in memories[:excess]:

                self.store.soft_delete(
                    user_id,
                    memory["id"],
                    "capacity",
                )

    # ========================================================
    # EPISODIC CONSOLIDATION
    # ========================================================

    def consolidate_episodic(self, user_id: str):
        """Merge older episodic memories into one semantic summary."""

        old = [
            memory
            for memory in self.store.list_active(
                user_id,
                ["episodic"],
            )
            if retrieval._age_days(
                memory["created_at"]
            ) > cfg.CONSOLIDATE_OLDER_THAN_DAYS
        ]

        if len(old) < cfg.CONSOLIDATE_MIN_COUNT:
            return

        from langchain_core.messages import (
            HumanMessage,
            SystemMessage,
        )

        bullets = "\n".join(
            f"- {memory['content']}"
            for memory in old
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
