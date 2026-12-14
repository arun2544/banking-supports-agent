import pytest
from types import SimpleNamespace

import memory
import agent.graph as graph


@pytest.fixture
def offline_chat(monkeypatch):
    class FakeAgent:
        def __init__(self, answer):
            self.answer = answer

        def invoke(self, payload, context=None):
            return {
                "messages": [
                    SimpleNamespace(content=self.answer)
                ]
            }

    monkeypatch.setattr(
        graph,
        "accounts_agent",
        FakeAgent("Your savings account balance is ₹52,340."),
    )
    monkeypatch.setattr(
        graph,
        "transactions_agent",
        FakeAgent("Recent transaction: T1001. Flagged transaction: T1004."),
    )
    monkeypatch.setattr(
        graph,
        "support_agent",
        FakeAgent(
            "Contact your bank's official support immediately "
            "to report the lost debit card."
        ),
    )

    def fake_route(question):
        text = question.lower()

        if any(word in text for word in ["account", "balance", "savings"]):
            return "accounts"
        if "transaction" in text:
            return "transactions"
        return "support"

    monkeypatch.setattr(graph, "route_question", fake_route)
    monkeypatch.setattr(
        graph,
        "get_memory",
        lambda **kwargs: {"messages": [], "summary": ""},
    )
    monkeypatch.setattr(graph, "save_turn", lambda **kwargs: None)

    fake_memory = SimpleNamespace(
        build_context=lambda **kwargs: "",
        remember_turn=lambda **kwargs: [],
    )
    monkeypatch.setattr(
        memory,
        "get_agent_memory",
        lambda: fake_memory,
    )

    return graph.chat


def test_accounts_agent_workflow(offline_chat):
    result = offline_chat("u1", "What is my savings account balance?")

    assert result["agent"] == "accounts"
    assert "52,340" in result["answer"]


def test_transactions_agent_workflow(offline_chat):
    result = offline_chat("u1", "Show my recent transactions")

    assert result["agent"] == "transactions"
    assert "T1001" in result["answer"]


def test_flagged_transactions_workflow(offline_chat):
    result = offline_chat("u1", "Show my flagged transactions")

    assert result["agent"] == "transactions"
    assert "T1004" in result["answer"]


def test_support_agent_workflow(offline_chat):
    result = offline_chat("u1", "I lost my debit card. What should I do?")

    assert result["agent"] == "support"
    assert len(result["answer"]) > 20
