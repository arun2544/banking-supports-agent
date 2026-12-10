
from typing import TypedDict


class BankingState(TypedDict):
    user_id: str
    question: str
    agent: str
    answer: str

    # Latest conversation messages
    history: list[dict]

    # Summary of older conversation messages
    summary: str
