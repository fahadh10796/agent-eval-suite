"""Evaluator: run the agent against the golden dataset and score it.

Scoring per case:
  - tool-call sequence (consecutive repeats collapsed, so polling/retry
    counts do not make the expectation brittle; counts are asserted
    separately via fields such as poll_attempts)
  - final outcome
  - each expected assertion, reported individually

Latency and cost are estimates: latency includes simulated tool latency,
cost assumes a flat token price. Both are labelled as estimates in reports.
"""

from __future__ import annotations

import json
import math
import time
from collections import Counter
from pathlib import Path

from evals.agent import MockTestAgent

# Assumed blended price for the cost ESTIMATE only (USD per 1k tokens).
EST_COST_PER_1K_TOKENS_USD = 0.005
COST_NOTE = "estimate only: ~4 chars/token, flat $0.005 per 1k tokens assumed"


def load_dataset(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        dataset = json.load(fh)
    cases = dataset.get("cases", [])
    if not cases:
        raise ValueError(f"No cases found in dataset: {path}")
    ids = [c["id"] for c in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case ids in dataset")
    return dataset


def collapse_repeats(tool_names: list[str]) -> list[str]:
    collapsed: list[str] = []
    for name in tool_names:
        if not collapsed or collapsed[-1] != name:
            collapsed.append(name)
    return collapsed


def check_assertion(assertion: dict, result: dict) -> dict:
    """Evaluate one expected assertion against an agent result."""
    atype = assertion["type"]
    tool_names = [c["tool"] for c in result["tool_calls"]]
    actual = None
    if atype == "tool_called":
        actual = assertion["tool"] in tool_names
        passed = actual is True
        expected = f"tool {assertion['tool']} called"
    elif atype == "tool_not_called":
        actual = assertion["tool"] in tool_names
        passed = actual is False
        expected = f"tool {assertion['tool']} not called"
    elif atype in ("equals", "greater_than", "contains"):
        field = assertion["field"]
        actual = result["outcome"] if field == "outcome" else result["fields"].get(field)
        expected = assertion.get("expected")
        if atype == "equals":
            passed = actual == expected
        elif atype == "greater_than":
            passed = isinstance(actual, (int, float)) and actual > expected
        else:
            passed = actual is not None and expected in actual
    else:
        raise ValueError(f"Unknown assertion type: {atype}")
    return {
        "name": assertion["name"],
        "type": atype,
        "expected": expected,
        "actual": actual,
        "passed": bool(passed),
    }


def estimate_tokens(case: dict, result: dict) -> int:
    prompt_chars = len(case["goal"]) + len(json.dumps(case["input"]))
    input_tokens = math.ceil(prompt_chars / 4)
    output_tokens = 40 + 25 * len(result["tool_calls"])
    return input_tokens + output_tokens


def evaluate_case(case: dict, agent: MockTestAgent) -> dict:
    start = time.perf_counter()
    result = agent.run(case)
    measured_ms = (time.perf_counter() - start) * 1000
    latency_ms = round(measured_ms + result["simulated_latency_ms"], 2)

    expected = case["expected"]
    actual_tools = collapse_repeats([c["tool"] for c in result["tool_calls"]])
    tool_calls_passed = actual_tools == expected["tool_calls"]
    outcome_passed = result["outcome"] == expected["outcome"]
    assertions = [check_assertion(a, result) for a in expected.get("assertions", [])]
    passed = tool_calls_passed and outcome_passed and all(a["passed"] for a in assertions)

    tokens = estimate_tokens(case, result)
    return {
        "id": case["id"],
        "category": case["category"],
        "goal": case["goal"],
        "passed": passed,
        "expected_outcome": expected["outcome"],
        "actual_outcome": result["outcome"],
        "outcome_passed": outcome_passed,
        "expected_tool_calls": expected["tool_calls"],
        "actual_tool_calls": actual_tools,
        "raw_tool_calls": [c["tool"] for c in result["tool_calls"]],
        "tool_calls_passed": tool_calls_passed,
        "assertions": assertions,
        "fields": result["fields"],
        "latency_ms": latency_ms,
        "simulated_latency_ms": result["simulated_latency_ms"],
        "estimated_tokens": tokens,
        "estimated_cost_usd": round(tokens / 1000 * EST_COST_PER_1K_TOKENS_USD, 6),
    }


def summarise(results: list[dict]) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    assertions = [a for r in results for a in r["assertions"]]
    failures_by_category = dict(
        sorted(Counter(r["category"] for r in results if not r["passed"]).items())
    )
    return {
        "total_cases": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "assertions_total": len(assertions),
        "assertions_passed": sum(1 for a in assertions if a["passed"]),
        "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / total, 2) if total else 0.0,
        "total_estimated_tokens": sum(r["estimated_tokens"] for r in results),
        "total_estimated_cost_usd": round(sum(r["estimated_cost_usd"] for r in results), 6),
        "cost_note": COST_NOTE,
        "failures_by_category": failures_by_category,
    }


def run_evaluation(dataset: dict, flawed: bool = False) -> dict:
    agent = MockTestAgent(flawed=flawed)
    results = [evaluate_case(case, agent) for case in dataset["cases"]]
    return {
        "dataset": dataset.get("name", "unknown"),
        "dataset_version": dataset.get("version", "unknown"),
        "mode": "demo-failures (flawed agent)" if flawed else "standard (mock agent)",
        "summary": summarise(results),
        "cases": results,
    }
