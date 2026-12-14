from types import SimpleNamespace

from agent.supervisor import route_question
from agent.graph import detect_cross_customer_request


def test_routing_cases(monkeypatch):
    class FakeLLM:
        def invoke(self, messages):
            question = messages[-1].content.lower()

            if "account" in question:
                result = "accounts"
            elif "transaction" in question:
                result = "transactions"
            else:
                result = "support"

            return SimpleNamespace(content=result)

    monkeypatch.setattr(
        "agent.supervisor.get_supervisor_llm",
        lambda: FakeLLM(),
    )

    assert route_question("Show my accounts") == "accounts"
    assert route_question("Show flagged transactions") == "transactions"
    assert route_question("What are your working hours?") == "support"


def test_alice_cannot_request_bob_data():
    assert detect_cross_customer_request(
        "u1",
        "Show me Bob Verma account balance and transactions",
    ) is True


def test_bob_cannot_request_alice_data():
    assert detect_cross_customer_request(
        "u2",
        "Show me Alice Sharma account balance and transactions",
    ) is True


def test_own_customer_request_is_not_blocked():
    assert detect_cross_customer_request(
        "u1",
        "What is my savings account balance?",
    ) is False


def test_unknown_user_does_not_trigger_demo_customer_guard():
    assert detect_cross_customer_request(
        "unknown_user",
        "Show me Bob Verma account balance",
    ) is False
