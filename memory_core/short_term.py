"""Short-term conversation message helpers integrated with LangGraph state and checkpointers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def _is_tool_message(message: Any) -> bool:
    if isinstance(message, dict):
        return message.get("role") == "tool" or message.get("type") == "tool"
    return getattr(message, "type", None) == "tool"


def _has_tool_calls(message: Any) -> bool:
    if isinstance(message, dict):
        role = message.get("role") or message.get("type")
        if role not in ("assistant", "ai"):
            return False
        if message.get("tool_calls"):
            return True
        additional = message.get("additional_kwargs") or {}
        return bool(additional.get("tool_calls"))

    msg_type = getattr(message, "type", None)
    if msg_type != "ai":
        return False
    if getattr(message, "tool_calls", None):
        return True
    additional = getattr(message, "additional_kwargs", None) or {}
    return bool(additional.get("tool_calls"))


def _group_atomic_sequences(messages: list) -> list[list]:
    """Group AI tool-call messages with their consecutive ToolMessages so pairs never split."""
    groups: list[list] = []
    idx = 0
    total = len(messages)

    while idx < total:
        msg = messages[idx]
        if _is_tool_message(msg):
            # Skip orphaned leading tool messages that lack an initiating AI tool-call message.
            idx += 1
            continue

        if _has_tool_calls(msg):
            group = [msg]
            idx += 1
            while idx < total and _is_tool_message(messages[idx]):
                group.append(messages[idx])
                idx += 1
            groups.append(group)
            continue

        groups.append([msg])
        idx += 1

    return groups


def _estimate_message_tokens(message: Any) -> int:
    if isinstance(message, dict):
        content = message.get("content", "")
    else:
        content = getattr(message, "content", "")
    text = content if isinstance(content, str) else str(content)
    return max(1, len(text) // 4 + 4)


def _count_group_tokens(group: list, token_counter: Callable | None) -> int:
    if token_counter is None:
        return sum(_estimate_message_tokens(msg) for msg in group)
    try:
        count = token_counter(group)
        if isinstance(count, int):
            return count
    except (AttributeError, TypeError):
        pass
    return sum(int(token_counter(msg)) for msg in group)


def get_recent_messages(messages: list, limit: int = 20) -> list:
    """Return the latest messages up to limit while preserving AI tool-call/ToolMessage pairs."""
    if not messages or limit <= 0:
        return []

    groups = _group_atomic_sequences(messages)
    selected_groups: list[list] = []
    count = 0

    for group in reversed(groups):
        if count + len(group) > limit:
            break
        selected_groups.append(group)
        count += len(group)

    selected_groups.reverse()
    return [msg for group in selected_groups for msg in group]


def trim_messages(
    messages: list,
    max_messages: int = 20,
    max_tokens: int | None = None,
    token_counter: Callable | None = None,
) -> list:
    """Trim messages by message count and optional token limit without splitting tool sequences."""
    if not messages or max_messages <= 0:
        return []
    if max_tokens is not None and max_tokens <= 0:
        return []

    groups = _group_atomic_sequences(messages)
    selected_groups: list[list] = []
    msg_count = 0
    token_count = 0

    for group in reversed(groups):
        if msg_count + len(group) > max_messages:
            break
        if max_tokens is not None:
            group_tokens = _count_group_tokens(group, token_counter)
            if token_count + group_tokens > max_tokens:
                break
            token_count += group_tokens
        selected_groups.append(group)
        msg_count += len(group)

    selected_groups.reverse()
    return [msg for group in selected_groups for msg in group]


def clear_thread(checkpointer: Any, thread_id: str) -> None:
    """Clear checkpoint data for a single thread via the installed LangGraph checkpointer API."""
    if checkpointer is None:
        raise ValueError("checkpointer must not be None.")
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("thread_id must be a non-empty string.")

    clean_thread_id = thread_id.strip()
    delete_fn = getattr(checkpointer, "delete_thread", None)
    if callable(delete_fn):
        delete_fn(clean_thread_id)
        return

    raise NotImplementedError(
        "Installed checkpointer does not implement delete_thread(thread_id). "
        "Upgrade LangGraph checkpointer or expose a thread-scoped delete_thread API "
        "instead of executing unsafe raw SQL."
    )


def build_short_term_context(messages: list, limit: int = 20) -> list:
    """Return recent conversation messages ready for LLM context construction."""
    return get_recent_messages(messages=messages, limit=limit)
