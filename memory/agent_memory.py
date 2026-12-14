"""Compatibility facade connecting the banking agent to memory_core."""

import json
import logging
import os
import uuid
from datetime import datetime, timedelta, timezone

from memory_core import MemoryManager as CoreMemoryManager
from memory_core import MemoryExtractor, MemoryRetriever
from memory_core.db import transaction

from .config import cfg
from .guard import is_safe_to_store
from .llm import get_llm
from .observability import traced
from .tool_log import ToolLog

log = logging.getLogger("memory")


class AgentMemory:
    def __init__(self, db_path=None, embedder=None, llm=None, core=None):
        self.db_path = str(
            db_path
            or os.environ.get("BANKING_MEMORY_DB_PATH")
            or "memory_v2.db"
        )

        self.core = core or CoreMemoryManager(db_path=self.db_path)
        self.retriever = MemoryRetriever(self.core)
        self._llm = llm
        self.extractor = MemoryExtractor(self.core, self.llm)
        self.tool_log = ToolLog(self.db_path)

        self._init_summary_table()

    @property
    def llm(self):
        return self._llm or get_llm()

    def _init_summary_table(self):
        with transaction(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS conversation_summaries (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    thread_id TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    description TEXT NOT NULL,
                    full_content TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_summary_user_thread
                ON conversation_summaries(user_id, thread_id)
            """)

    # --------------------------------------------------
    # Summary archive: short-term conversation compaction
    # --------------------------------------------------

    def write_summary(
        self, user_id, thread_id, summary, description, full_content
    ):
        if not is_safe_to_store(description)[0]:
            description = "Earlier part of this conversation"

        summary_id = uuid.uuid4().hex[:8]
        now = datetime.now(timezone.utc)
        ttl_days = getattr(cfg, "SUMMARY_TTL_DAYS", 30)

        with transaction(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO conversation_summaries
                (id, user_id, thread_id, summary, description,
                 full_content, created_at, expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    summary_id,
                    user_id,
                    str(thread_id),
                    summary,
                    description,
                    full_content,
                    now.isoformat(),
                    (now + timedelta(days=ttl_days)).isoformat(),
                ),
            )

        return summary_id

    def read_summary_context(self, user_id, thread_id, query, k=10):
        now = datetime.now(timezone.utc).isoformat()

        with transaction(self.db_path) as conn:
            rows = conn.execute(
                """
                SELECT id, description
                FROM conversation_summaries
                WHERE user_id = ?
                  AND thread_id = ?
                  AND (expires_at IS NULL OR expires_at > ?)
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, str(thread_id), now, k),
            ).fetchall()

        if not rows:
            return "## Summary Memory\nNo summaries available."

        lines = ["## Summary Memory"]
        lines.extend(
            f"- [ID: {row['id']}] {row['description']}"
            for row in rows
        )
        return "\n".join(lines)

    def expand_summary(self, user_id, summary_id):
        now = datetime.now(timezone.utc).isoformat()

        with transaction(self.db_path) as conn:
            row = conn.execute(
                """
                SELECT summary, full_content
                FROM conversation_summaries
                WHERE id = ? AND user_id = ?
                  AND (expires_at IS NULL OR expires_at > ?)
                """,
                (summary_id, user_id, now),
            ).fetchone()

        if not row:
            return f"Summary {summary_id} not found."

        return (
            f"Summary:\n{row['summary']}\n\n"
            f"Original messages:\n{row['full_content'][:6000]}"
        )

    # --------------------------------------------------
    # Tool output archive
    # --------------------------------------------------

    def offload_tool_output(
        self, user_id, thread_id, tool_call_id,
        tool_name, tool_args, output
    ):
        log_id = self.tool_log.write(
            user_id, thread_id, tool_call_id,
            tool_name, tool_args, output
        )
        return ToolLog.compact_ref(log_id, tool_name, output)

    def read_tool_log(self, user_id, log_id):
        result = self.tool_log.read(user_id, log_id)
        return (
            result["tool_output"]
            if result
            else f"Tool log {log_id} not found or expired."
        )

    # --------------------------------------------------
    # Context retrieval
    # --------------------------------------------------

    @traced("memory.build_context")
    def build_context(self, user_id, thread_id, query):
        context = self.retriever.build_context(
            user_id=user_id,
            query=query,
            recent_messages=[],
            session_id=str(thread_id),
        )

        return "\n\n".join([
            "# Question\n" + query,
            self.retriever.format_context(context),
            self.read_summary_context(user_id, thread_id, query),
        ])

    # --------------------------------------------------
    # Post-turn extraction
    # --------------------------------------------------

    @traced("memory.remember_turn")
    def remember_turn(self, user_id, session_id, messages):
        results = []

        for message in messages:
            if getattr(message, "type", None) != "human":
                continue

            content = getattr(message, "content", "")
            message_id = getattr(message, "id", None)

            if not isinstance(content, str) or not content.strip():
                continue

            if not message_id:
                message_id = f"msg_{uuid.uuid4().hex}"

            try:
                result = self.extractor.process_message(
                    user_id=user_id,
                    session_id=session_id,
                    message_id=message_id,
                    message=content,
                )
                results.append(result)
            except Exception:
                log.exception(
                    "Memory extraction failed for user %s, message %s",
                    user_id,
                    message_id,
                )

        return results

    # --------------------------------------------------
    # Lifecycle
    # --------------------------------------------------

    def maintenance(self):
        now = datetime.now(timezone.utc).isoformat()

        with transaction(self.db_path) as conn:
            conn.execute(
                """
                DELETE FROM conversation_summaries
                WHERE expires_at IS NOT NULL AND expires_at <= ?
                """,
                (now,),
            )

        self.tool_log.purge()

    def forget_user(self, user_id):
        with transaction(self.db_path) as conn:
            counts = {}

            for table in (
                "semantic_memories",
                "episodic_memories",
                "memory_extraction_log",
                "conversation_summaries",
            ):
                cursor = conn.execute(
                    f"DELETE FROM {table} WHERE user_id = ?",
                    (user_id,),
                )
                counts[table] = cursor.rowcount

        counts["tool_logs"] = self.tool_log.forget_user(user_id)
        return counts
