import pandas as pd
import pytest


def _assistant_types():
    pytest.importorskip("langgraph")
    from commerceiq.assistant.decision_assistant import AnalyticsDecisionAssistant, MetricDefinition

    return AnalyticsDecisionAssistant, MetricDefinition


def make_assistant(query_executor=None):
    AnalyticsDecisionAssistant, MetricDefinition = _assistant_types()
    rows = pd.DataFrame([
        {"event_date": "2021-01-01", "device_category": "mobile", "category": "A",
         "purchase_sessions": 20, "sessions": 100, "purchase_rate": 0.20},
        {"event_date": "2021-01-01", "device_category": "mobile", "category": "B",
         "purchase_sessions": 10, "sessions": 100, "purchase_rate": 0.10},
        {"event_date": "2021-01-01", "device_category": "desktop", "category": "A",
         "purchase_sessions": 30, "sessions": 100, "purchase_rate": 0.30},
    ])
    metric = MetricDefinition(
        name="purchase_conversion", mart="funnel", numerator="purchase_sessions",
        denominator="sessions", published_rate="purchase_rate",
        description="Purchase conversion rate by session.",
    )
    return AnalyticsDecisionAssistant({"funnel": rows}, [metric], query_executor=query_executor)


def test_assistant_runs_allowlisted_read_only_flow_and_filters_mobile():
    result = make_assistant().ask("Compare purchase conversion on mobile by category")
    assert result["status"] == "complete"
    assert {row["category"] for row in result["evidence"]["segments"]} == {"A", "B"}
    assert result["evidence"]["filters"] == {"device_category": "mobile"}
    assert "query_approved_mart" in [item["tool"] for item in result["tool_trace"]]


def test_assistant_abstains_for_unsupported_question():
    result = make_assistant().ask("Write a poem about winter")
    assert result["status"] == "abstained"
    assert result["evidence"] is None


def test_assistant_retries_one_transient_query_failure():
    attempts = {"count": 0}

    def flaky(frame, plan, max_rows):
        AnalyticsDecisionAssistant, _ = _assistant_types()
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise TimeoutError("temporary read timeout")
        return AnalyticsDecisionAssistant._read_only_query(frame, plan, max_rows)

    result = make_assistant(flaky).ask("Compare purchase conversion on mobile by category")
    assert result["status"] == "complete"
    assert attempts["count"] == 2


def test_assistant_abstains_when_published_rate_does_not_match_counts():
    assistant = make_assistant()
    assistant.marts["funnel"].loc[0, "purchase_rate"] = 0.99
    result = assistant.ask("Compare purchase conversion on mobile by category")
    assert result["status"] == "abstained"
    assert "reconcile" in result["message"]


def test_assistant_abstains_when_query_exceeds_row_limit():
    assistant = make_assistant()
    assistant.max_rows = 1
    result = assistant.ask("Compare purchase conversion on mobile by category")
    assert result["status"] == "abstained"
    assert result["evidence"] is None
