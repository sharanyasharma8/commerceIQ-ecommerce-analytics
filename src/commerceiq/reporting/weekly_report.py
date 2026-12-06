"""Generate a seven-day report from Account 1's canonical SQL marts."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from commerceiq.analysis.product import category_price_band_comparison, device_funnel_comparison
from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views
from commerceiq.quality import (
    require_columns,
    require_nonempty,
    require_non_negative,
    require_finite_numeric,
    require_non_null,
    require_unique,
    validate_date_column,
)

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
    "snapshot_date": "snapshot_date",
    "customer_id": "customer_id",
}


def _field(contract: MetricContract, key: str) -> str:
    return contract.columns.get(key, DEFAULT_COLUMNS.get(key, key))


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
) -> dict[str, Any]:
    expected_dates = pd.date_range(start, end, freq="D")
    period = frame.loc[frame[date_col].between(start, end, inclusive="both")].copy()
    observed_dates = pd.DatetimeIndex(period[date_col].drop_duplicates().sort_values())
    full_dates = len(observed_dates) == 7 and observed_dates.equals(expected_dates)

    def numeric(column: str) -> pd.Series:
        return pd.to_numeric(period[column], errors="coerce")

    revenue_values = numeric(revenue_col)
    transaction_values = numeric(transactions_col)
    aov_values = numeric(aov_col)
    active_values = numeric(active_users_col)
    purchaser_values = numeric(purchasers_col)

    revenue_complete = bool(full_dates and len(revenue_values) == 7 and revenue_values.notna().all())
    transaction_complete = bool(
        full_dates and len(transaction_values) == 7 and transaction_values.notna().all()
    )
    aov_complete = bool(full_dates and len(aov_values) == 7 and aov_values.notna().all())
    active_complete = bool(full_dates and len(active_values) == 7 and active_values.notna().all())
    purchaser_complete = bool(
        full_dates and len(purchaser_values) == 7 and purchaser_values.notna().all()
    )

    return {
        "revenue": float(revenue_values.sum()) if revenue_complete else None,
        "transactions": int(transaction_values.sum()) if transaction_complete else None,
        "mean_daily_aov": float(aov_values.mean()) if aov_complete else None,
        "mean_daily_active_users": float(active_values.mean()) if active_complete else None,
        "mean_daily_purchasers": float(purchaser_values.mean()) if purchaser_complete else None,
        "days_with_data": int(len(observed_dates)),
        "full_dates": full_dates,
        "revenue_complete": revenue_complete,
        "transactions_complete": transaction_complete,
        "aov_complete": aov_complete,
        "active_complete": active_complete,
        "purchasers_complete": purchaser_complete,
    }


def _period_change_line(
    name: str,
    current: float | None,
    previous: float | None,
    comparable: bool,
) -> str:
    if not comparable or current is None or previous is None or previous == 0:
        return f"- **{name}:** Not available (both seven-day periods need complete, valid source coverage)"
    change = (current - previous) / abs(previous)
    return f"- **{name}:** {change:+.1%}"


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

    AOV is the mean of the seven daily SQL AOV values, not a reconstructed
    weekly weighted AOV. Each reported seven-day mean is suppressed unless all
    seven source dates and all seven values for that metric are present.
    Period comparisons require complete coverage in both seven-day windows.
    """
    if window_days != 7:
        raise ValueError("The reporting window is fixed at seven calendar days")
    require_nonempty(daily_kpis, "mart_daily_kpis")
    metric_contract = contract or MetricContract(views={}, columns=DEFAULT_COLUMNS)
    date_col = _field(metric_contract, "event_date")
    revenue_col = _field(metric_contract, "revenue")
    transactions_col = _field(metric_contract, "transactions")
    aov_col = _field(metric_contract, "aov")
    active_col = _field(metric_contract, "active_users")
    purchasers_col = _field(metric_contract, "purchasers")

    required = [
        date_col, revenue_col, transactions_col, aov_col, active_col, purchasers_col
    ]
    require_columns(daily_kpis, required, "mart_daily_kpis")
    validate_date_column(daily_kpis, date_col, "mart_daily_kpis")
    require_unique(daily_kpis, [date_col], "mart_daily_kpis")
    require_non_null(
        daily_kpis, [transactions_col, active_col, purchasers_col], "mart_daily_kpis"
    )
    require_finite_numeric(
        daily_kpis, [revenue_col, aov_col], "mart_daily_kpis", allow_null=True
    )
    require_non_negative(
        daily_kpis, [transactions_col, active_col, purchasers_col], "mart_daily_kpis"
    )

    daily = daily_kpis.copy()
    daily[date_col] = pd.to_datetime(daily[date_col], errors="raise").dt.normalize()
    try:
        end = daily[date_col].max() if as_of is None else pd.Timestamp(as_of).normalize()
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid report as_of date: {as_of}") from exc
    if pd.isna(end):
        raise ValueError("Cannot infer reporting date from an empty daily KPI date column")
    start = end - pd.Timedelta(days=6)
    previous_end = start - pd.Timedelta(days=1)
    previous_start = previous_end - pd.Timedelta(days=6)

    current = _aggregate_period(
        daily, date_col, start, end, revenue_col, transactions_col, aov_col,
        active_col, purchasers_col,
    )
    previous = _aggregate_period(
        daily, date_col, previous_start, previous_end, revenue_col, transactions_col,
        aov_col, active_col, purchasers_col,
    )

    product_section = "No product-performance output supplied."
    product_observation = "Product observations are unavailable for this run."
    product_rows = (
        f"{len(product_performance)} product rows (full-window snapshot; no event-date column)"
        if product_performance is not None
        else "not supplied"
    )
    if product_performance is not None and product_performance.empty:
        product_section = "mart_product_performance returned zero rows for the supplied extract."
        product_observation = "No product observations are available because the supplied mart is empty."
    if product_performance is not None and not product_performance.empty:
        # The product mart is a full-window snapshot and its action fields are
        # item rows. Consume the exact Account 1 source names; do not alias them
        # to daily event-count names.
        category_column = _field(metric_contract, "category")
        product_table = category_price_band_comparison(product_performance)
        if not product_table.empty:
            strongest = product_table.sort_values(
                "median_add_to_cart_item_rows", ascending=False
            ).iloc[0]
            product_observation = (
                f"Across the full observation window in the product mart, {strongest[category_column]} "
                f"has the highest category median add-to-cart item-row count "
                f"({strongest['median_add_to_cart_item_rows']:.1f} per product; "
                f"{int(strongest['product_count'])} products). This is not a weekly rate."
            )
        product_section = product_table.to_markdown(index=False, floatfmt=".2f")

    funnel_observation = "No funnel rows were supplied."
    funnel_section = "No funnel output supplied."
    funnel_coverage = "No funnel date coverage is available."
    if funnel_performance is not None and funnel_performance.empty:
        funnel_section = "mart_funnel_performance returned zero rows for the supplied extract."
        funnel_observation = "No funnel observations are available because the supplied mart is empty."
    funnel_rows = pd.DataFrame()
    if funnel_performance is not None and not funnel_performance.empty:
        funnel_date = _field(metric_contract, "event_date")
        require_columns(funnel_performance, [funnel_date], "mart_funnel_performance")
        validate_date_column(funnel_performance, funnel_date, "mart_funnel_performance")
        funnel_dates = pd.to_datetime(funnel_performance[funnel_date], errors="raise").dt.normalize()
        all_funnel_dates = pd.DatetimeIndex(funnel_dates.drop_duplicates().sort_values())
        funnel_coverage = (
            f"Funnel mart source rows: {len(funnel_performance)}; full extract date coverage: "
            f"{all_funnel_dates.min().date()} to {all_funnel_dates.max().date()}. "
        )
        funnel_rows = funnel_performance.loc[funnel_dates.between(start, end)].copy()
        if funnel_rows.empty:
            funnel_observation = (
                f"No funnel rows fall within the requested reporting period "
                f"({start.date()} to {end.date()}); check the source extract's date coverage."
            )
            funnel_section = "No mart_funnel_performance rows were available in the seven-day period."
        else:
            in_period_dates = pd.DatetimeIndex(
                pd.to_datetime(funnel_rows[funnel_date], errors="raise").dt.normalize().drop_duplicates().sort_values()
            )
            funnel_coverage = (
                f"{funnel_coverage}Within the requested week: {in_period_dates.min().date()} "
                f"to {in_period_dates.max().date()} ({len(in_period_dates)} distinct dates; "
                f"{len(funnel_rows)} source rows)." 
            )
            # The analysis helper expects the canonical date/dimension/rate/count names.
            rename = {
                _field(metric_contract, "event_date"): "event_date",
                _field(metric_contract, "device_category"): "device_category",
                _field(metric_contract, "sessions"): "sessions",
            }
            funnel_rows = funnel_rows.rename(
                columns={source: target for source, target in rename.items() if source != target}
            )
            device_summary = device_funnel_comparison(funnel_rows)
            funnel_section = device_summary.to_markdown(index=False, floatfmt=".3f")
            if len(device_summary) >= 2:
                first_rate = "view_to_cart_rate"
                valid = device_summary.dropna(subset=[first_rate])
                if len(valid) >= 2:
                    high = valid.loc[valid[first_rate].idxmax()]
                    low = valid.loc[valid[first_rate].idxmin()]
                    funnel_observation = (
                        f"For {start.date()} to {end.date()}, the median view-to-cart SQL rate "
                        f"was highest for {high['device_category']} ({high[first_rate]:.1%}) and "
                        f"lowest for {low['device_category']} ({low[first_rate]:.1%})."
                    )
                else:
                    funnel_observation = "Not enough non-null device rates in this reporting period."
            else:
                funnel_observation = "Fewer than two device categories were present in this reporting period."

    customer_line = "Customer RFM snapshot was not supplied."
    if customer_rfm is not None and customer_rfm.empty:
        customer_line = "mart_customer_rfm returned zero rows for the supplied extract."
    if customer_rfm is not None and not customer_rfm.empty:
        customer_id_col = _field(metric_contract, "customer_id")
        frequency_col = _field(metric_contract, "frequency_transactions")
        recency_col = _field(metric_contract, "recency_days")
        monetary_col = _field(metric_contract, "monetary_value_usd")
        require_columns(
            customer_rfm,
            [customer_id_col, frequency_col, recency_col, monetary_col],
            "mart_customer_rfm",
        )
        require_non_null(
            customer_rfm, [customer_id_col, frequency_col, recency_col], "mart_customer_rfm"
        )
        require_unique(customer_rfm, [customer_id_col], "mart_customer_rfm")
        snapshot_col = _field(metric_contract, "snapshot_date")
        snapshot = customer_rfm.copy()
        if snapshot_col in snapshot.columns:
            validate_date_column(snapshot, snapshot_col, "mart_customer_rfm")
            snapshot_dates = pd.to_datetime(snapshot[snapshot_col], errors="raise").dt.normalize()
            snapshot = snapshot.loc[snapshot_dates <= end].copy()
            if snapshot.empty:
                customer_line = (
                    f"No RFM snapshot exists on or before the reporting end date {end.date()}."
                )
        if not snapshot.empty:
            frequency = pd.to_numeric(snapshot[frequency_col], errors="coerce")
            recency = pd.to_numeric(snapshot[recency_col], errors="coerce")
            monetary = pd.to_numeric(snapshot[monetary_col], errors="coerce")
            require_non_negative(snapshot, [frequency_col, recency_col], "mart_customer_rfm")
            require_finite_numeric(snapshot, [monetary_col], "mart_customer_rfm", allow_null=True)
            if frequency.isna().any() or recency.isna().any():
                raise ValueError("mart_customer_rfm frequency and recency must be numeric and non-null")
            if (frequency < 1).any() or (frequency % 1 != 0).any():
                raise ValueError("mart_customer_rfm frequency_transactions must be positive integers")
            if (recency % 1 != 0).any():
                raise ValueError("mart_customer_rfm recency_days must be integer days")
            if snapshot_col in snapshot.columns and snapshot[snapshot_col].nunique() > 1:
                raise ValueError("mart_customer_rfm contains multiple snapshot dates; select one snapshot before reporting")
            repeat_count = int((frequency > 1).sum())
            customer_line = (
                f"The latest supplied RFM snapshot on or before the report end contains "
                f"{len(snapshot):,} customers; {repeat_count:,} have more than one observed "
                f"transaction. Median observed frequency is {_fmt_number(frequency.median())}, "
                f"median recency is {_fmt_number(recency.median(), 0)} days, and median observed "
                f"monetary value is USD {_fmt_number(monetary.median())}. "
                "These are snapshot values, not weekly-active or lifetime customer metrics."
            )

    comparison_valid = bool(current["full_dates"] and previous["full_dates"])
    revenue_valid = comparison_valid and current["revenue_complete"] and previous["revenue_complete"]
    transactions_valid = (
        comparison_valid and current["transactions_complete"] and previous["transactions_complete"]
    )
    aov_valid = comparison_valid and current["aov_complete"] and previous["aov_complete"]
    active_valid = comparison_valid and current["active_complete"] and previous["active_complete"]

    report = f"""# Weekly commerce performance report

**Data label:** {data_label}  
**Daily KPI mart source rows:** {len(daily)}  
**Daily KPI extract date coverage:** {daily[date_col].min().date()} to {daily[date_col].max().date()}  
**Reporting period:** {start.date().isoformat()} to {end.date().isoformat()} (7 calendar days)  
**Current period dates with source rows:** {current['days_with_data']} of 7  
**Comparison period:** {previous_start.date().isoformat()} to {previous_end.date().isoformat()}  
**Comparison period dates with source rows:** {previous['days_with_data']} of 7

## Executive summary

- **Gross revenue (USD):** {_fmt_number(current['revenue'], 2)}
- **Distinct transactions:** {_fmt_number(current['transactions'], 0)}
- **Mean daily SQL average order value (USD):** {_fmt_number(current['mean_daily_aov'], 2)}
- **Mean daily active users (SQL metric):** {_fmt_number(current['mean_daily_active_users'], 1)}
- **Mean daily purchasers (SQL metric):** {_fmt_number(current['mean_daily_purchasers'], 1)}

Where a period is incomplete, or a metric is NULL for one or more dates, the corresponding seven-day total is reported as unavailable rather than treating missing values as zero.

## Period-over-period performance

{_period_change_line('Gross revenue', current['revenue'], previous['revenue'], revenue_valid)}
{_period_change_line('Distinct transactions', current['transactions'], previous['transactions'], transactions_valid)}
{_period_change_line('Mean daily SQL AOV', current['mean_daily_aov'], previous['mean_daily_aov'], aov_valid)}
{_period_change_line('Mean daily active users', current['mean_daily_active_users'], previous['mean_daily_active_users'], active_valid)}

## Product and category observations

**Product mart source rows:** {product_rows}

{product_observation}

{product_section}

The product mart is aggregated over the available source observation window and has no event-date dimension. These are source-window product/category counts, not a seven-day slice. Product-level add-to-cart conversion and price-band fields are not in the v1.0 contract.

## Funnel and device performance

{funnel_coverage}

{funnel_observation}

{funnel_section}

Funnel observations above are restricted to the reporting seven-day dates and use SQL-supplied rates. The summary uses medians across source rows, not a re-aggregated weekly conversion rate.

## Customer activity

{customer_line}

RFM is a snapshot from the historical source window and is not a weekly-active customer count.

## Important findings and recommendations

1. Use category and product activity counts with inventory and product-context checks; do not treat absolute add-to-cart counts as conversion probabilities.
2. Check the device-stage rows and session denominators before attributing a funnel gap to journey friction.
3. Compare cohort retention at equivalent cohort ages and use snapshot RFM frequency/recency as descriptive lifecycle context only.

## Data limitations

- This report uses supplied static analytical outputs. It does not trigger a scheduled refresh or fetch new transactions.
- Revenue/transaction values are only shown as seven-day totals when all seven daily rows and required values are available. Missing dates and NULL financials are not imputed as zero.
- Period comparisons are emitted only when both seven-day windows are complete and the compared metric is valid on all seven dates.
- Period AOV is not reconstructed. The daily mart does not publish the count of revenue-qualified transactions needed for a valid weekly weighted AOV; the mean of daily SQL AOV values is shown only when all seven dates and values are available.
- Product and customer RFM marts do not contain daily rows; those sections describe the full product source window and the latest RFM snapshot on or before the reporting end date.
- Account 1's SQL contract remains the authority for KPI definitions. Python passes source rates through and reports their grain and limitations.
"""
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a seven-day Markdown commerce report")
    parser.add_argument("--source", choices=["local", "bigquery"], default="local")
    parser.add_argument("--input-dir", type=Path, default=None)
    parser.add_argument("--contract", type=Path, default=Path("config/metric_contract.example.json"))
    parser.add_argument("--as-of", type=str, default=None)
    parser.add_argument("--data-label", default="Curated Account 1 SQL marts")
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
        data_label=args.data_label,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report, encoding="utf-8")
    print(f"Wrote weekly report to {args.output}")


if __name__ == "__main__":
    main()
