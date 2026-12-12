from langchain_core.messages import AIMessage, BaseMessage, HumanMessage


def message_text(m: BaseMessage) -> str:
    c = m.content
    if isinstance(c, str):
        return c
    return " ".join(p.get("text", "") for p in c if isinstance(p, dict))


def latest_human_text(messages) -> str:
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            return message_text(m)
    return ""


def transcript(messages, max_chars: int = 500) -> str:
    """Human + final assistant text only. Tool output is excluded on purpose:
    it carries live banking data and is a prompt-injection vector."""
    lines = []
    for m in messages:
        if isinstance(m, HumanMessage):
            lines.append(f"User: {message_text(m)[:max_chars]}")
        elif isinstance(m, AIMessage) and not getattr(m, "tool_calls", None):
            t = message_text(m)
            if t:
                lines.append(f"Assistant: {t[:max_chars]}")
    return "\n".join(lines)


#==============================================================================
