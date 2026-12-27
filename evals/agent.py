"""Deterministic mock AI test agent + simulated tools.

The agent under evaluation verifies an event pipeline. It is deliberately
rule-based (no LLM, no network) so eval runs are reproducible in CI.
A `flawed` mode injects classic agent mistakes so the evaluator's failure
reporting can be demonstrated with --demo-failures.
"""

from __future__ import annotations

# Simulated per-tool latency (ms). Reported latency includes this so slow
# paths (extra polls/retries) visibly cost more, without sleeping.
TOOL_LATENCY_MS = {
    "publish_event": 12,
    "poll_for_event": 25,
    "query_store": 18,
    "check_error_queue": 10,
    "assert_fields": 4,
    "report_result": 2,
}


class TransientError(Exception):
    """A retryable downstream error."""


class SimulatedTools:
    """Fake pipeline tools backed by the case's `environment` block."""

    def __init__(self, environment: dict) -> None:
        self.env = environment
        self.calls: list[dict] = []
        self.poll_attempts = 0
        self.query_attempts = 0
        self._transient_left = int(environment.get("transient_failures", 0))

    def _record(self, tool: str, **args) -> None:
        self.calls.append({"tool": tool, "args": args})

    @property
    def simulated_latency_ms(self) -> float:
        return float(sum(TOOL_LATENCY_MS[c["tool"]] for c in self.calls))

    def publish_event(self, event: dict) -> dict:
        self._record("publish_event", event_id=event.get("id"))
        if not self.env.get("payload_valid", True):
            return {"accepted": False, "reason": "rejected"}
        if not self.env.get("schema_valid", True):
            return {"accepted": False, "reason": "schema_error"}
        return {"accepted": True, "reason": None}

    def poll_for_event(self, event_id: str) -> bool:
        self._record("poll_for_event", event_id=event_id)
        self.poll_attempts += 1
        if not self.env.get("stored", False):
            return False
        return self.poll_attempts > int(self.env.get("delay_polls", 0))

    def query_store(self, customer_id: str) -> list[dict]:
        self._record("query_store", customer_id=customer_id)
        self.query_attempts += 1
        if self._transient_left > 0:
            self._transient_left -= 1
            raise TransientError("store temporarily unavailable")
        if not self.env.get("stored", False):
            return []
        amount = self.env.get("stored_amount")
        return [
            {"customer_id": customer_id, "amount": amount}
            for _ in range(int(self.env.get("record_count_raw", 1)))
        ]

    def check_error_queue(self) -> int:
        self._record("check_error_queue")
        return int(self.env.get("error_queue_count", 0))

    def assert_fields(self, event: dict, records: list[dict]) -> bool:
        self._record("assert_fields", event_id=event.get("id"))
        if not records:
            return False
        stored_amount = records[0].get("amount")
        if stored_amount is None:
            stored_amount = event.get("amount")
        return stored_amount == event.get("amount")

    def report_result(self, outcome: str) -> None:
        self._record("report_result", outcome=outcome)


class MockTestAgent:
    """Rule-based stand-in for an LLM test agent.

    flawed=True injects known failure modes (see failures.md):
    gives up after one poll, skips the error queue, does not de-duplicate,
    ignores field-assertion results, and never retries transient errors.
    """

    def __init__(self, flawed: bool = False) -> None:
        self.flawed = flawed
        self.max_polls = 1 if flawed else 5
        self.max_query_retries = 0 if flawed else 3

    def run(self, case: dict) -> dict:
        goal = case["goal"].lower()
        inp = case["input"]
        event = inp.get("event", {})
        tools = SimulatedTools(inp.get("environment", {}))
        fields: dict = {
            "stored": False,
            "record_count": 0,
            "duplicates_ignored": 0,
            "error_queue_count": 0,
            "amount_matches": False,
            "expected_count": int(inp.get("expected_count", 1)),
            "poll_attempts": 0,
            "query_attempts": 0,
        }

        def finish(outcome: str) -> dict:
            tools.report_result(outcome)
            fields["poll_attempts"] = tools.poll_attempts
            fields["query_attempts"] = tools.query_attempts
            return {
                "outcome": outcome,
                "tool_calls": tools.calls,
                "fields": fields,
                "simulated_latency_ms": tools.simulated_latency_ms,
            }

        # Tool selection: an error-queue goal must not query the store.
        if "error queue" in goal and not inp.get("publish"):
            fields["error_queue_count"] = tools.check_error_queue()
            return finish("error_queue_verified")

        if inp.get("publish"):
            published = tools.publish_event(event)
            if not published["accepted"]:
                if not self.flawed:
                    fields["error_queue_count"] = tools.check_error_queue()
                return finish(published["reason"])

            found = False
            for _ in range(self.max_polls):
                if tools.poll_for_event(event.get("id", "")):
                    found = True
                    break
            if not found:
                if not self.flawed:
                    fields["error_queue_count"] = tools.check_error_queue()
                return finish("missing_event_detected")

        # Query (with retry on transient errors unless flawed).
        records: list[dict] = []
        attempt = 0
        while True:
            try:
                records = tools.query_store(event.get("customer_id", ""))
                break
            except TransientError:
                attempt += 1
                if attempt > self.max_query_retries:
                    return finish("error")

        if not records:
            return finish("empty_result")

        fields["stored"] = True
        raw_count = len(records)
        if self.flawed:
            fields["record_count"] = raw_count
        else:
            # De-duplicate redeliveries of the same event id.
            fields["record_count"] = 1 if raw_count else 0
            fields["duplicates_ignored"] = max(0, raw_count - 1)

        checked = tools.assert_fields(event, records)
        if self.flawed:
            fields["amount_matches"] = True  # assertion result ignored
        else:
            fields["amount_matches"] = checked
            if not fields["amount_matches"]:
                return finish("assertion_failed")

        if fields["record_count"] < fields["expected_count"]:
            return finish("partial_failure")
        return finish("passed")
