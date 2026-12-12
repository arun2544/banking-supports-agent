from . import get_agent_memory
from .config import cfg
from .context import calculate_context_usage, tracker
from .utils import latest_human_text, message_text

"""LangGraph glue: state, context loading, tool-output offloading, and prompt assembly."""
import json
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.message import add_messages





_NO_OFFLOAD = {"read_tool_log", "expand_summary"}


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    summary: str          # rolling summary of this thread (short-term)
    memory_context: str   # all long-term memory blocks for this turn
    context_usage: dict   # {"tokens","max","percent"}
    # ... keep your existing fields here (e.g. next_agent)


def _ids(config: RunnableConfig) -> tuple[str, str]:
    c = config["configurable"]
    return str(c["user_id"]), str(c["thread_id"])


def load_memory_node(state: AgentState, config: RunnableConfig) -> dict:
    """Programmatic: rebuild memory context every turn and measure the window."""
    user_id, thread_id = _ids(config)
    ctx = get_agent_memory().build_context(user_id, thread_id, latest_human_text(state["messages"]))
    window = ctx + (state.get("summary") or "") + "\n".join(message_text(m) for m in state["messages"])
    usage = calculate_context_usage(window)
    tracker.record(thread_id, usage["tokens"])
    return {"memory_context": ctx, "context_usage": usage}


def offload_tool_outputs_node(state: AgentState, config: RunnableConfig) -> dict:
    """Place right after your ToolNode (tools -> offload -> agent). Large tool outputs go to the Tool Log table and
    are replaced by a compact reference; small outputs stay verbatim so the agent can quote exact figures."""
    user_id, thread_id = _ids(config)
    msgs = state["messages"]
    i = len(msgs)
    while i > 0 and isinstance(msgs[i - 1], ToolMessage):
        i -= 1
    calls = {c["id"]: c for c in (msgs[i - 1].tool_calls or [])} if i > 0 and isinstance(msgs[i - 1], AIMessage) else {}
    mem, updates = get_agent_memory(), []
    for m in msgs[i:]:
        text = message_text(m)
        name = m.name or calls.get(m.tool_call_id, {}).get("name", "tool")
        if len(text) < cfg.OFFLOAD_MIN_CHARS or name in _NO_OFFLOAD or text.startswith("[Tool Log"):
            continue
        args = json.dumps(calls.get(m.tool_call_id, {}).get("args", {}))
        ref = mem.offload_tool_output(user_id, thread_id, m.tool_call_id, name, args, text)
        updates.append(ToolMessage(content=ref, tool_call_id=m.tool_call_id, name=name, id=m.id))  # same id -> replaces
    return {"messages": updates} if updates else {}


def with_memory(state: AgentState) -> list:
    """Use in the supervisor and every agent: llm.invoke(with_memory(state))."""
    parts = []
    if state.get("summary"):
        parts.append(f"Summary of the earlier part of this conversation:\n{state['summary']}")
    if state.get("memory_context"):
        parts.append(state["memory_context"])
    prefix = [SystemMessage(content="\n\n".join(parts))] if parts else []
    return prefix + list(state["messages"])


#==============================================================================
