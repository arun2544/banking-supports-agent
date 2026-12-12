from . import guard
from .config import cfg
from .embeddings import get_embedder
from .knowledge import SAMPLE_FAQ
from .llm import get_llm
from .manager import MemoryManager
from .observability import traced
from .store import MemoryStore
from .tool_log import ToolLog
from .utils import latest_human_text
from .vectorstore import SQLiteVectorStore

"""AgentMemory = the banking version of the notebook's MemoryManager.

 type            | store                              | scope  | written by
 ----------------|------------------------------------|--------|------------------------------
 conversational  | LangGraph checkpointer (state)     | thread | the graph
 summary         | SQLiteVectorStore summary_memory   | user   | summarize_node (+expand tool)
 knowledge base  | SQLiteVectorStore kb_memory        | global | operators only
 tool log        | SQL table tool_log                 | user   | offload node (big outputs only)
 profile/episodic| MemoryManager + MemoryStore        | user   | extractor + guard + reconciler
"""
import json
import logging
import uuid
from datetime import datetime

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage












log = logging.getLogger("memory")


class AgentMemory:
    def __init__(self, db_path: str | None = None, embedder=None, llm=None, core: MemoryManager | None = None):
        self.db_path = db_path or cfg.MEMORY_DB_PATH
        emb = embedder or get_embedder()
        self._llm = llm
        self.core = core or MemoryManager(MemoryStore(self.db_path))
        self.knowledge = SQLiteVectorStore("kb_memory", emb, self.db_path, scope="global")
        self.summary = SQLiteVectorStore("summary_memory", emb, self.db_path, scope="user")
        self.tool_log = ToolLog(self.db_path)

    @property
    def llm(self):

        return self._llm or get_llm()

    # ---------------- knowledge base (global, curated) ----------------
    def seed_knowledge_base(self, docs=None):
        docs = docs or SAMPLE_FAQ
        for d in docs:
            self.knowledge.delete(filter={"id": d["id"]})
            self.knowledge.add_texts([f"{d['title']}: {d['text']}"], [{"id": d["id"], "title": d["title"]}])

    def read_knowledge_base(self, query: str, k: int = cfg.KB_TOP_K) -> str:
        docs = self.knowledge.similarity_search(query, k=k)
        body = "\n".join(f"- {d.page_content}" for d in docs) or "(nothing relevant)"
        return ("## Knowledge Base Memory\n### Purpose: Official bank FAQs and policy explanations.\n"
                "### When to use: Ground general 'how/why/what does X mean' answers here. It holds NO customer data; "
                "account facts always come from tools.\n\n" + body)


    # ---------------- summary (compaction archive + just-in-time expand) ----------------
    def write_summary(self, user_id, thread_id, summary: str, description: str, full_content: str) -> str:
        sid = uuid.uuid4().hex[:8]
        if not guard.is_safe_to_store(description)[0]:
            description = "Earlier part of this conversation"
        self.summary.add_texts([f"{sid}: {description}"],
                               [{"id": sid, "thread_id": str(thread_id), "summary": summary,
                                 "description": description, "full_content": full_content}],
                               user_id=user_id, ttl_days=cfg.SUMMARY_TTL_DAYS)
        return sid

    def read_summary_context(self, user_id, thread_id, query: str, k: int = 10) -> str:
        docs = self.summary.similarity_search(query or "summary", k=k, filter={"thread_id": str(thread_id)}, user_id=user_id)
        if not docs:
            return "## Summary Memory\nNo summaries available."
        lines = ["## Summary Memory",
                 "### Purpose: Compressed snapshots of older turns of THIS conversation.",
                 "### When to use: Lightweight pointers only. Call expand_summary(summary_id) just-in-time when you need",
                 "### detail from one; do not expand them all.", ""]
        lines += [f"  - [ID: {d.metadata['id']}] {d.metadata['description']}" for d in docs]
        return "\n".join(lines)

    def expand_summary(self, user_id, summary_id: str) -> str:
        docs = self.summary.similarity_search(summary_id, k=1, filter={"id": summary_id}, user_id=user_id)  # ownership enforced
        if not docs:
            return f"Summary {summary_id} not found."
        m = docs[0].metadata
        return f"Summary:\n{m['summary']}\n\nOriginal messages:\n{m['full_content'][:6000]}"

    # ---------------- tool log ----------------
    def offload_tool_output(self, user_id, thread_id, tool_call_id, tool_name, tool_args, output) -> str:
        lid = self.tool_log.write(user_id, thread_id, tool_call_id, tool_name, tool_args, output)
        return ToolLog.compact_ref(lid, tool_name, output)

    def read_tool_log(self, user_id, log_id: str) -> str:
        r = self.tool_log.read(user_id, log_id)
        return r["tool_output"] if r else f"Tool log {log_id} not found or expired."

    # ---------------- context assembly (programmatic) ----------------
    @traced("memory.build_context")
    def build_context(self, user_id, thread_id, query: str) -> str:
        return "\n\n".join([
            f"# Question\n{query}",
            self.core.build_context(user_id, query),            # profile + relevant episodic (+ service rules)
            self.read_knowledge_base(query),
            self.read_summary_context(user_id, thread_id, query),
        ])

    # ---------------- post-turn writes (run in background) ----------------

    @traced("memory.remember_turn")
    def remember_turn(self, user_id, session_id, messages):
        try:
            res = self.core.remember_turn(user_id, session_id, messages)       # profile / episodic
            q = latest_human_text(messages)
            return res
        except Exception:
            log.exception("remember_turn failed")
            return []

    # ---------------- lifecycle ----------------
    def maintenance(self):
        self.core.maintenance()
        for s in (self.summary,):
            s.purge_expired()
        self.tool_log.purge()

    def forget_user(self, user_id) -> dict:
        return {"memories": self.core.store.forget_all(user_id),
                "summaries": self.summary.delete(user_id),
                "tool_logs": self.tool_log.forget_user(user_id)}


#==============================================================================
