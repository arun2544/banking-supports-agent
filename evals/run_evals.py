import json
from pathlib import Path
from app.agents.supervisor import route_question
from evals.metrics import print_report

dataset_path = Path(__file__).parent / "dataset.json"
cases = json.loads(dataset_path.read_text(encoding="utf-8"))

results = []
for case in cases:
    actual = route_question(case["question"])
    results.append({
        "question": case["question"],
        "expected_agent": case["expected_agent"],
        "actual_agent": actual,
    })

print_report(results)
