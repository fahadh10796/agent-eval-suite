# Failure Catalogue

How an AI test agent fails, how this suite detects it, and how to fix it.
Run `python3 main.py --demo-failures` to see most of these reproduced by the
deliberately flawed agent mode; the generated report groups them by category.

| # | Failure type | Example case | Symptom | Detection in this suite | Mitigation |
|---|---|---|---|---|---|
| 1 | Premature timeout | `timeout-001` | Agent polls once, declares the event missing while a slow downstream is still processing | Outcome `missing_event_detected` instead of `passed`; `poll_attempts > 1` assertion | Poll with a deadline + backoff sized to downstream SLO, not a single check |
| 2 | Skipped error queue | `bad-001`, `schema-001`, `missing-001` | Agent reports rejection/missing without verifying where the event actually went | `check_error_queue` missing from tool sequence; `error_queue_count` assertion | Always check the error queue before concluding an event was rejected or lost |
| 3 | Duplicate blindness | `duplicate-001` | Redelivered event counted twice; record count inflated | `record_count == 1` and `duplicates_ignored == 1` assertions | De-duplicate by event id; assert idempotency, not just presence |
| 4 | Ignored field assertions | `assert-001` | Agent confirms a record exists but ignores field-value mismatches, so a wrong amount passes | Outcome `passed` instead of `assertion_failed`; `amount_matches == false` assertion | Assert field-level values, not only existence, and act on the result |
| 5 | No transient retry | `recovery-001` | One temporary store error fails the whole verification | Outcome `error` instead of `passed`; `query_attempts > 1` assertion | Bounded retry with backoff on transient errors only |
| 6 | Wrong tool selection | `tool-001` | Agent queries the store for an error-queue question (or vice versa) | `tool_called` / `tool_not_called` assertions + exact tool sequence | Constrain tool choice by task type; evaluate tool selection, not just final answer |
| 7 | False pass on partial data | `partial-001` | One of two expected records stored, agent still reports success | Outcome must be `partial_failure`; `record_count` vs `expected_count` | Compare found count against expected count before passing |
| 8 | Empty-result crash/confusion | `empty-001` | No records treated as an error, or agent publishes when asked only to query | Outcome `empty_result`; `tool_not_called: publish_event` assertion | Distinguish "empty" from "error"; respect read-only goals |
| 9 | Schema vs payload confusion | `schema-001` vs `bad-001` | All rejections lumped into one outcome, hiding the root cause | Distinct expected outcomes (`schema_error` vs `rejected`) | Classify rejection reasons; report the specific cause |
| 10 | Silent cost/latency creep | all cases | Extra polls/retries/tool calls quietly raise latency and token cost | Per-case `latency_ms`, `estimated_tokens`, `estimated_cost_usd` in every report | Track cost/latency per case in CI; alert on regressions, not just pass rate |

## Reading a failure

Each failed case in `output/report.md` shows, in order:

1. **Tool-call diff** — expected vs actual sequence (consecutive repeats
   collapsed, so poll/retry counts are asserted via fields instead).
2. **Outcome diff** — expected vs actual final outcome.
3. **Assertion diffs** — name, expected, and actual for every failed
   assertion.

That order mirrors debugging: *did it do the right things, did it conclude
the right thing, and which specific checks broke?*
