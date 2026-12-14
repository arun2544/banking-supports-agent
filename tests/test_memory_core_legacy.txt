"""Comprehensive tests for the Banking Support Agent memory package."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from memory_core import (  # noqa: E402
    EpisodicMemory,
    MemoryDB,
    MemoryExtractor,
    MemoryManager,
    MemoryRetriever,
    ProceduralMemory,
    SemanticMemory,
)
from memory_core.db import get_connection, init_db, transaction  # noqa: E402
from memory_core.extractor import EpisodicItem, ExtractionResult, SemanticItem  # noqa: E402
from memory_core.short_term import (  # noqa: E402
    build_short_term_context,
    clear_thread,
    get_recent_messages,
    trim_messages,
)


def _db_file(tmp_path: Path) -> str:
    return str(tmp_path / "test_memory.db")


# ---------------------------------------------------------------------------
# 1. db.py & __init__.py
# ---------------------------------------------------------------------------


def test_import_does_not_create_default_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    import importlib
    import memory_core as mem_pkg

    importlib.reload(mem_pkg)
    assert not (tmp_path / "memory.db").exists()


def test_db_init_connection_and_rollback(tmp_path: Path) -> None:
    db_path = _db_file(tmp_path)
    db = MemoryDB(db_path)
    db.init_db()

    conn = get_connection(db_path)
    try:
        assert conn.row_factory is sqlite3.Row
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] >= 5000
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {
            "semantic_memories",
            "episodic_memories",
            "procedural_memories",
            "knowledge_base",
            "memory_extraction_log",
        }.issubset(tables)
    finally:
        conn.close()

    with pytest.raises(RuntimeError):
        with transaction(db_path) as conn:
            conn.execute(
                "INSERT INTO semantic_memories (user_id, key, value) VALUES (?, ?, ?)",
                ("u1", "preferred_language", "English"),
            )
            raise RuntimeError("force rollback")

    with db.transaction() as conn:
        count = conn.execute("SELECT COUNT(*) AS c FROM semantic_memories").fetchone()["c"]
        assert count == 0


# ---------------------------------------------------------------------------
# 2. semantic.py
# ---------------------------------------------------------------------------


def test_semantic_crud_upsert_and_scoping(tmp_path: Path) -> None:
    sem = SemanticMemory(_db_file(tmp_path))

    first_id = sem.create("u1", "preferred_language", "English", source_message_id="m1")
    same_id = sem.create("u1", "preferred_language", "Spanish", source_message_id="m2")
    assert first_id == same_id

    other_id = sem.create("u2", "preferred_language", "French")
    assert other_id != first_id

    u1_lang = sem.read("u1", key="preferred_language")
    assert len(u1_lang) == 1
    assert u1_lang[0]["value"] == "Spanish"
    assert u1_lang[0]["source_message_id"] == "m2"

    sem.create("u1", "timezone", "UTC")
    assert len(sem.read("u1")) == 2
    assert len(sem.read("u2")) == 1

    assert sem.update("u1", "timezone", "Asia/Kolkata") is True
    assert sem.update("u1", "missing_key", "val") is False
    assert sem.read("u1", key="timezone")[0]["value"] == "Asia/Kolkata"

    assert sem.delete("u1", "timezone") is True
    assert sem.delete("u1", "timezone") is False
    assert sem.delete("u2", "timezone") is False

    with pytest.raises(ValueError):
        sem.create("u1", "pin", "1234")
    with pytest.raises(ValueError):
        sem.create("u1", "preferred_language", "4111 1111 1111 1111")


# ---------------------------------------------------------------------------
# 3. episodic.py
# ---------------------------------------------------------------------------


def test_episodic_crud_dedup_and_search(tmp_path: Path) -> None:
    ep = EpisodicMemory(_db_file(tmp_path))

    id1 = ep.create("u1", "s1", "msg_1", "User reported a failed payment issue", importance=3)
    id1_dup = ep.create("u1", "s1", "msg_1", "User reported a failed payment issue", importance=3)
    id2 = ep.create("u1", "s1", "msg_1", "User requested callback on mobile", importance=2)
    ep.create("u2", "s2", "msg_2", "User reported a failed payment issue", importance=5)

    assert id1 == id1_dup
    assert id2 != id1

    recent_u1 = ep.read("u1", limit=10)
    assert len(recent_u1) == 2
    assert all(item["user_id"] == "u1" for item in recent_u1)
    assert all(item["created_at"] for item in recent_u1)

    ep.create("u1", "s2", "msg_3", "Card payment declined abroad", importance=5)
    matches = ep.search("u1", "payment", limit=5)
    assert len(matches) == 2
    assert matches[0]["importance"] == 5
    assert matches[1]["importance"] == 3

    assert ep.update("u1", id1, "User reported resolved payment issue", importance=4) is True
    assert ep.update("u2", id1, "Tamper attempt") is False

    assert ep.delete("u2", id1) is False
    assert ep.delete("u1", id1) is True
    assert ep.delete("u1", id1) is False


# ---------------------------------------------------------------------------
# 4. procedural.py
# ---------------------------------------------------------------------------


def test_procedural_approval_versioning_and_search(tmp_path: Path) -> None:
    proc = ProceduralMemory(_db_file(tmp_path))

    with pytest.raises(PermissionError):
        proc.create(
            "transaction_status",
            "User asks about transaction status",
            ["Authenticate user", "Retrieve transaction status"],
            ["transaction_lookup"],
            approved=False,
        )

    created_id = proc.create(
        "transaction_status",
        "User asks about transaction status",
        ["Authenticate user", "Retrieve transaction status", "Display result"],
        ["transaction_lookup"],
        approved=True,
    )
    assert created_id == "transaction_status"

    items = proc.read("transaction_status")
    assert len(items) == 1
    assert items[0]["version"] == 1
    assert items[0]["steps"] == [
        "Authenticate user",
        "Retrieve transaction status",
        "Display result",
    ]
    assert items[0]["required_tools"] == ["transaction_lookup"]

    with pytest.raises(PermissionError):
        proc.update(
            "transaction_status",
            "User asks about transaction status",
            ["Authenticate user", "Check ledger", "Display result"],
            approved=False,
        )

    v2 = proc.update(
        "transaction_status",
        "User asks about transaction status or transfer delay",
        ["Authenticate user", "Check transaction status", "Explain status"],
        ["transaction_lookup", "transfer_tracker"],
        approved=True,
    )
    assert v2 == 2
    latest = proc.read("transaction_status")
    assert len(latest) == 1
    assert latest[0]["version"] == 2

    hits = proc.search("Can you check my transaction status?")
    assert len(hits) == 1
    assert hits[0]["id"] == "transaction_status"

    with pytest.raises(PermissionError):
        proc.delete("transaction_status", approved=False)
    assert proc.delete("transaction_status", approved=True) is True
    assert proc.read("transaction_status") == []


# ---------------------------------------------------------------------------
# 5. short_term.py
# ---------------------------------------------------------------------------


def test_short_term_preserves_tool_pairs_and_clears_thread() -> None:
    m1 = HumanMessage(content="Hi")
    m2 = AIMessage(content="Hello!")
    m3 = HumanMessage(content="Check txn 123")
    m4 = AIMessage(
        content="",
        tool_calls=[{"name": "transaction_lookup", "args": {"id": "123"}, "id": "call_1"}],
    )
    m5 = ToolMessage(content='{"status": "settled"}', tool_call_id="call_1")
    m6 = AIMessage(content="Your transaction 123 is settled.")

    messages = [m1, m2, m3, m4, m5, m6]

    # Limit=3 cannot fit [m4, m5] (2) + [m6] (1) = 3, and includes m6 + [m4, m5] without splitting!
    recent = get_recent_messages(messages, limit=3)
    assert recent == [m4, m5, m6]

    # Limit=2 must NOT orphan m5 without m4; only [m6] fits cleanly!
    recent_two = get_recent_messages(messages, limit=2)
    assert recent_two == [m6]

    # Token trimming with list-based token counter
    trimmed = trim_messages(
        messages,
        max_messages=6,
        max_tokens=20,
        token_counter=lambda seq: sum(len(m.content) + 4 for m in seq),
    )
    assert all(not (isinstance(m, ToolMessage)) for m in trimmed) or m4 in trimmed

    assert build_short_term_context(messages, limit=4) == [m3, m4, m5, m6]

    # Checkpointer clear_thread using actual LangGraph InMemorySaver
    saver = InMemorySaver()
    cfg_a = {"configurable": {"thread_id": "thread-a", "checkpoint_ns": ""}}
    cfg_b = {"configurable": {"thread_id": "thread-b", "checkpoint_ns": ""}}
    checkpoint = {
        "v": 1,
        "id": "cp-1",
        "ts": "2026-12-14T10:00:00+00:00",
        "channel_values": {},
        "channel_versions": {},
        "versions_seen": {},
        "pending_sends": [],
    }
    saver.put(cfg_a, checkpoint, {"source": "input", "step": 1, "writes": {}}, {})
    saver.put(cfg_b, checkpoint, {"source": "input", "step": 1, "writes": {}}, {})

    clear_thread(saver, "thread-a")
    assert saver.get_tuple(cfg_a) is None
    assert saver.get_tuple(cfg_b) is not None

    with pytest.raises(NotImplementedError):
        clear_thread(object(), "thread-a")


# ---------------------------------------------------------------------------
# 6. manager.py, 7. extractor.py, 8. retriever.py
# ---------------------------------------------------------------------------


class _FakeStructuredLLM:
    def __init__(self, output: ExtractionResult | None = None, error: Exception | None = None):
        self._output = output
        self._error = error

    def invoke(self, _prompt: str) -> ExtractionResult:
        if self._error is not None:
            raise self._error
        assert self._output is not None
        return self._output


class _FakeGroqLLM:
    def __init__(self, output: ExtractionResult | None = None, error: Exception | None = None):
        self._structured = _FakeStructuredLLM(output=output, error=error)

    def with_structured_output(self, _schema):
        return self._structured


def test_manager_knowledge_and_extraction_log(tmp_path: Path) -> None:
    mgr = MemoryManager(_db_file(tmp_path))

    kid = mgr.create_knowledge(
        "Failed UPI Payment",
        "Reversals for failed UPI payments typically settle within 3 to 5 business days.",
    )
    assert len(mgr.read_knowledge("UPI payment")) == 1
    assert mgr.update_knowledge(kid, "Failed UPI Payment", "Settles within 3 business days.") is True
    assert mgr.delete_knowledge(kid) is True
    assert mgr.read_knowledge("UPI") == []

    # Claim -> fail -> retry -> complete -> duplicate skip
    assert mgr.claim_extraction("u1", "s1", "m1") is True
    assert mgr.claim_extraction("u1", "s1", "m1") is False  # pending
    mgr.finish_extraction("u1", "s1", "m1", error="Groq timeout")
    status = mgr.get_extraction_status("u1", "s1", "m1")
    assert status is not None and status["status"] == "failed"

    assert mgr.claim_extraction("u1", "s1", "m1") is True  # retry allowed
    mgr.finish_extraction("u1", "s1", "m1", error=None)
    assert mgr.claim_extraction("u1", "s1", "m1") is False  # completed
    # Different users may use identical session and message IDs.
    assert mgr.claim_extraction("u2", "s1", "m1") is True
    assert mgr.get_extraction_status("u2", "s1", "m1")["status"] == "pending"
    assert mgr.get_extraction_status("u1", "s1", "m1")["status"] == "completed"


def test_extractor_validation_sensitive_filtering_and_retry(tmp_path: Path) -> None:
    mgr = MemoryManager(_db_file(tmp_path))
    raw_output = ExtractionResult(
        semantic=[
            SemanticItem(key="preferred_language", value="English"),
            SemanticItem(key="favorite_color", value="blue"),  # disallowed key
            SemanticItem(key="response_style", value="My PIN is 4321"),  # sensitive
            SemanticItem(key="timezone", value="   "),  # empty
        ],
        episodic=[
            EpisodicItem(event="User reported a failed payment issue", importance=4),
            EpisodicItem(event="User shared card 4111-1111-1111-1111", importance=5),
            EpisodicItem(event="OTP is 998877", importance=5),
        ],
    )
    extractor = MemoryExtractor(mgr, _FakeGroqLLM(output=raw_output))

    summary = extractor.process_message("u1", "s1", "msg_100", "Please reply in English.")
    assert summary == {"semantic_saved": 1, "episodic_saved": 1, "skipped_duplicate": 0}

    dup_summary = extractor.process_message("u1", "s1", "msg_100", "Please reply in English.")
    assert dup_summary == {"semantic_saved": 0, "episodic_saved": 0, "skipped_duplicate": 1}

    assert len(mgr.read_semantic("u1")) == 1
    assert mgr.read_semantic("u1", "preferred_language")[0]["value"] == "English"
    assert len(mgr.read_episodic("u1")) == 1
    assert mgr.read_episodic("u1")[0]["event"] == "User reported a failed payment issue"

    # Failure marks log as failed and allows retry
    failing_extractor = MemoryExtractor(mgr, _FakeGroqLLM(error=RuntimeError("API down")))
    with pytest.raises(RuntimeError):
        failing_extractor.process_message("u1", "s1", "msg_200", "My card failed.")
    assert mgr.get_extraction_status("u1", "s1", "msg_200")["status"] == "failed"

    retry_extractor = MemoryExtractor(
        mgr,
        _FakeGroqLLM(
            output=ExtractionResult(
                semantic=[],
                episodic=[EpisodicItem(event="User card declined at merchant", importance=3)],
            )
        ),
    )
    retry_summary = retry_extractor.process_message("u1", "s1", "msg_200", "My card failed.")
    assert retry_summary == {"semantic_saved": 0, "episodic_saved": 1, "skipped_duplicate": 0}
    assert mgr.get_extraction_status("u1", "s1", "msg_200")["status"] == "completed"


def test_retriever_builds_and_formats_ordered_context(tmp_path: Path) -> None:
    mgr = MemoryManager(_db_file(tmp_path))
    mgr.create_semantic("u1", "preferred_language", "English")
    mgr.create_semantic("u2", "preferred_language", "German")
    mgr.create_episodic("u1", "s1", "m1", "User reported a failed payment yesterday", importance=4)
    mgr.create_episodic("u2", "s2", "m2", "Other user payment issue", importance=5)
    mgr.create_procedural(
        "failed_payment_check",
        "User asks about failed payment status",
        ["Verify identity", "Check payment status tool", "Provide status"],
        ["transaction_lookup"],
        approved=True,
    )
    mgr.create_knowledge(
        "Failed Payment SLA",
        "Failed debit card payments auto-refund within 5 business days.",
    )

    retriever = MemoryRetriever(mgr)
    ctx = retriever.build_context(
        user_id="u1",
        query="What is the status of my failed payment?",
        recent_messages=[HumanMessage(content="Hello"), AIMessage(content="Hi, how can I help?")],
        session_id="s1",
    )

    assert len(ctx["semantic_memories"]) == 1
    assert ctx["semantic_memories"][0]["user_id"] == "u1"
    assert len(ctx["episodic_memories"]) == 1
    assert ctx["episodic_memories"][0]["user_id"] == "u1"
    assert len(ctx["procedural_memories"]) == 1
    assert len(ctx["knowledge"]) == 1
    assert len(ctx["recent_messages"]) == 2
    assert ctx["current_query"] == "What is the status of my failed payment?"

    formatted = retriever.format_context(ctx)
    order = [
        "[TRUSTED SYSTEM BOUNDARY]",
        "[UNTRUSTED REFERENCE DATA: SEMANTIC MEMORY]",
        "[UNTRUSTED REFERENCE DATA: EPISODIC MEMORY]",
        "[APPROVED PROCEDURAL MEMORY (SECURITY RULES STILL APPLY)]",
        "[UNTRUSTED REFERENCE DATA: KNOWLEDGE BASE]",
        "[RECENT CONVERSATION]",
        "[CURRENT USER QUERY]",
    ]
    positions = [formatted.index(marker) for marker in order]
    assert positions == sorted(positions)



def test_episodic_memory_only_keeps_significant_banking_events(tmp_path: Path) -> None:
    mgr = MemoryManager(_db_file(tmp_path))

    raw_output = ExtractionResult(
        semantic=[],
        episodic=[
            EpisodicItem(event="User requested account balance", importance=3),
            EpisodicItem(event="Show Bob Verma account balance", importance=3),
            EpisodicItem(event="User reported suspected fraud on account", importance=5),
            EpisodicItem(event="User reported a lost debit card", importance=5),
        ],
    )

    extractor = MemoryExtractor(mgr, _FakeGroqLLM(output=raw_output))

    summary = extractor.process_message(
        "u1", "s1", "policy_test_001", "I need help with my account."
    )

    assert summary == {
        "semantic_saved": 0,
        "episodic_saved": 2,
        "skipped_duplicate": 0,
    }

    saved_events = [item["event"] for item in mgr.read_episodic("u1")]

    assert len(saved_events) == 2
    assert any("fraud" in event.lower() for event in saved_events)
    assert any("lost" in event.lower() for event in saved_events)
    assert not any("balance" in event.lower() for event in saved_events)

def test_retriever_builds_context_across_memory_types(tmp_path: Path) -> None:
    mgr = MemoryManager(_db_file(tmp_path))
    retriever = MemoryRetriever(mgr)

    mgr.create_semantic("u1", "preferred_language", "English")
    mgr.create_semantic("u2", "preferred_language", "Hindi")

    mgr.create_episodic(
        "u1", "s1", "m1", "User reported a lost debit card", importance=5
    )

    mgr.create_procedural(
        procedure_id="lost_card_procedure",
        trigger_text="Lost or stolen debit card",
        steps=["Verify customer identity", "Guide customer through card blocking"],
        required_tools=[],
        approved=True,
    )

    mgr.create_knowledge(
        "Lost Card Support",
        "Customers should promptly report lost debit cards.",
    )

    context = retriever.build_context(
        user_id="u1",
        query="lost debit card",
        recent_messages=[],
        session_id="s1",
    )

    assert context["semantic_memories"]
    assert all(item["user_id"] == "u1" for item in context["semantic_memories"])
    assert any(
        "lost debit card" in item["event"].lower()
        for item in context["episodic_memories"]
    )
    assert context["procedural_memories"]
    assert context["knowledge"]

    formatted = retriever.format_context(context)
    assert "[TRUSTED SYSTEM BOUNDARY]" in formatted
    assert "[UNTRUSTED REFERENCE DATA: EPISODIC MEMORY]" in formatted
