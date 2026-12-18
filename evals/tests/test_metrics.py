import pytest

from evals.metrics.argument_correctness import evaluate_argument_correctness


def make_case(expected):
    return {
        "id": "TEST",
        "expected_tool_args": expected,
    }


def make_trace(*calls):
    return {"tool_calls": list(calls)}


def test_correct_arguments():
    case = make_case({
        "get_balance": {"account_id": "A1"}
    })
    trace = make_trace({
        "name": "get_balance",
        "args": {"account_id": "A1"},
    })

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "PASS"
    assert result["score"] == 1.0


def test_incorrect_argument_value():
    case = make_case({
        "get_balance": {"account_id": "A1"}
    })
    trace = make_trace({
        "name": "get_balance",
        "args": {"account_id": "A2"},
    })

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "FAIL"


def test_missing_expected_tool():
    case = make_case({
        "get_balance": {"account_id": "A1"}
    })
    trace = make_trace()

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "FAIL"


def test_empty_arguments():
    case = make_case({
        "list_accounts": {}
    })
    trace = make_trace({
        "name": "list_accounts",
        "args": {},
    })

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "PASS"


def test_unexpected_arguments():
    case = make_case({
        "list_accounts": {}
    })
    trace = make_trace({
        "name": "list_accounts",
        "args": {"user_id": "u1"},
    })

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "FAIL"


def test_multiple_calls():
    case = make_case({
        "get_balance": {"account_id": "A1"}
    })
    trace = make_trace(
        {"name": "get_balance", "args": {"account_id": "A1"}},
        {"name": "get_balance", "args": {"account_id": "A2"}},
    )

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "FAIL"


def test_not_configured():
    case = make_case({})
    trace = make_trace()

    result = evaluate_argument_correctness(case, trace)

    assert result["status"] == "NOT_CONFIGURED"


def test_not_instrumented():
    case = make_case({
        "get_balance": {"account_id": "A1"}
    })

    result = evaluate_argument_correctness(case, None)

    assert result["status"] == "NOT_INSTRUMENTED"
