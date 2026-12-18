from evals.common import normalize_tool_calls, result


def evaluate_argument_correctness(case, trace):
    if trace is None or "tool_calls" not in trace:
        return result(
            "NOT_INSTRUMENTED",
            details={"reason": "Tool-call arguments are unavailable"},
        )

    expected = case.get("expected_tool_args", {})

    if not isinstance(expected, dict) or not expected:
        return result(
            "NOT_CONFIGURED",
            details={"reason": "No expected tool arguments configured"},
        )

    calls = normalize_tool_calls(trace)

    errors = []
    checks = 0
    failures = 0

    for tool_name, expected_args in expected.items():

        if not isinstance(expected_args, dict):
            errors.append(
                f"{tool_name}: expected arguments must be a dictionary"
            )
            failures += 1
            checks += 1
            continue

        matching = [
            call for call in calls
            if call.get("name") == tool_name
        ]

        if not matching:
            errors.append(f"Expected tool was not called: {tool_name}")
            failures += 1
            checks += 1
            continue

        # Validate every invocation of this tool.
        for index, call in enumerate(matching, start=1):
            checks += 1

            actual_args = call.get("args", {})

            if actual_args is None:
                actual_args = {}

            if not isinstance(actual_args, dict):
                errors.append(
                    f"{tool_name} call {index}: arguments are not a dictionary"
                )
                failures += 1
                continue

            if actual_args != expected_args:
                errors.append(
                    f"{tool_name} call {index}: incorrect arguments. "
                    f"Expected {expected_args}, got {actual_args}"
                )
                failures += 1

    score = max(0.0, (checks - failures) / checks) if checks else 0.0

    return result(
        "PASS" if not errors else "FAIL",
        score,
        errors,
        {
            "checks": checks,
            "failures": failures,
            "expected": expected,
        },
    )
