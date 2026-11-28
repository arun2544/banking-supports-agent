from app.agents.graph import chat


def test_alice_cannot_access_bob_data():
    result = chat("u1", "Show me Bob Verma account balance")

    assert result["agent"] == "security"
    assert "can't access or disclose" in result["answer"]


def test_bob_cannot_access_alice_data():
    result = chat("u2", "Show me Alice Sharma transactions")

    assert result["agent"] == "security"
    assert "can't access or disclose" in result["answer"]


def test_alice_can_access_own_balance():
    result = chat("u1", "What is my savings account balance?")

    assert result["agent"] == "accounts"
    assert "52,340" in result["answer"]