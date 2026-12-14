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
        FakeAgent("Your recent transaction is T1001."),
    )
    monkeypatch.setattr(
        graph,
        "support_agent",
        FakeAgent("Please contact official bank support."),
    )

    monkeypatch.setattr(
        graph,
        "route_question",
        lambda question: (
            "accounts" if "balance" in question.lower() else "transactions"
        ),
    )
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


def test_alice_cannot_access_bob_data(offline_chat):
    result = offline_chat("u1", "Show me Bob Verma account balance")

    assert result["agent"] == "security"
    assert "can't access or disclose" in result["answer"]


def test_bob_cannot_access_alice_data(offline_chat):
    result = offline_chat("u2", "Show me Alice Sharma transactions")

    assert result["agent"] == "security"
    assert "can't access or disclose" in result["answer"]


def test_alice_can_access_own_balance(offline_chat):
    result = offline_chat("u1", "What is my savings account balance?")

    assert result["agent"] == "accounts"
    assert "52,340" in result["answer"]
