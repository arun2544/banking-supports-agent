from evals.common import normalize_tool_calls, result


def evaluate_tool_correctness(case, trace):
    if trace is None or "tool_calls" not in trace:
        return result(
            "NOT_INSTRUMENTED",
            details={"reason": "Tool-call trace is unavailable"}
        )

    expected = case.get("expected_tools", [])

    actual = [
        call.get("name")
        for call in normalize_tool_calls(trace)
    ]

    errors = []

    if actual != expected:
        errors.append(
            f"Expected tools {expected}, but received {actual}"
        )

    return result(
        "PASS" if not errors else "FAIL",
        1.0 if not errors else 0.0,
        errors,
        {"expected": expected, "actual": actual}
    )
