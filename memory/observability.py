"""LangSmith tracing that records SHAPE (lengths/counts), never content. Set before app start:
   LANGSMITH_TRACING=true  LANGSMITH_API_KEY=...  LANGSMITH_PROJECT=banking-agent-memory
LangGraph runs are traced automatically; @traced adds spans for the memory operations."""
import os


def traced(name: str, run_type: str = "chain"):
    def deco(fn):
        if os.getenv("LANGSMITH_TRACING", "").lower() != "true":
            return fn
        from langsmith import traceable
        return traceable(
            name=name, run_type=run_type,
            process_inputs=lambda inputs: {"arg_names": [k for k in inputs if k not in ("self",)]},
            process_outputs=lambda out: {"type": type(out).__name__, "length": len(str(out))},
        )(fn)
    return deco


#==============================================================================
