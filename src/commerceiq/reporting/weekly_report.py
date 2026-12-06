"""Generate a seven-day Markdown report from Account 1's canonical SQL marts."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views
from commerceiq.quality import require_columns, require_non_negative, require_non_null, require_unique, validate_date_column, validate_rate

DEFAULT_COLUMNS = {
    "event_date": "event_date",
    "revenue": "gross_revenue_usd",
    "transactions": "distinct_transactions",
    "aov": "average_order_value_usd",
    "active_users": "active_users",
    "purchasers": "purchasers",
    "category": "category",
    "product_view_events": "product_view_events",
    "add_to_cart_events": "add_to_cart_events",
    "device_category": "device_category",
    "view_to_cart_rate": "view_to_cart_rate",
    "cart_to_checkout_rate": "cart_to_checkout_rate",
    "checkout_to_purchase_rate": "checkout_to_purchase_rate",
    "session_purchase_conversion_rate": "session_purchase_conversion_rate",
    "frequency_transactions": "frequency_transactions",
    "recency_days": "recency_days",
    "monetary_value_usd": "monetary_value_usd",
}


def _field(contract: MetricContract, key: str) -> str:
    return contract.columns.get(key, DEFAULT_COLUMNS.get(key, key))


def _safe_change(current: float | None, previous: float | None) -> float | None:
    if current is None or previous is None or previous == 0:
        return None
    return (current - previous) / abs(previous)


def _fmt_number(value: Any, digits: int = 2) -> str:
    if value is None or pd.isna(value):
        return "Not available"
    return f"{value:,.{digits}f}"


def _aggregate_period(
    frame: pd.DataFrame,
    date_col: str,
    start: pd.Timestamp,
    end: pd.Timestamp,
    revenue_col: str,
    transactions_col: str,
    aov_col: str,
    active_users_col: str,
    purchasers_col: str,
) -> dict[str, float | int | None]:
    period = frame.loc[frame[date_col].between(start, end, inclusive="both")].copy()
    if period.empty:
        return {
            "revenue": None, "transactions": None, "mean_daily_aov": None,
            "mean_daily_active_users": None, "mean_daily_purchasers": None, "days_with_data": 0,
        }
    revenue_values = pd.to_numeric(period[revenue_col], errors="coerce")
    revenue = revenue_values.sum(min_count=1)
    transactions = int(pd.to_numeric(period[transactions_col], errors="coerce").sum())
    # The canonical mart does not expose the count of revenue-qualified transactions.
    # Therefore a period-level AOV is not reconstructed; only the mean daily SQL AOV is shown.
    aov_values = pd.to_numeric(period[aov_col], errors="coerce")
    active = pd.to_numeric(period[active_users_col], errors="coerce")
    purchasers = pd.to_numeric(period[purchasers_col], errors="coerce")
    return {
        "revenue": float(revenue) if pd.notna(revenue) else None,
        "transactions": transactions,
        "mean_daily_aov": float(aov_values.mean()) if aov_values.notna().any() else None,
        "mean_daily_active_users": float(active.mean()) if active.notna().any() else None,
        "mean_daily_purchasers": float(purchasers.mean()) if purchasers.notna().any() else None,
        "days_with_data": int(period[date_col].nunique()),
    }


def _period_change_line(name: str, current: float | None, previous: float | None) -> str:
    change = _safe_change(current, previous)
    return f"- **{name}:** {change:+.1%}" if change is not None else f"- **{name}:** Not available (insufficient comparison data)"


def build_weekly_report(
    daily_kpis: pd.DataFrame,
    product_performance: pd.DataFrame | None = None,
    funnel_performance: pd.DataFrame | None = None,
    customer_rfm: pd.DataFrame | None = None,
    *,
    as_of: str | None = None,
    window_days: int = 7,
    contract: MetricContract | None = None,
    data_label: str = "Source data",
) -> str:
    """Build a fixed seven-calendar-day report using source SQL metric fields.

    Revenue and transaction counts are period sums of the supplied daily mart
    fields. AOV is reported as the mean available daily SQL AOV, not recalculated
    for the whole week because v1.0 does not expose the non-null-revenue
    transaction denominator required for a valid period-level weighted AOV.
    """
    if window_days != 7:
        raise ValueError("The reporting window is fixed at seven calendar days")
    c = contract or MetricContract(views={}, columns=DEFAULT_COLUMNS)
    col = lambda key: _field(c, key)
    date_col = col("event_date")
    revenue_col = col("revenue")
    transactions_col = col("transactions")
    aov_col = col("aov")
    active_col = col("active_users")
    purchasers_col = col("purchasers")

    required = [date_col, revenue_col, transactions_col, aov_col, active_col, purchasers_col]
    require_columns(daily_kpis, required, "mart_daily_kpis")
    validate_date_column(daily_kpis, date_col, "mart_daily_kpis")
    require_unique(daily_kpis, [date_col], "mart_daily_kpis")
    require_non_null(daily_kpis, [transactions_col, active_col, purchasers_col], "mart_daily_kpis")
    require_non_negative(
        daily_kpis, [revenue_col, aov_col], "mart_daily_kpis", allow_null=True
    )
    require_non_negative(
        daily_kpis, [transactions_col, active_col, purchasers_col], "mart_daily_kpis"
    )
    daily = daily_kpis.copy()
    daily[date_col] = pd.to_datetime(daily[date_col]).dt.normalize()
    end = daily[date_col].max() if as_of is None else pd.Timestamp(as_of).normalize()
    start = end - pd.Timedelta(days=6)
    previous_end = start - pd.Timedelta(days=1)
    previous_start = previous_end - pd.Timedelta(days=6)

    current = _aggregate_period(
        daily, date_col, start, end, revenue_col, transactions_col, aov_col, active_col, purchasers_col
    )
    previous = _aggregate_period(
        daily, date_col, previous_start, previous_end, revenue_col, transactions_col,
        aov_col, active_col, purchasers_col
    )

    product_section = "No product output supplied."
    product_observation = "Product observations are unavailable for this run."
    if product_performance is not None and not product_performance.empty:
        category_col = col("category")
        view_col = col("product_view_events")
        cart_col = col("add_to_cart_events")
        require_columns(product_performance, [category_col, view_col, cart_col], "mart_product_performance")
        grouped = (
            product_performance.groupby(category_col, dropna=False)
            .agg(
                products=(cart_col, "size"),
                median_product_view_events=(view_col, "median"),
                median_add_to_cart_events=(cart_col, "median"),
            )
            .reset_index()
            .sort_values("median_add_to_cart_events", ascending=False)
        )
        product_section = grouped.to_markdown(index=False, floatfmt=".2f")
        if not grouped.empty:
            best = grouped.iloc[0]
            product_observation = (
                f"{best[category_col]} has the highest median product-level add-to-cart event count "
                f"({best['median_add_to_cart_events']:.1f} across {int(best['products'])} products)."
            )

    funnel_section = "No funnel output supplied."
    funnel_observation = "Funnel observations are unavailable for this run."
    if funnel_performance is not None and not funnel_performance.empty:
        device_col = col("device_category")
        rate_cols = [col(key) for key in [
            "view_to_cart_rate", "cart_to_checkout_rate", "checkout_to_purchase_rate",
            "session_purchase_conversion_rate",
        ]]
        require_columns(funnel_performance, [device_col] + rate_cols, "mart_funnel_performance")
        for rate in rate_cols:
            validate_rate(funnel_performance, rate, "mart_funnel_performance")
        grouped = funnel_performance.groupby(device_col, dropna=False)[rate_cols].median().reset_index()
        funnel_section = grouped.to_markdown(index=False, floatfmt=".3f")
        if len(grouped) >= 2:
            first_rate = rate_cols[0]
            high = grouped.loc[grouped[first_rate].idxmax()]
            low = grouped.loc[grouped[first_rate].idxmin()]
            funnel_observation = (
                f"Across the source rows, the median view-to-cart SQL rate is highest on {high[device_col]} is highest "
                f"({high[first_rate]:.1%}) and {low[device_col]} is lowest ({low[first_rate]:.1%})."
            )

    customer_line = "Customer RFM snapshot was not supplied."
    if customer_rfm is not None and not customer_rfm.empty:
        frequency_col, recency_col, monetary_col = col("frequency_transactions"), col("recency_days"), col("monetary_value_usd")
        require_columns(customer_rfm, [frequency_col, recency_col, monetary_col], "mart_customer_rfm")
        require_non_negative(customer_rfm, [frequency_col, recency_col], "mart_customer_rfm")
        frequency = pd.to_numeric(customer_rfm[frequency_col], errors="coerce")
        recency = pd.to_numeric(customer_rfm[recency_col], errors="coerce")
        monetary = pd.to_numeric(customer_rfm[monetary_col], errors="coerce")
        repeat_count = int((frequency > 1).sum())
        customer_line = (
            f"The supplied RFM snapshot contains {len(customer_rfm):,} customers; "
            f"{repeat_count:,} have more than one observed transaction. Median observed frequency is "
            f"{_fmt_number(frequency.median())}, median recency is {_fmt_number(recency.median(), 0)} days, "
            f"and median observed monetary value is USD {_fmt_number(monetary.median())}. "
            "These are sample-window RFM values, not lifetime or weekly-active customer counts."
        )

    report = f"""# Weekly commerce performance report

**Data label:** {data_label}  
**Reporting period:** {start.date().isoformat()} to {end.date().isoformat()} (7 calendar days)  
**Comparison period:** {previous_start.date().isoformat()} to {previous_end.date().isoformat()}  
**Days with data in period:** {current['days_with_data']} of 7

## Executive summary

- **Gross revenue (USD):** {_fmt_number(current['revenue'], 2)}
- **Distinct transactions:** {_fmt_number(current['transactions'], 0)}
- **Mean daily SQL average order value (USD):** {_fmt_number(current['mean_daily_aov'], 2)}
- **Mean daily active users (SQL metric):** {_fmt_number(current['mean_daily_active_users'], 1)}
- **Mean daily purchasers (SQL metric):** {_fmt_number(current['mean_daily_purchasers'], 1)}

## Period-over-period performance

{_period_change_line('Gross revenue', current['revenue'], previous['revenue'])}
{_period_change_line('Distinct transactions', current['transactions'], previous['transactions'])}
{_period_change_line('Mean daily SQL AOV', current['mean_daily_aov'], previous['mean_daily_aov'])}
{_period_change_line('Mean daily active users', current['mean_daily_active_users'], previous['mean_daily_active_users'])}

## Product and category observations

{product_observation}

{product_section}

The v1.0 product mart publishes item-row event counts and distinct user counts, but no product-level add-to-cart rate or price band. Absolute add-to-cart event counts are not a conversion probability; no product conversion rate or price band is inferred in Python.

## Funnel and device performance

{funnel_observation}

{funnel_section}

Rates above are medians across SQL source rows grouped by device. Source rows are split by date, operating system and browser; these medians are not re-aggregated weekly rates.

## Customer activity

{customer_line}

## Important findings and recommendations

1. Use product event volumes alongside exposure and stock context; absolute add-to-cart event counts are not conversion probabilities.
2. Locate device-stage differences using the SQL-provided funnel transition rates, then inspect the affected journey and denominator coverage.
3. Compare cohort retention at equivalent cohort ages and use RFM recency/frequency as observed-window descriptors, not lifetime value or predicted propensity.

## Data limitations

- This report uses supplied static analytical outputs; it does not trigger a scheduled refresh or fetch new transactions.
- Account 1's v1.0 contract defines the six marts and their grains in `docs/data_contract.md`. All source rates are passed through from SQL.
- Period AOV is not recalculated: the daily mart does not publish the count of transactions with non-null revenue needed to construct a valid weekly weighted AOV. The mean daily SQL AOV is shown instead.
- NULL revenue/AOV values are preserved and may reduce the number of days included in averages.
- Customer RFM metrics are limited to the source observation window and should not be interpreted as lifetime behaviour.
- Any comparison is only valid when the required source dates and dimensions are present; missing dates are not imputed.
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
        required=["daily_kpis", "product_performance", "funnel_performance", "customer_rfm"],
    )
    report = build_weekly_report(
        daily_kpis=frames["daily_kpis"],
        product_performance=frames["product_performance"],
        funnel_performance=frames["funnel_performance"],
        customer_rfm=frames["customer_rfm"],
        as_of=args.as_of,
        contract=contract,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Wrote weekly report to {args.output}")


if __name__ == "__main__":
    main()