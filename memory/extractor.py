
"""LLM-based extraction of long-term memories."""

import logging

from langchain_core.messages import HumanMessage, SystemMessage

from .schemas import Extraction
from .utils import transcript
from .llm import get_llm

log = logging.getLogger("memory")

SYSTEM = """You extract long-term memories for a READ-ONLY banking support assistant.

Return only information useful in future sessions:

- semantic: stable user preferences/profile, such as preferred_language,
  preferred_tone, preferred_transaction_view, notification_preference.
  Give each a snake_case key.
- episodic: one short sentence about what the user asked/needed and the outcome.
- procedural: explicit user instructions about how to respond.
  Give each a snake_case key.

Rules:
- Base semantic and procedural memories ONLY on what the USER said.
- NEVER store balances, amounts, account/card/phone numbers, emails,
  OTPs, PINs, passwords, transaction details, merchant names, or
  anything that changes daily.
- If the user asks to forget something, emit action="delete"
  with the matching key.
- Write each memory as one short, self-contained sentence.
- importance must be between 0.4 and 1.0.
- Greetings, small talk, and one-off questions should produce no memories.
- Do not invent preferences or personal facts.
"""

def extract_candidates(messages):
    """Extract candidates from the messages supplied by MemoryManager.

    The manager selects unprocessed messages. Do not slice them again here.
    Exceptions are deliberately propagated so its checkpoint is not advanced
    when the LLM extraction fails.
    """
    conversation = transcript(messages)

    if not conversation.strip():
        return []

    llm = get_llm().with_structured_output(Extraction)

    result = llm.invoke([
        SystemMessage(content=SYSTEM),
        HumanMessage(content=conversation),
    ])

    return result.memories if result else []
