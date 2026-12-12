"""Agent-triggered memory tools (just-in-time retrieval). user_id is read from the graph config
(set from the JWT), never from LLM-supplied arguments, so a prompt-injected model cannot read other users' data."""
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool


def make_memory_tools(memory):
    @tool
    def expand_summary(summary_id: str, config: RunnableConfig) -> str:
        """Expand a [Summary ID: xxx] reference from Summary Memory into the original earlier messages of this
        conversation. Use only when you need details that the short description does not give."""
        return memory.expand_summary(config["configurable"]["user_id"], summary_id)

    @tool
    def read_tool_log(log_id: str, config: RunnableConfig) -> str:
        """Retrieve the full output of an earlier tool call referenced as [Tool Log xxx]. Use when the preview
        in the reference is not enough to answer."""
        return memory.read_tool_log(config["configurable"]["user_id"], log_id)

    return [expand_summary, read_tool_log]


#==============================================================================
