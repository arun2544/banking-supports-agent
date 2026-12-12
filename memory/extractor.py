from .schemas import Candidate, Extraction
from .utils import transcript
from .llm import get_llm

"""LLM memory extractor: turns the latest turns into candidate memories."""
from langchain_core.messages import HumanMessage, SystemMessage





SYSTEM = """You extract long-term memories for a READ-ONLY banking support assistant.

Return only items that will still be useful in future sessions:
- semantic: stable user preferences/profile, e.g. preferred_language, preferred_tone, preferred_transaction_view
  ("shows last 5 transactions"), notification_preference. Give each a snake_case `key`.
- episodic: one short sentence about what the user asked/needed and the outcome
  ("Asked about a suspicious-flagged transaction; was advised to contact the bank helpline").
- procedural: explicit user corrections about how to respond ("always answer in short bullet points"). Give a `key`.

Rules:
- Base semantic/procedural items ONLY on what the USER said.
- NEVER store: balances, amounts, account/card/phone numbers, emails, OTP/PIN/passwords, transaction details,
  names of merchants, or anything that changes daily. Live data is fetched by tools.
- If the user asks to forget something, emit action="delete" with the matching `key`.
- Write each memory as one short, self-contained sentence. importance: 0.4 minor .. 1.0 critical.
- Greetings, small talk, one-off questions -> return an empty list."""


def extract_candidates(messages) -> list[Candidate]:
    text = transcript(messages[-6:])
    if not text.strip():
        return []
    try:
        llm = get_llm().with_structured_output(Extraction)
        out = llm.invoke([SystemMessage(content=SYSTEM), HumanMessage(content=text)])
        return out.memories if out else []
    except Exception:
        return []  # memory must never break the chat path


#==============================================================================
