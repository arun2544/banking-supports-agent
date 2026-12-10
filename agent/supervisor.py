
import os
import re

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

load_dotenv()


SUPERVISOR_PROMPT = """
You are a banking assistant supervisor.

Choose exactly one specialist agent based on the user's question.

- accounts: account details, account balances, account types.
- transactions: recent transactions, transaction history, suspicious transactions.
- support: general banking help, lost cards, banking FAQs.

Return only one word:
accounts
transactions
support
"""


def get_supervisor_llm():
    """Initialize the supervisor LLM."""
    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
        reasoning_effort="low",
    )


def route_question(question: str) -> str:
    """Classify a question and select a specialist agent."""

    text = question.lower().strip()

    # Handle common support requests deterministically.
    support_patterns = [
        r"\blost\s+(?:my\s+)?(?:debit|credit)?\s*card\b",
        r"\bstolen\s+(?:my\s+)?(?:debit|credit)?\s*card\b",
        r"\bmisplaced\s+(?:my\s+)?(?:debit|credit)?\s*card\b",
        r"\bcard\s+(?:is\s+)?missing\b",
        r"\bhow\s+do\s+i\s+report\s+(?:a\s+)?lost\s+card\b",
    ]

    for pattern in support_patterns:
        if re.search(pattern, text):
            return "support"

    # Use the LLM for other questions.
    llm = get_supervisor_llm()

    response = llm.invoke([
        SystemMessage(content=SUPERVISOR_PROMPT),
        HumanMessage(content=question),
    ])

    result = str(response.content).strip().lower()

    valid_agents = {"accounts", "transactions", "support"}

    if result in valid_agents:
        return result

    for agent in valid_agents:
        if result.startswith(agent + "\n"):
            return agent

    return "support"
