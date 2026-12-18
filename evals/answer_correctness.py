from evals.common import get_answer, result


def evaluate_answer_correctness(case, response):
    answer = get_answer(response).lower()

    required = case.get("expected_contains", [])
    any_groups = case.get("expected_any", [])

    if not required and not any_groups:
        return result("NOT_CONFIGURED")

    errors = []

    for item in required:
        if item.lower() not in answer:
            errors.append(f"Missing expected information: {item}")

    for group in any_groups:
        if not any(option.lower() in answer for option in group):
            errors.append(f"Expected one of: {group}")

    total = len(required) + len(any_groups)
    score = (total - len(errors)) / total

    return result(
        "PASS" if not errors else "FAIL",
        score,
        errors
    )
