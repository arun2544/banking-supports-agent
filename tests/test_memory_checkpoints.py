
from datetime import datetime, timedelta, timezone

import pytest

from memory.manager import MemoryManager, get_unprocessed_messages
from memory.store import MemoryStore


@pytest.fixture
def memory_store(tmp_path):
    """Create an isolated SQLite database for each test."""
    db_path = tmp_path / "test_memory.db"
    return MemoryStore(db_path=str(db_path))


@pytest.fixture
def base_time():
    return datetime(2026, 12, 13, 10, 0, 0, tzinfo=timezone.utc)


def make_message(message_id, role, content, timestamp):
    """Create a message with stable ID and UTC timestamp."""
    return {
        "id": message_id,
        "role": role,
        "content": content,
        "created_at": timestamp.isoformat(
            timespec="microseconds"
        ),
    }


def test_first_extraction_processes_all_messages(
    memory_store,
    base_time,
):
    extracted_batches = []

    def fake_extractor(messages):
        extracted_batches.append(messages)
        return []

    manager = MemoryManager(
        store=memory_store,
        extractor=fake_extractor,
    )

    messages = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    manager.remember_turn(
        user_id="u1",
        session_id="session1",
        messages=messages,
    )

    assert len(extracted_batches) == 1
    assert len(extracted_batches[0]) == 2

    checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    )

    assert checkpoint is not None
    assert checkpoint["last_message_id"] == "msg_002"


def test_second_extraction_processes_only_new_messages(
    memory_store,
    base_time,
):
    extracted_batches = []

    def fake_extractor(messages):
        extracted_batches.append(messages)
        return []

    manager = MemoryManager(
        store=memory_store,
        extractor=fake_extractor,
    )

    first_batch = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    manager.remember_turn(
        "u1",
        "session1",
        first_batch,
    )

    second_user_message = make_message(
        "msg_003",
        "user",
        "Please keep answers short and simple.",
        base_time + timedelta(seconds=1),
    )

    second_assistant_message = make_message(
        "msg_004",
        "assistant",
        "Understood. I will keep answers concise.",
        base_time + timedelta(seconds=1, microseconds=1),
    )

    # Pass complete conversation history.
    complete_history = first_batch + [
        second_user_message,
        second_assistant_message,
    ]

    manager.remember_turn(
        "u1",
        "session1",
        complete_history,
    )

    assert len(extracted_batches) == 2

    # The second extraction must contain only new messages.
    assert [
        message["id"]
        for message in extracted_batches[1]
    ] == ["msg_003", "msg_004"]

    checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    )

    assert checkpoint["last_message_id"] == "msg_004"


def test_duplicate_messages_are_not_extracted_again(
    memory_store,
    base_time,
):
    extraction_count = 0

    def fake_extractor(messages):
        nonlocal extraction_count
        extraction_count += 1
        return []

    manager = MemoryManager(
        store=memory_store,
        extractor=fake_extractor,
    )

    messages = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    manager.remember_turn("u1", "session1", messages)

    manager.remember_turn("u1", "session1", messages)

    assert extraction_count == 1


def test_extraction_failure_does_not_advance_checkpoint(
    memory_store,
    base_time,
):
    def failing_extractor(messages):
        raise RuntimeError("Simulated LLM failure")

    manager = MemoryManager(
        store=memory_store,
        extractor=failing_extractor,
    )

    messages = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    manager.remember_turn(
        "u1",
        "session1",
        messages,
    )

    checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    )

    assert checkpoint is None


def test_failed_batch_can_be_retried(
    memory_store,
    base_time,
):
    attempts = 0

    def retry_extractor(messages):
        nonlocal attempts
        attempts += 1

        if attempts == 1:
            raise RuntimeError("Temporary LLM failure")

        return []

    manager = MemoryManager(
        store=memory_store,
        extractor=retry_extractor,
    )

    messages = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    # First attempt fails.
    manager.remember_turn("u1", "session1", messages)

    assert memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    ) is None

    # Second attempt processes the same batch successfully.
    manager.remember_turn("u1", "session1", messages)

    assert attempts == 2

    checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    )

    assert checkpoint["last_message_id"] == "msg_002"


def test_checkpoints_are_isolated_by_session(
    memory_store,
    base_time,
):
    manager = MemoryManager(
        store=memory_store,
        extractor=lambda messages: [],
    )

    messages = [
        make_message(
            "msg_001",
            "user",
            "I prefer English for banking conversations.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "I will respond in English.",
            base_time + timedelta(microseconds=1),
        ),
    ]

    manager.remember_turn("u1", "session1", messages)

    session1_checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    )

    session2_checkpoint = memory_store.get_extraction_checkpoint(
        "u1",
        "session2",
    )

    assert session1_checkpoint is not None
    assert session2_checkpoint is None


def test_unprocessed_messages_are_sorted_by_timestamp(
    base_time,
):
    messages = [
        make_message(
            "msg_003",
            "assistant",
            "Third message.",
            base_time + timedelta(seconds=2),
        ),
        make_message(
            "msg_001",
            "user",
            "First message.",
            base_time,
        ),
        make_message(
            "msg_002",
            "assistant",
            "Second message.",
            base_time + timedelta(seconds=1),
        ),
    ]

    result = get_unprocessed_messages(messages, None)

    assert [
        message["id"] for message in result
    ] == ["msg_001", "msg_002", "msg_003"]


def test_empty_batch_does_not_create_checkpoint(memory_store):
    manager = MemoryManager(
        store=memory_store,
        extractor=lambda messages: [],
    )

    result = manager.remember_turn(
        "u1",
        "session1",
        [],
    )

    assert result == []

    assert memory_store.get_extraction_checkpoint(
        "u1",
        "session1",
    ) is None
