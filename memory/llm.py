import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_llm():
    from langchain_groq import ChatGroq
    return ChatGroq(model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"), temperature=0)


#==============================================================================
