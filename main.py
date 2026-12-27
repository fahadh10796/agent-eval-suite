#!/usr/bin/env python3
"""CLI: evaluate the mock AI test agent against the golden dataset.

Usage:
    python3 main.py                  # standard run, writes output/report.*
    python3 main.py --demo-failures  # flawed agent, writes output/report-demo-failures.*
    python3 -m evals                 # same as python3 main.py

Exit code is 0 when every case passes and 1 otherwise, so the suite can
gate CI. The --demo-failures run therefore exits 1 by design.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from evals.evaluator import load_dataset, run_evaluation
from evals.report import render_table, write_reports

ROOT = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        default=str(ROOT / "data" / "golden_dataset.json"),
        help="Path to the golden dataset JSON",
    )
    parser.add_argument(
        "--output-dir",
        default=str(ROOT / "output"),
        help="Directory for report.json / report.md",
    )
    parser.add_argument(
        "--demo-failures",
        action="store_true",
        help="Run a deliberately flawed agent to demonstrate failure reporting",
    )
    args = parser.parse_args(argv)

    dataset = load_dataset(args.dataset)
    report = run_evaluation(dataset, flawed=args.demo_failures)
    print(render_table(report))

    stem = "report-demo-failures" if args.demo_failures else "report"
    json_path, md_path = write_reports(report, args.output_dir, stem=stem)
    print(f"\nWrote {json_path}")
    print(f"Wrote {md_path}")

    return 0 if report["summary"]["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
