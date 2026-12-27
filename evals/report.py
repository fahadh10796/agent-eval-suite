"""Render an evaluation report as a console table, JSON, and Markdown."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


def render_table(report: dict) -> str:
    rows = report["cases"]
    header = f"{'CASE':<16}{'CATEGORY':<20}{'RESULT':<8}{'OUTCOME':<24}{'LATENCY':>10}{'EST COST':>11}"
    lines = [header, "-" * len(header)]
    for r in rows:
        lines.append(
            f"{r['id']:<16}{r['category']:<20}"
            f"{'PASS' if r['passed'] else 'FAIL':<8}"
            f"{r['actual_outcome']:<24}"
            f"{r['latency_ms']:>8.1f}ms"
            f"{'$' + format(r['estimated_cost_usd'], '.5f'):>11}"
        )
    s = report["summary"]
    lines += [
        "-" * len(header),
        f"Mode: {report['mode']}",
        f"Pass rate: {s['passed']}/{s['total_cases']} ({s['pass_rate'] * 100:.1f}%)  "
        f"Assertions: {s['assertions_passed']}/{s['assertions_total']}",
        f"Avg latency: {s['avg_latency_ms']:.1f} ms (includes simulated tool latency)",
        f"Total estimated tokens: {s['total_estimated_tokens']}  "
        f"Total estimated cost: ${s['total_estimated_cost_usd']:.5f} ({s['cost_note']})",
    ]
    if s["failures_by_category"]:
        fails = ", ".join(f"{k}={v}" for k, v in s["failures_by_category"].items())
        lines.append(f"Failures by category: {fails}  (see failures.md)")
    return "\n".join(lines)


def render_markdown(report: dict) -> str:
    s = report["summary"]
    lines = [
        "# Agent Evaluation Report",
        "",
        f"- Dataset: `{report['dataset']}` v{report['dataset_version']}",
        f"- Mode: {report['mode']}",
        f"- Generated: {report['generated_at']}",
        f"- Pass rate: **{s['passed']}/{s['total_cases']} ({s['pass_rate'] * 100:.1f}%)**",
        f"- Assertions: {s['assertions_passed']}/{s['assertions_total']} passed",
        f"- Avg latency: {s['avg_latency_ms']:.1f} ms (includes simulated tool latency)",
        f"- Total estimated cost: ${s['total_estimated_cost_usd']:.5f} "
        f"for ~{s['total_estimated_tokens']} tokens ({s['cost_note']})",
        "",
        "| Case | Category | Result | Expected outcome | Actual outcome | Latency (ms) | Est. cost (USD) |",
        "|---|---|---|---|---|---:|---:|",
    ]
    for r in report["cases"]:
        lines.append(
            f"| {r['id']} | {r['category']} | {'PASS' if r['passed'] else 'FAIL'} "
            f"| {r['expected_outcome']} | {r['actual_outcome']} "
            f"| {r['latency_ms']:.1f} | {r['estimated_cost_usd']:.5f} |"
        )
    lines += ["", "## Failures by category", ""]
    if s["failures_by_category"]:
        for category, count in s["failures_by_category"].items():
            lines.append(f"- `{category}`: {count} (see `failures.md`)")
    else:
        lines.append("- None. All cases passed.")
    failed = [r for r in report["cases"] if not r["passed"]]
    if failed:
        lines += ["", "## Failure detail", ""]
        for r in failed:
            lines.append(f"### {r['id']} ({r['category']})")
            lines.append(f"- Goal: {r['goal']}")
            if not r["tool_calls_passed"]:
                lines.append(f"- Tool calls expected: `{r['expected_tool_calls']}`")
                lines.append(f"- Tool calls actual: `{r['actual_tool_calls']}`")
            if not r["outcome_passed"]:
                lines.append(
                    f"- Outcome expected `{r['expected_outcome']}`, got `{r['actual_outcome']}`"
                )
            for a in r["assertions"]:
                if not a["passed"]:
                    lines.append(
                        f"- Assertion failed: {a['name']} "
                        f"(expected {a['expected']!r}, actual {a['actual']!r})"
                    )
            lines.append("")
    return "\n".join(lines) + "\n"


def write_reports(report: dict, output_dir: str | Path, stem: str = "report") -> tuple[Path, Path]:
    report = dict(report)
    report["generated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path = out / f"{stem}.json"
    md_path = out / f"{stem}.md"
    json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path
