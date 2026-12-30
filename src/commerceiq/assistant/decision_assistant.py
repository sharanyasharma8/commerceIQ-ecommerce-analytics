"""LangGraph workflow for evidence-backed, read-only analytical questions.

The default planner is deterministic. An LLM planner can be injected, but all
query execution and validation remain in application code and use allow-listed
mart columns rather than generated SQL or arbitrary Python.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, TypedDict

import numpy as np
import pandas as pd
from langgraph.graph import END, START, StateGraph


@dataclass(frozen=True)
class MetricDefinition:
    name: str
    mart: str
    numerator: str
    denominator: str
    published_rate: str
    description: str
    dimensions: tuple[str, ...] = ("event_date", "device_category", "category")


class AssistantState(TypedDict, total=False):
    question: str
    plan: dict[str, Any]
    profile: dict[str, Any]
    result_frame: pd.DataFrame
    evidence: dict[str, Any]
    status: str
    message: str
    attempts: int
    error: str
    tool_trace: list[dict[str, Any]]


def profile_dataset(frame: pd.DataFrame, required_columns: list[str]) -> dict[str, Any]:
    """Return a bounded schema and coverage profile for an approved mart."""
    missing = sorted(set(required_columns) - set(frame.columns))
    dates = None
    if "event_date" in frame.columns and not frame.empty:
        parsed = pd.to_datetime(frame["event_date"], errors="coerce").dropna()
        if not parsed.empty:
            dates = {"start": parsed.min().date().isoformat(), "end": parsed.max().date().isoformat()}
    return {
        "row_count": int(len(frame)),
        "columns": list(frame.columns),
        "missing_required_columns": missing,
        "event_date_coverage": dates,
    }


def calculate_funnel_metrics(frame: pd.DataFrame, numerator: str, denominator: str) -> pd.Series:
    """Calculate a ratio from approved counts; preserve undefined denominators as NULL."""
    numerator_values = pd.to_numeric(frame[numerator], errors="coerce")
    denominator_values = pd.to_numeric(frame[denominator], errors="coerce")
    if numerator_values.isna().any() or denominator_values.isna().any():
        raise ValueError("Funnel counts contain missing or non-numeric values")
    if (numerator_values < 0).any() or (denominator_values < 0).any():
        raise ValueError("Funnel counts cannot be negative")
    return numerator_values.div(denominator_values.where(denominator_values > 0))


def compare_segments(
    frame: pd.DataFrame, dimensions: list[str], numerator: str, denominator: str
) -> pd.DataFrame:
    """Aggregate approved counts by dimensions before calculating the ratio."""
    grouped = frame.groupby(dimensions, dropna=False, observed=True) if dimensions else [((), frame)]
    records = []
    for key, group in grouped:
        values = key if isinstance(key, tuple) else (key,)
        row = dict(zip(dimensions, values))
        numerator_total = float(pd.to_numeric(group[numerator]).sum())
        denominator_total = float(pd.to_numeric(group[denominator]).sum())
        row.update({
            "numerator": numerator_total,
            "denominator": denominator_total,
            "rate": numerator_total / denominator_total if denominator_total > 0 else None,
            "source_rows": int(len(group)),
        })
        records.append(row)
    return pd.DataFrame(records)


class RuleBasedPlanner:
    """Select a known metric and safe dimensions from a plain-language question."""

    def plan(self, question: str, definitions: dict[str, MetricDefinition],
             marts: dict[str, pd.DataFrame]) -> dict[str, Any] | None:
        lowered = question.lower()
        metric = next(
            (definition for name, definition in definitions.items()
             if name.replace("_", " ") in lowered), None
        )
        if metric is None:
            metric = next(
                (definition for definition in definitions.values()
                 if "conversion" in lowered and "conversion" in definition.description.lower()),
                None,
            )
        if metric is None or metric.mart not in marts:
            return None
        frame = marts[metric.mart]
        dimensions = [column for column in metric.dimensions if column in frame.columns]
        filters = {}
        if "device_category" in frame.columns:
            selected = next((value for value in ("mobile", "desktop", "tablet") if value in lowered), None)
            if selected:
                filters["device_category"] = selected
        return {
            "metric": metric.name, "mart": metric.mart,
            "numerator": metric.numerator, "denominator": metric.denominator,
            "published_rate": metric.published_rate, "description": metric.description,
            "dimensions": dimensions, "filters": filters,
        }


class AnalyticsDecisionAssistant:
    """Run a bounded LangGraph workflow over caller-supplied approved mart data."""

    def __init__(self, marts: dict[str, pd.DataFrame], metrics: list[MetricDefinition], *,
                 planner: Any | None = None,
                 query_executor: Callable[[pd.DataFrame, dict[str, Any], int], pd.DataFrame] | None = None,
                 max_rows: int = 5000) -> None:
        if max_rows < 1:
            raise ValueError("max_rows must be positive")
        self.marts = {name: frame.copy() for name, frame in marts.items()}
        self.metrics = {metric.name: metric for metric in metrics}
        self.planner = planner or RuleBasedPlanner()
        self.query_executor = query_executor or self._read_only_query
        self.max_rows = max_rows
        self.graph = self._build_graph()

    @staticmethod
    def _read_only_query(frame: pd.DataFrame, plan: dict[str, Any], max_rows: int) -> pd.DataFrame:
        result = frame.copy()
        for column, value in plan["filters"].items():
            if column not in result.columns:
                raise ValueError(f"Filter column {column!r} is not present in the approved mart")
            result = result.loc[result[column].astype(str).str.lower().eq(value)]
        required = [plan["numerator"], plan["denominator"], plan["published_rate"], *plan["dimensions"]]
        missing = sorted(set(required) - set(result.columns))
        if missing:
            raise ValueError(f"Approved mart is missing query columns: {missing}")
        if len(result) > max_rows:
            raise ValueError(
                f"Approved mart query returned {len(result)} rows, above row limit {max_rows}; "
                "add narrower filters."
            )
        return result[required].copy()

    @staticmethod
    def _append_trace(state: AssistantState, name: str, status: str,
                      details: dict[str, Any]) -> list[dict[str, Any]]:
        trace = list(state.get("tool_trace", []))
        trace.append({"tool": name, "status": status, "details": details})
        return trace

    def _understand(self, state: AssistantState) -> AssistantState:
        plan = self.planner.plan(state["question"], self.metrics, self.marts)
        trace = self._append_trace(state, "select_metric_and_plan", "ok" if plan else "abstain", {
            "question": state["question"],
        })
        if plan is None:
            return {
                **state, "status": "abstained",
                "message": "The question does not map to an approved metric and mart.",
                "tool_trace": trace,
            }
        return {**state, "plan": plan, "status": "planned", "tool_trace": trace}

    def _profile(self, state: AssistantState) -> AssistantState:
        plan = state["plan"]
        frame = self.marts[plan["mart"]]
        required = [
            plan["numerator"], plan["denominator"], plan["published_rate"],
            *plan["dimensions"], *plan["filters"].keys(),
        ]
        profile = profile_dataset(frame, required)
        trace = self._append_trace(state, "profile_dataset", "ok", {
            "mart": plan["mart"], "rows": profile["row_count"],
        })
        if profile["row_count"] == 0 or profile["missing_required_columns"]:
            return {
                **state, "profile": profile, "status": "abstained",
                "message": "The approved mart is empty or does not satisfy its required schema.",
                "tool_trace": trace,
            }
        return {**state, "profile": profile, "status": "profiled", "tool_trace": trace}

    def _query(self, state: AssistantState) -> AssistantState:
        attempts = int(state.get("attempts", 0)) + 1
        plan = state["plan"]
        try:
            result = self.query_executor(self.marts[plan["mart"]], plan, self.max_rows)
            trace = self._append_trace(state, "query_approved_mart", "ok", {
                "mart": plan["mart"], "attempt": attempts, "rows": len(result),
            })
            return {
                **state, "result_frame": result, "attempts": attempts,
                "status": "queried", "tool_trace": trace, "error": "",
            }
        except (TimeoutError, ConnectionError) as exc:
            trace = self._append_trace(state, "query_approved_mart", "retryable_error", {
                "attempt": attempts, "error": str(exc),
            })
            return {
                **state, "attempts": attempts, "status": "retry" if attempts < 2 else "abstained",
                "error": str(exc), "message": "The mart query could not be completed.",
                "tool_trace": trace,
            }
        except Exception as exc:
            trace = self._append_trace(state, "query_approved_mart", "error", {
                "attempt": attempts, "error": str(exc),
            })
            return {
                **state, "attempts": attempts, "status": "abstained",
                "error": str(exc), "message": "The approved mart query failed validation.",
                "tool_trace": trace,
            }

    def _validate(self, state: AssistantState) -> AssistantState:
        plan = state["plan"]
        frame = state["result_frame"]
        if frame.empty:
            return {**state, "status": "abstained", "message": "The query returned no supporting rows."}
        computed = calculate_funnel_metrics(frame, plan["numerator"], plan["denominator"])
        published = pd.to_numeric(frame[plan["published_rate"]], errors="coerce")
        if published.isna().ne(computed.isna()).any():
            return {**state, "status": "abstained",
                    "message": "Published metric has inconsistent undefined values."}
        defined = computed.notna() & published.notna()
        if defined.any() and not np.allclose(computed.loc[defined], published.loc[defined],
                                             atol=0.0002, rtol=0):
            return {**state, "status": "abstained",
                    "message": "Published metric does not reconcile to its source counts."}
        return {**state, "status": "validated"}

    def _recommend(self, state: AssistantState) -> AssistantState:
        plan = state["plan"]
        dimensions = [column for column in plan["dimensions"] if column != "event_date"]
        grouped = compare_segments(state["result_frame"], dimensions,
                                   plan["numerator"], plan["denominator"])
        grouped = grouped.sort_values(["rate", "denominator"], ascending=[True, False],
                                      na_position="last")
        evidence = {
            "metric": plan["metric"], "definition": plan["description"],
            "filters": plan["filters"], "rows_examined": int(len(state["result_frame"])),
            "segments": grouped.head(20).to_dict(orient="records"),
            "interpretation": (
                "Descriptive segment comparison only. It does not establish why a metric changed "
                "or prove that a segment caused the change."
            ),
        }
        trace = self._append_trace(state, "prepare_recommendation", "ok", {
            "segments_reported": len(evidence["segments"]),
        })
        return {
            **state, "status": "complete", "evidence": evidence,
            "message": "Validated evidence prepared; no external action was taken.",
            "tool_trace": trace,
        }

    @staticmethod
    def _route_after_understand(state: AssistantState) -> str:
        return "profile" if state.get("status") == "planned" else "end"

    @staticmethod
    def _route_after_profile(state: AssistantState) -> str:
        return "query" if state.get("status") == "profiled" else "end"

    @staticmethod
    def _route_after_query(state: AssistantState) -> str:
        if state.get("status") == "retry":
            return "query"
        if state.get("status") == "queried":
            return "validate"
        return "end"

    @staticmethod
    def _route_after_validate(state: AssistantState) -> str:
        return "recommend" if state.get("status") == "validated" else "end"

    def _build_graph(self):
        graph = StateGraph(AssistantState)
        graph.add_node("understand", self._understand)
        graph.add_node("profile", self._profile)
        graph.add_node("query", self._query)
        graph.add_node("validate", self._validate)
        graph.add_node("recommend", self._recommend)
        graph.add_edge(START, "understand")
        graph.add_conditional_edges("understand", self._route_after_understand,
                                    {"profile": "profile", "end": END})
        graph.add_conditional_edges("profile", self._route_after_profile,
                                    {"query": "query", "end": END})
        graph.add_conditional_edges("query", self._route_after_query,
                                    {"query": "query", "validate": "validate", "end": END})
        graph.add_conditional_edges("validate", self._route_after_validate,
                                    {"recommend": "recommend", "end": END})
        graph.add_edge("recommend", END)
        return graph.compile()

    def ask(self, question: str) -> dict[str, Any]:
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")
        result = self.graph.invoke({
            "question": question.strip(), "status": "new", "attempts": 0, "tool_trace": [],
        })
        return {
            "status": result.get("status", "abstained"),
            "message": result.get("message", ""),
            "evidence": result.get("evidence"),
            "tool_trace": result.get("tool_trace", []),
            "profile": result.get("profile"),
        }
