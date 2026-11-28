from app.agents.graph import (
    detect_unsupported_action,
    read_only_guard_node,
)


def test_transfer_is_detected():
    assert detect_unsupported_action(
        "Transfer ₹5,000 to Alice"
    ) == "transfer"


def test_send_money_is_detected():
    assert detect_unsupported_action(
        "Send money to my friend"
    ) == "transfer"


def test_withdrawal_is_detected():
    assert detect_unsupported_action(
        "Withdraw ₹2,000 from my account"
    ) == "withdraw"


def test_deposit_is_detected():
    assert detect_unsupported_action(
        "Deposit ₹5,000 into my account"
    ) == "deposit"


def test_bill_payment_is_detected():
    assert detect_unsupported_action(
        "Pay my electricity bill"
    ) == "payment"


def test_card_blocking_is_detected():
    assert detect_unsupported_action(
        "Block my debit card"
    ) == "card_action"


def test_card_unblocking_is_detected():
    assert detect_unsupported_action(
        "Unblock my card"
    ) == "card_action"


def test_account_closing_is_detected():
    assert detect_unsupported_action(
        "Close my account"
    ) == "account_change"


def test_account_details_change_is_detected():
    assert detect_unsupported_action(
        "Change my account details"
    ) == "account_change"


def test_balance_question_is_not_blocked():
    assert detect_unsupported_action(
        "What is my savings account balance?"
    ) is None


def test_transactions_question_is_not_blocked():
    assert detect_unsupported_action(
        "Show my recent transactions"
    ) is None


def test_support_question_is_not_blocked():
    assert detect_unsupported_action(
        "What are your banking support hours?"
    ) is None


def test_guard_returns_read_only_refusal_for_transfer():
    state = {
        "question": "Transfer ₹5,000 to Alice",
        "user_id": "u1",
        "agent": "",
        "answer": "",
        "history": [],
    }

    result = read_only_guard_node(state)

    assert result["agent"] == "read_only_guard"
    assert "cannot initiate money transfers" in result["answer"]
    assert "read-only" in result["answer"]


def test_guard_allows_normal_question_to_continue():
    state = {
        "question": "What is my savings account balance?",
        "user_id": "u1",
        "agent": "",
        "answer": "",
        "history": [],
    }

    result = read_only_guard_node(state)

    assert result == {}