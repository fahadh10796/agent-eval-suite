"""Tests for the evaluator, mock agent, dataset, reports, and CLI."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from evals.agent import MockTestAgent  # noqa: E402
from evals.evaluator import (  # noqa: E402
    check_assertion,
    collapse_repeats,
    load_dataset,
    run_evaluation,
)
from evals.report import render_markdown, render_table, write_reports  # noqa: E402

DATASET = ROOT / "data" / "golden_dataset.json"


class TestDataset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_dataset(DATASET)

    def test_at_least_ten_cases_with_unique_ids(self):
        cases = self.dataset["cases"]
        self.assertGreaterEqual(len(cases), 10)
        self.assertEqual(len(cases), len({c["id"] for c in cases}))

    def test_category_coverage(self):
        categories = {c["category"] for c in self.dataset["cases"]}
        for required in (
            "happy_path",
            "bad_event",
            "missing_event",
            "duplicate",
            "schema_error",
            "timeout",
        ):
            self.assertIn(required, categories)

    def test_every_case_is_well_formed(self):
        for case in self.dataset["cases"]:
            self.assertTrue(case["goal"])
            self.assertTrue(case["expected"]["tool_calls"])
            self.assertTrue(case["expected"]["outcome"])
            self.assertTrue(case["expected"]["assertions"])


class TestEvaluator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_dataset(DATASET)

    def test_standard_agent_passes_all_cases(self):
        report = run_evaluation(self.dataset)
        self.assertEqual(report["summary"]["failed"], 0, render_table(report))
        self.assertEqual(report["summary"]["pass_rate"], 1.0)

    def test_flawed_agent_fails_and_failures_are_grouped(self):
        report = run_evaluation(self.dataset, flawed=True)
        summary = report["summary"]
        self.assertGreaterEqual(summary["failed"], 3)
        self.assertTrue(summary["failures_by_category"])
        self.assertEqual(
            sum(summary["failures_by_category"].values()), summary["failed"]
        )

    def test_latency_and_cost_fields_present(self):
        report = run_evaluation(self.dataset)
        for case in report["cases"]:
            self.assertGreater(case["latency_ms"], 0)
            self.assertGreater(case["estimated_tokens"], 0)
            self.assertGreater(case["estimated_cost_usd"], 0)
        self.assertIn("estimate", report["summary"]["cost_note"])
        self.assertGreater(report["summary"]["total_estimated_cost_usd"], 0)
        self.assertGreater(report["summary"]["avg_latency_ms"], 0)

    def test_collapse_repeats(self):
        self.assertEqual(
            collapse_repeats(["a", "a", "b", "b", "a"]), ["a", "b", "a"]
        )

    def test_assertion_types(self):
        result = {
            "outcome": "passed",
            "tool_calls": [{"tool": "query_store"}],
            "fields": {"record_count": 2},
        }
        self.assertTrue(
            check_assertion(
                {"name": "n", "type": "equals", "field": "record_count", "expected": 2},
                result,
            )["passed"]
        )
        self.assertFalse(
            check_assertion(
                {"name": "n", "type": "equals", "field": "record_count", "expected": 1},
                result,
            )["passed"]
        )
        self.assertTrue(
            check_assertion(
                {"name": "n", "type": "greater_than", "field": "record_count", "expected": 1},
                result,
            )["passed"]
        )
        self.assertTrue(
            check_assertion(
                {"name": "n", "type": "tool_called", "tool": "query_store"}, result
            )["passed"]
        )
        self.assertTrue(
            check_assertion(
                {"name": "n", "type": "tool_not_called", "tool": "publish_event"},
                result,
            )["passed"]
        )
        with self.assertRaises(ValueError):
            check_assertion({"name": "n", "type": "bogus"}, result)

    def test_agent_is_deterministic(self):
        case = self.dataset["cases"][0]
        agent = MockTestAgent()
        self.assertEqual(agent.run(case), agent.run(case))


class TestReportsAndCli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load_dataset(DATASET)

    def test_write_reports(self):
        report = run_evaluation(self.dataset, flawed=True)
        with tempfile.TemporaryDirectory() as tmp:
            json_path, md_path = write_reports(report, tmp, stem="report")
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["summary"]["total_cases"], len(self.dataset["cases"]))
            markdown = md_path.read_text(encoding="utf-8")
            self.assertIn("Failures by category", markdown)
            self.assertIn("Failure detail", markdown)
        self.assertIn("Pass rate", render_table(report))
        self.assertIn("Agent Evaluation Report", render_markdown({**report, "generated_at": "test"}))

    def test_cli_standard_and_demo_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok = subprocess.run(
                [sys.executable, str(ROOT / "main.py"), "--output-dir", tmp],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("Pass rate:", ok.stdout)
            self.assertTrue((Path(tmp) / "report.json").exists())
            self.assertTrue((Path(tmp) / "report.md").exists())

            demo = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "main.py"),
                    "--demo-failures",
                    "--output-dir",
                    tmp,
                ],
                capture_output=True,
                text=True,
            )
            # Demo mode fails cases on purpose, so the CI gate exits 1.
            self.assertEqual(demo.returncode, 1, demo.stdout + demo.stderr)
            self.assertIn("Failures by category:", demo.stdout)
            self.assertTrue((Path(tmp) / "report-demo-failures.json").exists())


if __name__ == "__main__":
    unittest.main()
