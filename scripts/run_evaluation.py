"""Command-line entry point for agent workflow evaluation."""

import argparse
import json
from pathlib import Path

from src.evaluation import run_dataset_evaluation


def main() -> int:
    """Run the default evaluation and export its JSON summary."""

    parser = argparse.ArgumentParser(
        description="Run the enterprise agentic AI evaluation pipeline."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/evaluation-report.json"),
        help="Path where the JSON evaluation report will be saved.",
    )
    args = parser.parse_args()

    print("Starting enterprise agent evaluation...")
    print("SQL execution: disabled")

    result = run_dataset_evaluation()
    summary = result.to_summary()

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

    print("\nEvaluation summary:")
    print(report_json)
    print(f"\nJSON report saved to: {args.output}")

    return 0 if summary["evaluation_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
