# Agent Eval Suite

[![CI](https://github.com/fahadh10796/agent-eval-suite/actions/workflows/ci.yml/badge.svg)](https://github.com/fahadh10796/agent-eval-suite/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**A small, dependency-free evaluation harness for an AI test agent** — an agent
that verifies an event pipeline by publishing events, polling for them,
querying a store, checking an error queue, and asserting field values. It
answers one question with evidence instead of vibes: **"Is my agent actually
good, and where exactly does it fail?"**

## Results (verified run, 2026-12-26)

| Check | Command | Result |
|---|---|---|
| Standard run (mock agent) | `python3 main.py` | **12/12 cases (100.0%)**, assertions **28/28**, exit `0` |
| Average latency | (in run) | **60.9 ms** (includes simulated tool latency) |
| Estimated cost | (in run) | **$0.01523 estimated** for 3,045 estimated tokens — *estimate only* (~4 chars/token, flat $0.005/1k tokens assumed; mock agent, no real API calls) |
| Flawed-agent demo | `python3 main.py --demo-failures` | **5/12 (41.7%)**, assertions 17/28, exit `1` **by design** |
| Unit tests | `python3 -m unittest discover -s tests` | **11 tests, OK** |

![Terminal demo — sample run, mock agent](docs/demo.svg)

*Sample run captured from `python3 main.py` (mock agent, generic data;
latency and cost are labelled estimates, not measurements of a real model).*

## Quickstart

```bash
python3 main.py
```

That is the whole setup — Python 3.10+, standard library only, no API key.
Optional variants:

```bash
python3 main.py --demo-failures  # deliberately flawed agent: see failure reporting (exits 1)
python3 -m evals                 # same as python3 main.py
python3 -m unittest discover -s tests -v
```

> Suggested GitHub topics: `llm-evals` `agentic-ai` `sdet` `test-automation`
> `python` `qa-automation`

## Architecture

```mermaid
flowchart LR
    A[data/golden_dataset.json<br/>12 golden cases] --> B[Evaluator]
    B --> C[Mock AI test agent<br/>deterministic, stdlib only]
    C --> D[Simulated tools<br/>publish / poll / query /<br/>error queue / assert]
    D --> C
    C --> B
    B --> E[Score per case<br/>tool sequence + outcome<br/>+ assertions]
    E --> F[Console table]
    E --> G[output/report.json]
    E --> H[output/report.md]
    E --> I[Failures by category<br/>see failures.md]
```

Each golden case defines a `goal`, an `input` (event + simulated environment),
and `expected` results: the tool-call sequence, the final outcome, and
field-level assertions. The evaluator runs the agent, scores all three, and
aggregates pass rate, assertion pass count, average latency, estimated total
cost, and failures by category.

Categories covered: `happy_path`, `bad_event`, `schema_error`,
`missing_event`, `duplicate`, `timeout`, `empty_result`, `partial_failure`,
`tool_selection`, `assertion_mismatch`, `transient_failure`.

## Features

- **Trajectory scoring** — tool sequence, outcome and assertions scored
  separately, so "right answer, wrong tools" still fails.
- **Golden dataset** — 12 cases across 11 failure categories, plain JSON,
  easy to extend.
- **Failure reporting by category** with tool-call, outcome and assertion
  diffs per case, plus a failure catalogue ([`failures.md`](failures.md)).
- **Latency + estimated cost per case**, so quality/cost trade-offs are
  visible numbers, not surprises.
- **CI-gating exit codes** — `0` when every case passes, `1` otherwise.
- **Deterministic mock agent** — reproducible in CI, no model variance.

## Why evals matter for agents

- **Agents fail differently from functions.** They pick the wrong tool, give
  up polling too early, ignore assertion results, count duplicates twice, or
  report success on partial data. A final-answer check misses all of that.
- **You can't improve what you don't measure.** A golden dataset turns "the
  agent seems better" into a pass rate, per-category failures, latency, and
  cost — numbers you can diff between prompts, models, or code changes.
- **Cost and latency are part of quality.** Every case reports estimated
  tokens/cost and latency, so a "smarter" agent that costs 3× more is a
  visible trade-off, not a surprise bill.

## Example output (real run)

```text
CASE            CATEGORY            RESULT  OUTCOME                    LATENCY   EST COST
-----------------------------------------------------------------------------------------
happy-001       happy_path          PASS    passed                      61.0ms   $0.00131
happy-002       happy_path          PASS    passed                      24.0ms   $0.00104
bad-001         bad_event           PASS    rejected                    24.0ms   $0.00106
schema-001      schema_error        PASS    schema_error                24.0ms   $0.00103
missing-001     missing_event       PASS    missing_event_detected     149.1ms   $0.00167
duplicate-001   duplicate           PASS    passed                      61.0ms   $0.00131
timeout-001     timeout             PASS    passed                     136.0ms   $0.00169
empty-001       empty_result        PASS    empty_result                20.0ms   $0.00095
partial-001     partial_failure     PASS    partial_failure             61.0ms   $0.00135
tool-001        tool_selection      PASS    error_queue_verified        12.0ms   $0.00092
assert-001      assertion_mismatch  PASS    assertion_failed            61.0ms   $0.00134
recovery-001    transient_failure   PASS    passed                      97.0ms   $0.00156
-----------------------------------------------------------------------------------------
Mode: standard (mock agent)
Pass rate: 12/12 (100.0%)  Assertions: 28/28
Avg latency: 60.9 ms (includes simulated tool latency)
Total estimated tokens: 3045  Total estimated cost: $0.01523 (estimate only: ~4 chars/token, flat $0.005 per 1k tokens assumed)
```

Reports are written to `output/report.json` / `output/report.md`
(`report-demo-failures.*` in demo mode). With `--demo-failures`, the flawed
agent (one poll only, skips the error queue, no de-duplication, ignores
assertion results, no retries) scores **5/12 (41.7%)**, and the report groups
its failures by category with tool-call, outcome, and assertion diffs per
case. See [`failures.md`](failures.md) for the full failure catalogue: symptom,
detection, and mitigation for each failure type. CI runs the standard run and
the unit tests only — `--demo-failures` exits `1` by design and is not a CI
gate.

## How to add a case

Append an object to `cases` in `data/golden_dataset.json`:

```json
{
  "id": "duplicate-002",
  "category": "duplicate",
  "goal": "Publish an event delivered three times and verify one record remains",
  "input": {
    "publish": true,
    "event": {"id": "evt-013", "customer_id": "cust-110",
              "type": "balance_adjustment", "amount": 45, "currency": "USD"},
    "environment": {"schema_valid": true, "payload_valid": true, "stored": true,
                    "record_count_raw": 3, "error_queue_count": 0,
                    "delay_polls": 0, "transient_failures": 0}
  },
  "expected": {
    "tool_calls": ["publish_event", "poll_for_event", "query_store",
                   "assert_fields", "report_result"],
    "outcome": "passed",
    "assertions": [
      {"name": "duplicates collapsed", "type": "equals",
       "field": "record_count", "expected": 1}
    ]
  }
}
```

Assertion types: `equals`, `greater_than`, `contains` (on result fields such
as `stored`, `record_count`, `error_queue_count`, `amount_matches`,
`poll_attempts`, `query_attempts`, or `outcome`), plus `tool_called` /
`tool_not_called`. Then run `python3 main.py` — a case that fails against the
mock agent is either a wrong expectation or a real agent gap; both are worth
knowing.

## What this proves

- Agent quality measured, not vibed: pass rate, per-category failures,
  latency and estimated cost, diffable between changes.
- Evaluation design for agentic systems: score the trajectory (tools +
  outcome + assertions), not just the final answer.
- Failure-mode literacy: duplicates, timeouts, schema errors, partial
  failures and transient faults each have a case, a detector and a mitigation.

## Design decisions

- **Deterministic mock agent, no LLM.** Evals must be reproducible in CI. The
  mock (`evals/agent.py`) is rule-based over simulated tools, so a red run
  means behaviour changed, not that a model had a bad day. Swapping in a real
  LLM agent only requires implementing the same `run(case) -> result`
  contract.
- **Score the trajectory, not just the answer.** Tool sequence, outcome, and
  assertions are scored separately, so "right answer, wrong tools" still
  fails — that is exactly how agents break in production.
- **Collapsed tool repeats.** Consecutive repeats (polling, retries) are
  collapsed before comparing sequences; the counts themselves are asserted via
  `poll_attempts` / `query_attempts`. Strict where it matters, not brittle
  where it doesn't.
- **Estimates are labelled estimates.** Latency includes simulated tool
  latency; cost assumes ~4 chars/token at a flat $0.005/1k tokens. The point
  is relative comparison between runs, not billing accuracy.
- **Stdlib only.** `json`, `argparse`, `unittest`, `pathlib` — clone and run,
  nothing to install, nothing to break.
- **Failure catalogue as a first-class artifact.** `failures.md` classifies
  each failure type with an example case, detection, and mitigation, so a
  failing category points straight at the fix.

## What I learned

- The flawed-agent mode is the most honest demo: 5/12 with named failure
  categories teaches more than a perfect score does.
- Collapsing repeated tool calls before sequence comparison keeps evals strict
  about *choices* without being brittle about *counts*.
- Labelling estimates as estimates (cost, simulated latency) is what makes the
  numbers safe to quote.

## Caveats and limits (honest)

- **The agent and tools are simulated** — a deterministic mock, stdlib only,
  no API key and no real model calls. Cost ($0.01523) and latency (60.9 ms
  average) are **estimates** under stated assumptions, not billing or
  production measurements.
- Golden cases are hand-written (12 cases); they cover the failure taxonomy,
  not production traffic.
- All data is generic and synthetic — a sanitised portfolio project, not
  production code from any employer.

## Roadmap

- Wire a real LLM agent and real pipeline tools behind the same
  `run(case) -> result` interface; keep the mock for fast CI.
- Per-model pricing and real token counts to replace the flat-rate estimate.
- Mine real production failures into new golden cases so the dataset stays
  honest over time.
- Trend history across runs (pass rate / cost / latency) and regression
  alerts in CI.

## Project structure

```text
agent-eval-suite/
├── main.py                     # CLI entry point
├── data/golden_dataset.json    # 12 golden cases
├── evals/
│   ├── agent.py                # mock agent + simulated tools (+ flawed mode)
│   ├── evaluator.py            # scoring, latency/cost estimates, aggregates
│   └── report.py               # console table, JSON + Markdown reports
├── failures.md                 # failure catalogue
├── docs/demo.svg               # terminal image from a real sample run
├── tests/test_evaluator.py     # 11 unittest tests
└── output/                     # generated reports (git-ignored)
```

## Built with

Python 3.10+ standard library only (`json`, `argparse`, `unittest`,
`pathlib`) · GitHub Actions CI · Mermaid diagrams. No third-party
dependencies, no API key.

## Contributing and changelog

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

## Author

Jasim Fahadh — Senior SDET / QA Automation Engineer (8+ years), Chennai.
Python, Robot Framework, Kafka, Kubernetes, telecom BSS, MCP-based agents.

## License

MIT — see [LICENSE](LICENSE).
