"""Customer behaviour summaries using source-defined SQL metrics."""

from __future__ import annotations

import pandas as pd

from commerceiq.quality import require_columns, validate_rate


def cohort_retention_summary(
    cohorts: pd.DataFrame,
    cohort: str = "cohort_month",
    period: str = "period_number",
    retained: str = "retained_customers",
    cohort_size: str = "cohort_size",
    retention_rate: str = "retention_rate",
) -> pd.DataFrame:
    """Return the SQL retention curve in a stable cohort/period order."""
    require_columns(cohorts, [cohort, period, retained, cohort_size, retention_rate], "cohort_retention")
    validate_rate(cohorts, retention_rate, "cohort_retention")
    if (pd.to_numeric(cohorts[retained], errors="coerce") < 0).any():
        raise ValueError("retained_customers cannot be negative")
    if (pd.to_numeric(cohorts[cohort_size], errors="coerce") <= 0).any():
        raise ValueError("cohort_size must be positive")
    return cohorts.sort_values([cohort, period], kind="stable").reset_index(drop=True)


def repeat_purchase_summary(
    customers: pd.DataFrame,
    repeat_flag: str = "is_repeat_customer",
    frequency: str = "purchase_frequency",
    segment: str = "customer_segment",
) -> pd.DataFrame:
    """Summarise repeat-purchase labels and frequency already produced by SQL."""
    require_columns(customers, [repeat_flag, frequency], "customer_summary")
    data = customers.copy()
    data[frequency] = pd.to_numeric(data[frequency], errors="coerce")
    if data[frequency].isna().any() or (data[frequency] < 0).any():
        raise ValueError("purchase_frequency must be numeric and non-negative")
    grouping = [segment] if segment in data.columns else []
    if grouping:
        return (
            data.groupby(grouping + [repeat_flag], dropna=False)
            .agg(customers=(frequency, "size"), median_purchase_frequency=(frequency, "median"))
            .reset_index()
        )
    return (
        data.groupby(repeat_flag, dropna=False)
        .agg(customers=(frequency, "size"), median_purchase_frequency=(frequency, "median"))
        .reset_index()
    )


def customer_metrics(
    customers: pd.DataFrame,
    customer_id: str = "customer_id",
    frequency: str = "purchase_frequency",
    recency: str = "purchase_recency_days",
    monetary_value: str = "observed_period_monetary_value",
) -> pd.DataFrame:
    """Select observed customer metrics; no lifetime value is inferred."""
    require_columns(customers, [customer_id, frequency, recency, monetary_value], "customer_summary")
    result = customers[[customer_id, frequency, recency, monetary_value]].copy()
    for column in [frequency, recency, monetary_value]:
        result[column] = pd.to_numeric(result[column], errors="coerce")
        if result[column].isna().any() or (result[column] < 0).any():
            raise ValueError(f"{column} must be numeric and non-negative")
    return result.sort_values([recency, frequency], ascending=[True, False], kind="stable")


def customer_segment_comparison(
    customers: pd.DataFrame,
    segment: str = "customer_segment",
    frequency: str = "purchase_frequency",
    recency: str = "purchase_recency_days",
    monetary_value: str = "observed_period_monetary_value",
) -> pd.DataFrame:
    """Compare segment distributions of SQL-provided frequency, recency and value."""
    require_columns(customers, [segment, frequency, recency, monetary_value], "customer_summary")
    return (
        customers.groupby(segment, dropna=False)
        .agg(
            customer_count=(frequency, "size"),
            median_purchase_frequency=(frequency, "median"),
            median_purchase_recency_days=(recency, "median"),
            median_observed_period_value=(monetary_value, "median"),
        )
        .reset_index()
        .sort_values("customer_count", ascending=False)
    )
