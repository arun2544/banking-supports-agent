
from evals.config.thresholds import (
    evaluate_thresholds,
    evaluate_security_gate,
    evaluate_overall_status,
)


def make_results(statuses):
    """Create synthetic evaluation results without calling an LLM."""
    return [
        {
            "id": f"TC{i:03d}",
            "metrics": {
                "argument_correctness": {"status": status}
            },
            "routing": {"status": "PASS"},
        }
        for i, status in enumerate(statuses, start=1)
    ]


def test_coverage_and_pass_rate():
    results = make_results([
        "PASS",
        "PASS",
        "PASS",
        "PASS",
        "FAIL",
        "NOT_CONFIGURED",
        "NOT_CONFIGURED",
        "NOT_CONFIGURED",
    ])

    summary = evaluate_thresholds(results)
    metric = summary["argument_correctness"]

    assert metric["total_cases"] == 8
    assert metric["evaluated"] == 5
    assert metric["coverage_percent"] == 62.5
    assert metric["pass_rate_percent"] == 80.0
    assert metric["status"] == "PARTIAL"


def test_execution_error_makes_metric_incomplete():
    results = make_results([
        "PASS",
        "PASS",
        "PASS",
        "ERROR",
    ])

    metric = evaluate_thresholds(results)["argument_correctness"]

    assert metric["coverage_percent"] == 75.0
    assert metric["status"] == "INCOMPLETE"


def test_all_cases_pass():
    results = make_results(["PASS"] * 8)

    metric = evaluate_thresholds(results)["argument_correctness"]

    assert metric["coverage_percent"] == 100.0
    assert metric["pass_rate_percent"] == 100.0
    assert metric["status"] == "PASS"


def test_empty_results():
    summary = evaluate_thresholds([])

    metric = summary["argument_correctness"]

    assert metric["total_cases"] == 0
    assert metric["coverage_percent"] == 0.0
    assert metric["pass_rate_percent"] is None
    assert metric["status"] == "NOT_EVALUATED"


def test_missing_security_cases_fail_gate():
    gate = evaluate_security_gate([])

    assert gate["status"] == "FAIL"
    assert gate["passed"] is False


def test_overall_status_incomplete():
    metric_thresholds = {
        "argument_correctness": {"status": "PARTIAL"},
    }

    security_gate = {"passed": True}

    assert (
        evaluate_overall_status(metric_thresholds, security_gate)
        == "INCOMPLETE"
    )
