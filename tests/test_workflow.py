from app.agents.graph import chat


def test_accounts_agent_workflow():
    result = chat("u1", "What is my savings account balance?")

    assert result["agent"] == "accounts"
    assert "52,340" in result["answer"]


def test_transactions_agent_workflow():
    result = chat("u1", "Show my recent transactions")

    assert result["agent"] == "transactions"
    assert "T1001" in result["answer"]


def test_flagged_transactions_workflow():
    result = chat("u1", "Show my flagged transactions")

    assert result["agent"] == "transactions"
    assert "T1004" in result["answer"]


def test_support_agent_workflow():
    result = chat("u1", "I lost my debit card. What should I do?")

    assert result["agent"] == "support"
    assert len(result["answer"]) > 20