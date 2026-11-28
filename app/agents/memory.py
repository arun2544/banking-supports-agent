from threading import Lock
from typing import Dict, List


# In-memory conversation storage.
# Key: (user_id, session_id)
# Value: conversation messages
_sessions: Dict[tuple, List[dict]] = {}

_lock = Lock()

MAX_MESSAGES = 20


def get_history(
    user_id: str,
    session_id: str = "default",
) -> List[dict]:
    """Retrieve conversation history for a specific user and session."""

    key = (user_id, session_id)

    with _lock:
        return list(_sessions.get(key, []))


def save_turn(
    user_id: str,
    session_id: str,
    question: str,
    answer: str,
):
    """Save a completed conversation turn."""

    key = (user_id, session_id)

    with _lock:
        history = _sessions.setdefault(key, [])

        history.append({
            "role": "user",
            "content": question,
        })

        history.append({
            "role": "assistant",
            "content": answer,
        })

        # Keep only the latest messages.
        _sessions[key] = history[-MAX_MESSAGES:]


def clear_history(
    user_id: str,
    session_id: str = "default",
):
    """Clear history for a specific user and session."""

    key = (user_id, session_id)

    with _lock:
        _sessions.pop(key, None)