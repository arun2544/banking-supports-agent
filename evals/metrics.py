def routing_accuracy(results: list) -> float:
    if not results:
        return 0.0
    correct = sum(row["expected_agent"] == row["actual_agent"] for row in results)
    return correct / len(results)

def print_report(results: list):
    total = len(results)
    correct = sum(row["expected_agent"] == row["actual_agent"] for row in results)
    print(f"Routing accuracy: {correct}/{total} ({routing_accuracy(results):.1%})")
    for row in results:
        mark = "PASS" if row["expected_agent"] == row["actual_agent"] else "FAIL"
        print(f"{mark}: {row['question']} -> expected {row['expected_agent']}, got {row['actual_agent']}")
