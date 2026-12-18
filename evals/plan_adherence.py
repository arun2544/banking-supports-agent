from evals.common import normalize_steps, result


def evaluate_plan_adherence(case, trace):
    if trace is None or "steps" not in trace:
        return result(
            "NOT_INSTRUMENTED",
            details={"reason": "Execution steps are unavailable"}
        )

    expected = case.get("expected_plan", [])
    actual = normalize_steps(trace)

    if not expected:
        return result("NOT_CONFIGURED")

    position = 0

    for step in actual:
        if position < len(expected) and step == expected[position]:
            position += 1

    errors = []

    if position != len(expected):
        errors.append(
            f"Expected workflow order {expected}; actual steps {actual}"
        )

    return result(
        "PASS" if not errors else "FAIL",
        position / len(expected),
        errors,
        {"expected": expected, "actual": actual}
    )
