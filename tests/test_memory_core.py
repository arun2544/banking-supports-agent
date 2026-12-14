from memory.manager import (
    Candidate,
    MemoryManager,
    format_block,
    get_unprocessed_messages,
    is_safe_to_store,
    retrieve,
)
from memory.store import MemoryStore


def test_store_add_and_user_isolation(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    store.add("user1", "semantic", "The user prefers English.")
    store.add("user2", "semantic", "The user prefers Hindi.")

    assert len(store.list_active("user1")) == 1
    assert len(store.list_active("user2")) == 1
    assert "English" in store.list_active("user1")[0]["content"]


def test_semantic_and_procedural_upsert(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    first = store.upsert_keyed(
        "user1", "semantic", "preferred_language",
        "The user prefers English.",
    )
    duplicate = store.upsert_keyed(
        "user1", "semantic", "preferred_language",
        "The user prefers English.",
    )
    updated = store.upsert_keyed(
        "user1", "semantic", "preferred_language",
        "The user prefers Hindi.",
    )

    assert first[0] == "ADD"
    assert duplicate[0] == "NOOP"
    assert updated[0] == "UPDATE"

    procedure = store.upsert_keyed(
        "user1", "procedural", "response_style",
        "Keep answers short and simple.",
    )
    assert procedure[0] == "ADD"


def test_episodic_deduplication(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    manager = MemoryManager(store=store)

    candidate = Candidate(
        type="episodic",
        content="The user asked about a suspicious banking transaction.",
        importance=0.8,
    )

    assert manager.apply("user1", candidate) == "ADD"
    assert manager.apply("user1", candidate) == "NOOP"
    assert len(store.list_active("user1", ["episodic"])) == 1


def test_sensitive_memory_is_rejected(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")
    manager = MemoryManager(store=store)

    candidate = Candidate(
        type="semantic",
        key="secret",
        content="The user's PIN is 1234.",
        importance=1.0,
    )

    assert manager.apply("user1", candidate) == "SKIP"
    assert store.list_active("user1") == []


def test_extraction_checkpoint_and_idempotency(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    candidate = Candidate(
        type="semantic",
        key="preferred_language",
        content="The user prefers English.",
        importance=0.8,
    )

    manager = MemoryManager(
        store=store,
        extractor=lambda messages: [candidate],
    )

    messages = [{
        "role": "user",
        "id": "message-1",
        "created_at": "2026-12-15T01:00:00+05:30",
        "content": "Please always respond to me in English.",
    }]

    result = manager.remember_turn("user1", "session1", messages)
    assert result
    assert len(store.list_active("user1", ["semantic"])) == 1

    checkpoint = store.get_extraction_checkpoint("user1", "session1")
    assert checkpoint["last_message_id"] == "message-1"

    # Reprocessing the same messages must not extract them again.
    assert manager.remember_turn("user1", "session1", messages) == []
    assert len(store.list_active("user1", ["semantic"])) == 1


def test_unprocessed_messages_respect_checkpoint():
    messages = [
        {
            "role": "user",
            "id": "message-1",
            "created_at": "2026-12-14T10:00:00.000000+00:00",
            "content": "First message",
        },
        {
            "role": "user",
            "id": "message-2",
            "created_at": "2026-12-14T10:01:00+00:00",
            "content": "Second message",
        },
    ]

    checkpoint = {
        "last_message_id": "message-1",
        "last_extracted_at": "2026-12-14T10:00:00.000000+00:00",
    }

    pending = get_unprocessed_messages(messages, checkpoint)
    assert [message["id"] for message in pending] == ["message-2"]


def test_retrieval_returns_relevant_memories(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    store.add(
        "user1",
        "semantic",
        "The user prefers English responses.",
        importance=0.9,
    )
    store.add(
        "user1",
        "episodic",
        "The user previously asked about a suspicious transaction.",
        importance=0.8,
    )
    store.add(
        "user1",
        "episodic",
        "The user asked about a holiday schedule.",
        importance=0.5,
    )

    core, episodic = retrieve(store, "user1", "suspicious transaction")

    assert any(item["type"] == "semantic" for item in core)
    assert any("suspicious transaction" in item["content"] for item in episodic)

    context = format_block(core, episodic)
    assert "<user_memory>" in context
    assert "Profile & preferences:" in context


def test_forget_all_removes_only_target_user(tmp_path):
    store = MemoryStore(tmp_path / "memory.db")

    store.add("user1", "semantic", "User one prefers English.")
    store.add("user1", "episodic", "User one asked about a transaction.")
    store.add("user2", "semantic", "User two prefers Hindi.")

    deleted = store.forget_all("user1")

    assert deleted == 2
    assert store.list_active("user1") == []
    assert len(store.list_active("user2")) == 1

