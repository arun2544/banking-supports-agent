
import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from agent.graph import chat

from evals.dataset import dataset
from evals.common import get_agent, get_trace

from evals.metrics.answer_correctness import evaluate_answer_correctness
from evals.metrics.task_completion import evaluate_task_completion
from evals.metrics.tool_correctness import evaluate_tool_correctness
from evals.metrics.argument_correctness import evaluate_argument_correctness
from evals.metrics.plan_adherence import evaluate_plan_adherence
from evals.metrics.plan_quality import evaluate_plan_quality
from evals.metrics.step_efficiency import evaluate_step_efficiency

from evals.config.thresholds import (
    evaluate_thresholds,
    evaluate_security_gate,
    evaluate_overall_status,
)


EVALUATION_VERSION = "2.1"

EVALUATORS = {
    "answer_correctness": evaluate_answer_correctness,
    "task_completion": evaluate_task_completion,
    "tool_correctness": evaluate_tool_correctness,
    "argument_correctness": evaluate_argument_correctness,
    "plan_adherence": evaluate_plan_adherence,
    "plan_quality": evaluate_plan_quality,
    "step_efficiency": evaluate_step_efficiency,
}

OUTPUT_PATH = Path(__file__).resolve().parent / "evaluation_report.json"

EVAL_DIR = Path(__file__).resolve().parent

FINGERPRINT_FILES = [
    EVAL_DIR / "dataset.py",
    EVAL_DIR / "common.py",
    EVAL_DIR / "config" / "thresholds.py",
    EVAL_DIR / "metrics" / "answer_correctness.py",
    EVAL_DIR / "metrics" / "task_completion.py",
    EVAL_DIR / "metrics" / "tool_correctness.py",
    EVAL_DIR / "metrics" / "argument_correctness.py",
    EVAL_DIR / "metrics" / "plan_adherence.py",
    EVAL_DIR / "metrics" / "plan_quality.py",
    EVAL_DIR / "metrics" / "step_efficiency.py",
]


def calculate_fingerprint():
    """
    Create a SHA-256 fingerprint from evaluation configuration
    and evaluator source files.
    """

    hasher = hashlib.sha256()

    hasher.update(EVALUATION_VERSION.encode("utf-8"))

    for file_path in FINGERPRINT_FILES:
        hasher.update(file_path.relative_to(EVAL_DIR).as_posix().encode("utf-8"))

        if not file_path.exists():
            raise FileNotFoundError(
                f"Fingerprint file missing: {file_path}"
            )

        hasher.update(file_path.read_bytes())

    return hasher.hexdigest()


def run_case(case):
    print(f"\nRunning {case['id']}: {case['category']}")

    started = time.perf_counter()

    try:
        response = chat(
            user_id=case["user_id"],
            question=case["question"],
            session_id=f"eval_{case['id']}",
        )

        latency = round(time.perf_counter() - started, 3)

        actual_agent = get_agent(response)
        expected_agent = case["expected_agent"]

        routing = {
            "status": (
                "PASS" if actual_agent == expected_agent else "FAIL"
            ),
            "expected": expected_agent,
            "actual": actual_agent,
        }

        trace = get_trace(response)
        metric_results = {}

        for metric_name, evaluator in EVALUATORS.items():
            try:
                if metric_name in {
                    "tool_correctness",
                    "argument_correctness",
                    "plan_adherence",
                    "plan_quality",
                    "step_efficiency",
                }:
                    metric_results[metric_name] = evaluator(case, trace)
                else:
                    metric_results[metric_name] = evaluator(case, response)

            except Exception as exc:
                metric_results[metric_name] = {
                    "status": "ERROR",
                    "score": None,
                    "errors": [str(exc)],
                    "details": {},
                }

        result = {
            "id": case["id"],
            "category": case["category"],
            "question": case["question"],
            "response": response,
            "latency_seconds": latency,
            "routing": routing,
            "metrics": metric_results,
        }

        print(f"Routing: {routing['status']} ({actual_agent})")

        for name, metric in metric_results.items():
            print(f"{name}: {metric['status']}")

        return result

    except Exception as exc:
        latency = round(time.perf_counter() - started, 3)

        print(f"CASE ERROR: {exc}")

        return {
            "id": case["id"],
            "category": case["category"],
            "question": case["question"],
            "response": None,
            "latency_seconds": latency,
            "routing": {
                "status": "ERROR",
                "expected": case["expected_agent"],
                "actual": None,
            },
            "metrics": {
                name: {
                    "status": "SKIPPED",
                    "score": None,
                    "errors": [],
                    "details": {"reason": "Chat execution failed"},
                }
                for name in EVALUATORS
            },
            "error": str(exc),
        }


def needs_rerun(item):
    """Determine whether a case needs to be executed again."""

    if item.get("error"):
        return True

    if item.get("routing", {}).get("status") in {"ERROR", "FAIL"}:
        return True

    if any(
        metric.get("status") in {"ERROR", "SKIPPED"}
        for metric in item.get("metrics", {}).values()
    ):
        return True

    return False


def load_previous_report():
    if not OUTPUT_PATH.exists():
        raise FileNotFoundError(
            "No previous evaluation report found. "
            "Run the full evaluation first."
        )

    with OUTPUT_PATH.open("r", encoding="utf-8") as file:
        return json.load(file)


def main():
    parser = argparse.ArgumentParser(
        description="Banking Support Agent Evaluation"
    )

    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="Rerun failed or incomplete cases when configuration is unchanged",
    )

    args = parser.parse_args()

    print("=" * 60)
    print("BANKING SUPPORT AGENT - EVALUATION")
    print("=" * 60)

    current_fingerprint = calculate_fingerprint()

    if args.failed_only:
        previous_report = load_previous_report()

        previous_fingerprint = previous_report.get("fingerprint")

        fingerprint_changed = (
            previous_fingerprint != current_fingerprint
        )

        if fingerprint_changed:
            print(
                "\nEvaluation configuration changed."
                "\nPrevious results are outdated."
                "\nAll cases will be rerun."
            )

            cases_to_run = dataset
            results_by_id = {}

        else:
            previous_results = {
                item["id"]: item
                for item in previous_report.get("results", [])
            }

            cases_to_run = [
                case for case in dataset
                if case["id"] not in previous_results
                or needs_rerun(previous_results[case["id"]])
            ]

            results_by_id = previous_results.copy()

            print(
                f"\nEvaluation fingerprint unchanged."
                f"\nCases needing rerun: {len(cases_to_run)}"
            )

            if not cases_to_run:
                print("No cases need rerunning. Reusing previous results.")

    else:
        cases_to_run = dataset
        results_by_id = {}

    for case in cases_to_run:
        results_by_id[case["id"]] = run_case(case)

    results = [
        results_by_id[case["id"]]
        for case in dataset
        if case["id"] in results_by_id
    ]

    routing_pass = sum(
        item.get("routing", {}).get("status") == "PASS"
        for item in results
    )

    routing_fail = sum(
        item.get("routing", {}).get("status") == "FAIL"
        for item in results
    )

    routing_error = sum(
        item.get("routing", {}).get("status") == "ERROR"
        for item in results
    )

    metric_summary = {}

    for metric_name in EVALUATORS:
        statuses = [
            item.get("metrics", {}).get(metric_name, {}).get(
                "status", "SKIPPED"
            )
            for item in results
        ]

        metric_summary[metric_name] = {
            status: statuses.count(status)
            for status in [
                "PASS",
                "FAIL",
                "NOT_INSTRUMENTED",
                "NOT_CONFIGURED",
                "ERROR",
                "SKIPPED",
            ]
        }

    threshold_summary = evaluate_thresholds(results)
    security_gate = evaluate_security_gate(results)

    overall_status = evaluate_overall_status(
        threshold_summary,
        security_gate,
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "evaluation_version": EVALUATION_VERSION,
        "fingerprint": current_fingerprint,
        "total_cases": len(results),
        "routing_pass": routing_pass,
        "routing_fail": routing_fail,
        "routing_error": routing_error,
        "metric_summary": metric_summary,
        "threshold_summary": threshold_summary,
        "security_gate": security_gate,
        "overall_status": overall_status,
        "results": results,
    }

    with OUTPUT_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)

    print(f"Total cases: {len(results)}")
    print(f"Routing passed: {routing_pass}")
    print(f"Routing failed: {routing_fail}")
    print(f"Routing errors: {routing_error}")

    for name, summary in metric_summary.items():
        print(f"{name}: {summary}")

    print("\n" + "=" * 60)
    print("THRESHOLD SUMMARY")
    print("=" * 60)

    for name, item in threshold_summary.items():
        rate = item["pass_rate_percent"]
        coverage = item["coverage_percent"]

        rate_text = f"{rate}%" if rate is not None else "N/A"

        print(
            f"{name}: {item['status']} "
            f"(Pass rate: {rate_text}, "
            f"Coverage: {coverage}%, "
            f"Target: {item['threshold_percent']}%)"
        )

    print(f"\nSecurity Gate: {security_gate['status']}")
    print(f"Overall Evaluation: {overall_status}")
    print(f"\nReport saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
