
from typing import TypedDict


class BankingState(TypedDict):
    user_id: str
    question: str
    agent: str
    answer: str
    history: list[dict]
