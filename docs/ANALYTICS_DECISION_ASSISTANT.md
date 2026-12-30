# Customer analytics research and bounded decision assistant

The research extensions are independent from the historical GA4 marts. See the research guide for Online Retail II future-revenue prediction and randomized Hillstrom uplift evaluation.

## Bounded Analytics Decision Assistant

Install the optional workflow dependency:

    python -m pip install -e ".[agent]"

The current implementation is a first, deterministic LangGraph workflow. It accepts explicit MetricDefinition entries and caller-supplied approved DataFrame marts. The planner maps supported questions to registered metrics, profiles the mart schema and date coverage, runs a bounded row-limited read-only query, recomputes published ratios from source counts, and abstains if results do not reconcile. It retries one transient timeout/connection failure and records each step in a tool trace.

Example:

    import pandas as pd
    from commerceiq.assistant.decision_assistant import (
        AnalyticsDecisionAssistant,
        MetricDefinition,
    )

    funnel = pd.read_csv("path/to/approved_funnel_mart.csv")
    metric = MetricDefinition(
        name="purchase_conversion",
        mart="funnel",
        numerator="purchase_sessions",
        denominator="sessions",
        published_rate="session_purchase_conversion_rate",
        description="Purchase sessions divided by sessions.",
    )
    assistant = AnalyticsDecisionAssistant(
        {"funnel": funnel},
        [metric],
        max_rows=5000,
    )
    result = assistant.ask("Compare purchase conversion on mobile by category")

The included planner is rule-based, not an LLM; it does not yet query BigQuery/Postgres or search RAG metric definitions. It is not unrestricted SQL, Python execution or a general chat assistant. For a real deployment, connect a server-owned query executor to allowlisted read-only views, enforce user/project permissions in the backend, and add metric-definition retrieval. Any external action must use a separate human approval flow bound to the exact action payload. Unit tests use fixture rows only and do not represent live business performance.
