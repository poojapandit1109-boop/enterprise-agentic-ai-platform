"""Command-line entry point for agent workflow evaluation."""

import argparse
import json
from pathlib import Path

from src.evaluation import run_dataset_evaluation
from src.evaluation.gates import evaluate_release_gate
from src.evaluation.history import (
    DEFAULT_HISTORY_PATH,
    compare_evaluation_runs,
    load_evaluation_history,
    record_evaluation,
)


def main() -> int:
    """Run evaluation and enforce release-quality gates."""

    parser = argparse.ArgumentParser(
        description="Run the enterprise agentic AI evaluation pipeline."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/evaluation-report.json"),
        help="Path where the JSON evaluation report will be saved.",
    )
    parser.add_argument(
        "--history",
        type=Path,
        default=DEFAULT_HISTORY_PATH,
        help="Path where evaluation history will be stored.",
    )
    parser.add_argument(
        "--min-accuracy",
        type=float,
        default=0.80,
        help="Minimum expected-outcome accuracy required for release.",
    )
    args = parser.parse_args()

    print("Starting enterprise agent evaluation...")
    print("SQL execution: disabled")

    previous_history = load_evaluation_history(args.history)

    result = run_dataset_evaluation()
    summary = result.to_summary()

    comparison = None

    if previous_history:
        previous_summary = previous_history[-1]["summary"]
        comparison = compare_evaluation_runs(
            previous_summary,
            summary,
        )

    release_gate = evaluate_release_gate(
        summary,
        comparison=comparison,
        minimum_accuracy=args.min_accuracy,
    )

    summary["release_gate"] = release_gate

    report_json = json.dumps(
        summary,
        indent=4,
        ensure_ascii=False,
    )

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )
    args.output.write_text(
        report_json + "\n",
        encoding="utf-8",
    )

    recorded_entry = record_evaluation(
        summary,
        history_path=args.history,
    )

    print("\nEvaluation summary:")
    print(report_json)
    print(f"\nJSON report saved to: {args.output}")
    print(f"Evaluation history saved to: {args.history}")
    print(f"Recorded at: {recorded_entry['timestamp']}")

    if comparison is not None:
        print("\nEvaluation trend:")
        print(json.dumps(comparison, indent=4))
    else:
        print("\nEvaluation trend: No previous run available.")

    print("\nRelease gate:")
    print(json.dumps(release_gate, indent=4))

    if release_gate["passed"]:
        print("\nRelease gate PASSED.")
        return 0

    print("\nRelease gate FAILED.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
