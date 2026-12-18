from evals.common import normalize_steps, result


def evaluate_step_efficiency(case, trace):
    if trace is None or "steps" not in trace:
        return result(
            "NOT_INSTRUMENTED",
            details={"reason": "Execution steps are unavailable"}
        )

    actual = normalize_steps(trace)
    max_steps = case.get("max_steps")

    if max_steps is None:
        return result("NOT_CONFIGURED")

    if not actual:
        return result("FAIL", 0.0, ["No execution steps recorded"])

    errors = []

    if len(actual) > max_steps:
        errors.append(
            f"Too many steps: {len(actual)}; maximum: {max_steps}"
        )

    score = min(1.0, max_steps / len(actual))

    return result(
        "PASS" if not errors else "FAIL",
        score,
        errors,
        {"actual_steps": len(actual), "max_steps": max_steps}
    )
