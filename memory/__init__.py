"""Banking assistant memory package."""
from functools import lru_cache

@lru_cache(maxsize=1)
def get_agent_memory():
    from .agent_memory import AgentMemory
    return AgentMemory()

@lru_cache(maxsize=1)
def get_memory_manager():
    return get_agent_memory().core

__all__ = ["get_agent_memory", "get_memory_manager"]
