
"""Short-term conversational memory using LangGraph and SQLite."""

import sqlite3
from functools import lru_cache

from langchain_core.messages import HumanMessage

from .config import cfg
def summarise_context_window(content, prior="", llm=None):
    """Compress conversation context while preserving useful details."""
    if llm is None:
        from .manager import get_llm
        llm = get_llm()

    prompt = f"""
Compress this banking assistant conversation faithfully.

Preserve:
- User's goal and constraints
- Topics already answered
- Important non-sensitive entities
- Unresolved questions and pending actions
- Stable user preferences

Never include account/card numbers, balances, transaction amounts,
OTP, PIN, passwords, or other sensitive identifiers.

Previous summary:
{prior or "(none)"}

Conversation:
{str(content)[:6000]}

Return JSON with exactly two fields:
{{"summary": "...", "description": "..."}}
"""
    from langchain_core.messages import HumanMessage, SystemMessage

    response = llm.invoke([
        SystemMessage(content="You compress chat context faithfully."),
        HumanMessage(content=prompt),
    ])
    text = response.content.strip()

    try:
        start = text.index("{")
        end = text.rindex("}") + 1
        result = json.loads(text[start:end])
        summary = str(result.get("summary", "")).strip()
        description = str(result.get("description", "")).strip()
    except (ValueError, json.JSONDecodeError):
        summary = text
        description = ""

    return {
        "summary": summary,
        "description": description or " ".join(summary.split()[:12]),
    }


def thread_id(user_id: str, session_id: str) -> str:
    """Create a user-isolated conversation thread ID."""
    return f"{user_id}:{session_id}"


def _make_config(user_id: str, session_id: str) -> dict:
    return {
        "configurable": {
            "thread_id": thread_id(user_id, session_id)
        }
    }


@lru_cache(maxsize=1)
def get_checkpointer():
    """Create one persistent SQLite checkpointer."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    conn = sqlite3.connect(
        cfg.CHECKPOINT_DB_PATH,
        check_same_thread=False,
    )

    checkpointer = SqliteSaver(conn)
    checkpointer.setup()

    return checkpointer


def get_memory(
    user_id: str,
    session_id: str = "default",
    graph=None,
) -> dict:
    """Retrieve the summary and recent messages for a session."""

    if graph is None:
        raise ValueError("A compiled LangGraph instance is required.")

    config = _make_config(user_id, session_id)
    snapshot = graph.get_state(config)

    if not snapshot or not snapshot.values:
        return {
            "summary": "",
            "messages": [],
        }

    values = snapshot.values

    return {
        "summary": values.get("summary", ""),
        "messages": list(values.get("history", [])),
    }


def save_turn(
    user_id: str,
    session_id: str,
    question: str,
    answer: str,
    graph=None,
) -> None:
    """Persist a conversation turn and compact older messages."""

    if graph is None:
        raise ValueError("A compiled LangGraph instance is required.")

    config = _make_config(user_id, session_id)

    snapshot = graph.get_state(config)
    values = snapshot.values if snapshot else {}

    history = list(values.get("history", []))
    summary = values.get("summary", "")

    history.extend([
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer},
    ])

    # No summarization needed yet.
    if len(history) <= cfg.MAX_MESSAGES:
        graph.update_state(config, {"history": history})
        return

    # Retain recent messages.
    cut = len(history) - cfg.KEEP_LAST

    # Keep complete user/assistant turns.
    if cut % 2 != 0:
        cut -= 1

    if cut <= 0:
        graph.update_state(config, {"history": history})
        return

    old_messages = history[:cut]
    recent_messages = history[cut:]

    full_content = "\n".join(
        f"{message['role']}: {message['content']}"
        for message in old_messages
    )

    try:
        result = summarise_context_window(
            full_content,
            prior=summary,
        )

        updated_summary = result["summary"]

        # Archive the full conversation and summary.
        from . import get_agent_memory

        get_agent_memory().write_summary(
            user_id=str(user_id),
            thread_id=thread_id(user_id, session_id),
            summary=updated_summary,
            description=result["description"],
            full_content=full_content,
        )

    except Exception as error:
        print(f"Memory summarization failed: {error}")

        # Preserve all messages if summarization fails.
        graph.update_state(config, {"history": history})
        return

    # Save the compacted conversation.
    graph.update_state(
        config,
        {
            "summary": updated_summary,
            "history": recent_messages,
        },
    )

