"""Generate a repeatable seven-day Markdown report from curated SQL outputs."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views
from commerceiq.quality import require_columns, require_non_negative, validate_date_column, validate_rate


def _safe_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return (current - previous) / abs(previous)


def _fmt_number(value: Any, digits: int = 2) -> str:
    if value is None or pd.isna(value):
        return "Not available"
    return f"{value:,.{digits}f}"


def _aggregate_period(
    frame: pd.DataFrame, date_col: str, start: pd.Timestamp, end: pd.Timestamp,
    revenue_col: str, transactions_col: str, aov_col: str, active_customers_col: str,
) -> dict[str, float | int | None]:
    period = frame.loc[frame[date_col].between(start, end, inclusive="both")].copy()
    if period.empty:
        return {
            "revenue": None, "transactions": None, "aov": None,
            "active_customers": None, "days_with_data": 0,
        }
    revenue = float(pd.to_numeric(period[revenue_col], errors="coerce").sum(min_count=1))
    transactions = int(pd.to_numeric(period[transactions_col], errors="coerce").sum())
    aov_values = pd.to_numeric(period[aov_col], errors="coerce")
    weights = pd.to_numeric(period[transactions_col], errors="coerce").fillna(0)
    valid = aov_values.notna() & (weights > 0)
    aov = float(np.average(aov_values[valid], weights=weights[valid])) if valid.any() else None
    active = pd.to_numeric(period[active_customers_col], errors="coerce")
    active_mean = float(active.mean()) if active.notna().any() else None
    return {
        "revenue": revenue if pd.notna(revenue) else None,
        "transactions": transactions,
        "aov": aov,
        "active_customers": active_mean,
        "days_with_data": int(period[date_col].nunique()),
    }


def _period_change_line(name: str, current: float | None, previous: float | None) -> str:
    change = _safe_change(current, previous)
    return f"- **{name}:** {change:+.1%}" if change is not None else f"- **{name}:** Not available (insufficient comparison data)"


def build_weekly_report(
    weekly_kpis: pd.DataFrame,
    product_performance: pd.DataFrame | None = None,
    device_funnel: pd.DataFrame | None = None,
    customer_summary: pd.DataFrame | None = None,
    *,
    as_of: str | date | None = None,
    window_days: int = 7,
    contract: MetricContract | None = None,
    data_label: str = "Source data",
) -> str:
    """Build a Markdown report for an inclusive seven-day analytical window.

    Revenue/transaction/AOV and customer activity values are consumed from the
    daily SQL KPI output. AOV is aggregated as a transaction-weighted average of
    SQL-supplied daily AOV values; its underlying KPI definition remains in SQL.
    """
    if window_days != 7:
        raise ValueError("The reporting window is fixed at seven calendar days")
    c = contract or MetricContract(
        views={},
        columns={
            "event_date": "event_date", "revenue": "revenue", "transactions": "transactions",
            "aov": "aov", "active_customers": "active_customers", "category": "category",
            "add_to_cart_rate": "add_to_cart_rate", "device_category": "device_category",
            "stage": "stage", "stage_conversion_rate": "stage_conversion_rate",
            "customer_segment": "customer_segment", "purchase_frequency": "purchase_frequency",
            "purchase_recency_days": "purchase_recency_days",
        },
    )
    cols = c.columns
    date_col = cols["event_date"]
    required = [date_col, cols["revenue"], cols["transactions"], cols["aov"], cols["active_customers"]]
    require_columns(weekly_kpis, required, "weekly_kpis")
    validate_date_column(weekly_kpis, date_col, "weekly_kpis")
    require_non_negative(
        weekly_kpis, [cols["revenue"], cols["transactions"], cols["aov"], cols["active_customers"]],
        "weekly_kpis",
    )
    daily = weekly_kpis.copy()
    daily[date_col] = pd.to_datetime(daily[date_col]).dt.normalize()
    if daily[date_col].duplicated().any():
        raise ValueError("weekly_kpis must have at most one row per reporting date")
    if as_of is None:
        end = daily[date_col].max()
    else:
        end = pd.Timestamp(as_of).normalize()
    start = end - pd.Timedelta(days=6)
    previous_end = start - pd.Timedelta(days=1)
    previous_start = previous_end - pd.Timedelta(days=6)

    current = _aggregate_period(
        daily, date_col, start, end, cols["revenue"], cols["transactions"], cols["aov"], cols["active_customers"]
    )
    previous = _aggregate_period(
        daily, date_col, previous_start, previous_end, cols["revenue"], cols["transactions"], cols["aov"], cols["active_customers"]
    )

    product_table = "No product output supplied."
    product_observation = "Product observations are unavailable for this run."
    if product_performance is not None and not product_performance.empty:
        require_columns(product_performance, [cols["category"], cols["add_to_cart_rate"]], "product_performance")
        validate_rate(product_performance, cols["add_to_cart_rate"], "product_performance")
        grouped = (
            product_performance.groupby(cols["category"], dropna=False)[cols["add_to_cart_rate"]]
            .agg(["count", "median"]).reset_index()
            .sort_values("median", ascending=False)
            .head(5)
        )
        product_table = grouped.to_markdown(index=False, floatfmt=".3f")
        best = grouped.iloc[0]
        product_observation = (
            f"The highest median SQL add-to-cart rate among categories shown is "
            f"{best[cols['category']]} ({best['median']:.1%}; {int(best['count'])} products)."
        )

    funnel_table = "No device funnel output supplied."
    funnel_observation = "Device funnel observations are unavailable for this run."
    if device_funnel is not None and not device_funnel.empty:
        require_columns(
            device_funnel,
            [cols["device_category"], cols["stage"], cols["stage_conversion_rate"]],
            "device_funnel",
        )
        validate_rate(device_funnel, cols["stage_conversion_rate"], "device_funnel")
        funnel_table = device_funnel[
            [cols["device_category"], cols["stage"], cols["stage_conversion_rate"]]
        ].to_markdown(index=False, floatfmt=".3f")
        device_rates = device_funnel.groupby(cols["device_category"])[cols["stage_conversion_rate"]].mean()
        if len(device_rates) >= 2:
            high, low = device_rates.idxmax(), device_rates.idxmin()
            funnel_observation = (
                f"The highest mean across supplied device-stage rates is {high} "
                f"({device_rates.max():.1%}); the lowest is {low} ({device_rates.min():.1%}). "
                "This is descriptive across the supplied stages, not a stage-adjusted device effect."
            )

    customer_line = "Customer-level summary was not supplied."
    if customer_summary is not None and not customer_summary.empty:
        required_customer = [cols["purchase_frequency"], cols["purchase_recency_days"]]
        require_columns(customer_summary, required_customer, "customer_summary")
        require_non_negative(customer_summary, required_customer, "customer_summary")
        freq = pd.to_numeric(customer_summary[cols["purchase_frequency"]], errors="coerce")
        recency = pd.to_numeric(customer_summary[cols["purchase_recency_days"]], errors="coerce")
        customer_line = (
            f"The supplied customer snapshot contains {len(customer_summary):,} rows; "
            f"median SQL purchase frequency is {_fmt_number(freq.median())} and "
            f"median SQL recency is {_fmt_number(recency.median(), 0)} days. "
            "These are snapshot summaries, not necessarily customers active only in this week."
        )

    revenue = current["revenue"]
    transactions = current["transactions"]
    aov = current["aov"]
    report = f"""# Weekly commerce performance report

**Data label:** {data_label}  
**Reporting period:** {start.date().isoformat()} to {end.date().isoformat()} (7 calendar days)  
**Comparison period:** {previous_start.date().isoformat()} to {previous_end.date().isoformat()}  
**Days with data in period:** {current['days_with_data']} of 7

## Executive summary

- **Revenue:** {_fmt_number(revenue, 2)}
- **Transactions:** {_fmt_number(transactions, 0)}
- **Average order value (SQL daily AOV, transaction-weighted):** {_fmt_number(aov, 2)}
- **Average daily active customers (SQL metric):** {_fmt_number(current['active_customers'], 1)}

## Period-over-period performance

{_period_change_line('Revenue', current['revenue'], previous['revenue'])}
{_period_change_line('Transactions', current['transactions'], previous['transactions'])}
{_period_change_line('AOV', current['aov'], previous['aov'])}
{_period_change_line('Average daily active customers', current['active_customers'], previous['active_customers'])}

## Product and category observations

{product_observation}

{product_table}

## Funnel and device performance

{funnel_observation}

{funnel_table}

## Customer activity

{customer_line}

## Important findings and recommendations

1. Review category-level differences alongside product exposure volume; a high rate on low engagement may not represent the largest commercial opportunity.
2. Inspect stage-level device rates before changing the mobile or desktop journey. The descriptive device average above is not a causal estimate.
3. Use cohort retention and repeat-customer outputs to distinguish acquisition volume from sustained customer activity; do not infer lifetime value from observed-period spend.

## Data limitations

- This report is only as current as the supplied static analytical outputs. It does not trigger a scheduled refresh or fetch new transactions.
- Product, funnel and customer sections are omitted or limited when their corresponding curated outputs are not supplied.
- AOV is an aggregation of the SQL-provided daily AOV values weighted by daily SQL transaction counts; the canonical KPI formula remains owned by the SQL data contract.
- The prior-period comparison is shown only when matching source observations exist. Missing dates are not imputed.
- Customer rows may represent a historical snapshot; the report does not claim that every listed customer purchased in this reporting week.
- Replace the example field mappings with Account 1's authoritative SQL contract before interpreting business results.
"""
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a seven-day Markdown commerce report")
    parser.add_argument("--source", choices=["local", "bigquery"], default="local")
    parser.add_argument("--input-dir", type=Path, default=None)
    parser.add_argument("--contract", type=Path, default=Path("config/metric_contract.example.json"))
    parser.add_argument("--as-of", type=str, default=None)
    parser.add_argument("--output", type=Path, default=Path("reports/weekly_report.md"))
    args = parser.parse_args()
    contract = MetricContract.from_file(args.contract)
    frames = load_views(
        args.source,
        contract,
        input_dir=args.input_dir,
        required=["weekly_kpis", "product_performance", "device_funnel", "customer_summary"],
    )
    report = build_weekly_report(
        weekly_kpis=frames["weekly_kpis"],
        product_performance=frames["product_performance"],
        device_funnel=frames["device_funnel"],
        customer_summary=frames["customer_summary"],
        as_of=args.as_of,
        contract=contract,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Wrote weekly report to {args.output}")


if __name__ == "__main__":
    main()
