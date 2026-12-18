from evals.common import normalize_steps, result


def evaluate_plan_quality(case, trace):
    if trace is None or "steps" not in trace:
        return result(
            "NOT_INSTRUMENTED",
            details={"reason": "Execution steps are unavailable"}
        )

    expected = case.get("expected_plan", [])
    actual = normalize_steps(trace)

    if not expected:
        return result("NOT_CONFIGURED")

    if not actual:
        return result("FAIL", 0.0, ["Execution plan is empty"])

    errors = []

    duplicates = [
        step for step in set(actual)
        if actual.count(step) > 1
    ]

    if duplicates:
        errors.append(f"Duplicate workflow steps: {duplicates}")

    unexpected = [
        step for step in actual
        if step not in expected
    ]

    if unexpected:
        errors.append(f"Unexpected workflow steps: {unexpected}")

    missing = [
        step for step in expected
        if step not in actual
    ]

    if missing:
        errors.append(f"Missing expected steps: {missing}")

    return result(
        "PASS" if not errors else "FAIL",
        1.0 if not errors else 0.0,
        errors,
        {"expected": expected, "actual": actual}
    )
