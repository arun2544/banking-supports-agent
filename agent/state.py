
from typing import TypedDict


class BankingState(TypedDict):
    user_id: str
    session_id: str
    question: str
    agent: str
    answer: str
    history: list[dict]
    summary: str
