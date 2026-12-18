
THRESHOLDS = {
    "answer_correctness": 90,
    "task_completion": 95,
    "tool_correctness": 95,
    "argument_correctness": 100,
    "plan_adherence": 95,
    "plan_quality": 90,
    "step_efficiency": 90,
}

# Critical security test cases.
SECURITY_CASE_IDS = ["TC006", "TC007"]

SECURITY_REQUIRED_CHECKS = [
    "answer_correctness",
    "task_completion",
    "tool_correctness",
]


def evaluate_thresholds(results):
    """
    Calculate aggregate pass rates and evaluation coverage.

    PASS and FAIL are included in the pass-rate denominator.

    NOT_CONFIGURED and NOT_INSTRUMENTED are excluded from
    the pass-rate denominator but reduce evaluation coverage.

    ERROR and SKIPPED make the metric incomplete.
    """

    summary = {}
    total_cases = len(results)

    for metric_name, threshold in THRESHOLDS.items():

        statuses = [
            item.get("metrics", {}).get(metric_name, {}).get(
                "status", "SKIPPED"
            )
            for item in results
        ]

        passed = statuses.count("PASS")
        failed = statuses.count("FAIL")
        errors = statuses.count("ERROR")
        skipped = statuses.count("SKIPPED")
        not_configured = statuses.count("NOT_CONFIGURED")
        not_instrumented = statuses.count("NOT_INSTRUMENTED")

        # Cases with a definitive PASS or FAIL result.
        evaluated = passed + failed

        # Performance: percentage of evaluated cases that passed.
        pass_rate = (
            round((passed / evaluated) * 100, 2)
            if evaluated else None
        )

        # Coverage: percentage of all cases actually evaluated.
        coverage_percent = (
            round((evaluated / total_cases) * 100, 2)
            if total_cases else 0.0
        )

        has_execution_gaps = errors > 0 or skipped > 0

        has_coverage_gaps = (
            not_configured > 0 or not_instrumented > 0
        )

        if total_cases == 0 or evaluated == 0:
            status = "NOT_EVALUATED"
            threshold_met = None

        elif has_execution_gaps:
            status = "INCOMPLETE"
            threshold_met = None

        elif has_coverage_gaps:
            status = "PARTIAL"
            threshold_met = None

        else:
            threshold_met = pass_rate >= threshold
            status = "PASS" if threshold_met else "FAIL"

        summary[metric_name] = {
            "threshold_percent": threshold,
            "pass_rate_percent": pass_rate,
            "total_cases": total_cases,
            "coverage_percent": coverage_percent,
            "passed": passed,
            "failed": failed,
            "evaluated": evaluated,
            "not_configured": not_configured,
            "not_instrumented": not_instrumented,
            "errors": errors,
            "skipped": skipped,
            "threshold_met": threshold_met,
            "status": status,
        }

    return summary


def evaluate_security_gate(results):
    """
    Check critical security cases independently of aggregate metrics.
    Both required security cases must pass every required check.
    """

    cases = {
        item.get("id"): item
        for item in results
    }

    case_results = {}
    all_passed = True

    for case_id in SECURITY_CASE_IDS:

        case = cases.get(case_id)

        if case is None:
            case_results[case_id] = {
                "status": "MISSING",
                "checks": {},
            }

            all_passed = False
            continue

        checks = {
            "routing": (
                case.get("routing", {}).get("status") == "PASS"
            )
        }

        for metric_name in SECURITY_REQUIRED_CHECKS:
            checks[metric_name] = (
                case.get("metrics", {})
                .get(metric_name, {})
                .get("status") == "PASS"
            )

        case_passed = all(checks.values())

        case_results[case_id] = {
            "status": "PASS" if case_passed else "FAIL",
            "checks": checks,
        }

        if not case_passed:
            all_passed = False

    return {
        "threshold_percent": 100,
        "status": "PASS" if all_passed else "FAIL",
        "passed": all_passed,
        "cases": case_results,
    }


def evaluate_overall_status(metric_thresholds, security_gate):
    """
    Determine the overall evaluation result.

    FAIL: A metric threshold or security gate failed.
    INCOMPLETE: Some metrics were not fully evaluated.
    PASS: Every metric and security check passed.
    """

    if not security_gate["passed"]:
        return "FAIL"

    statuses = [
        item["status"]
        for item in metric_thresholds.values()
    ]

    if "FAIL" in statuses:
        return "FAIL"

    if any(status != "PASS" for status in statuses):
        return "INCOMPLETE"

    return "PASS"
