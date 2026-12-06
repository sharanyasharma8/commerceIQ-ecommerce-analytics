"""Customer cohort and observed-window RFM summaries over Account 1 marts."""

from __future__ import annotations

import numpy as np
import pandas as pd

from commerceiq.quality import (
    require_nonempty,
    require_non_null,
    require_unique,
    validate_rate_matches_counts,
    validate_date_column,
    validate_rate,
)


def _numeric(frame: pd.DataFrame, column: str, *, allow_null: bool = False) -> pd.Series:
    raw = frame[column]
    values = pd.to_numeric(raw, errors="coerce")
    invalid_text = values.isna() & ~raw.isna()
    non_finite = values.notna() & ~np.isfinite(values)
    if invalid_text.any() or non_finite.any():
        raise ValueError(f"{column} must contain finite numeric values")
    if not allow_null and values.isna().any():
        raise ValueError(f"{column} cannot contain NULL values")
    return values


def cohort_retention_summary(
    cohorts: pd.DataFrame,
    cohort: str = "cohort_month",
    activity_month: str = "activity_month",
    period: str = "months_since_first_purchase",
    retained: str = "retained_customers",
    cohort_size: str = "cohort_customers",
    retention_rate: str = "retention_rate",
) -> pd.DataFrame:
    """Return SQL retention values in cohort/period order without filling gaps."""
    require_nonempty(cohorts, "mart_customer_cohorts")
    required = [cohort, activity_month, period, retained, cohort_size, retention_rate]
    require_non_null(cohorts, required[:-1], "mart_customer_cohorts")
    validate_date_column(cohorts, cohort, "mart_customer_cohorts")
    validate_date_column(cohorts, activity_month, "mart_customer_cohorts")
    require_unique(cohorts, [cohort, activity_month], "mart_customer_cohorts")
    validate_rate(cohorts, retention_rate, "mart_customer_cohorts")

    period_values = _numeric(cohorts, period)
    retained_values = _numeric(cohorts, retained)
    cohort_values = _numeric(cohorts, cohort_size)
    if (period_values < 0).any() or (period_values % 1 != 0).any():
        raise ValueError("months_since_first_purchase must be a non-negative integer")
    if (retained_values < 0).any() or (retained_values % 1 != 0).any():
        raise ValueError("retained_customers must be a non-negative integer")
    if (cohort_values <= 0).any() or (cohort_values % 1 != 0).any():
        raise ValueError("cohort_customers must be a positive integer")
    if (retained_values > cohort_values).any():
        raise ValueError("retained_customers cannot exceed cohort_customers")
    validate_rate_matches_counts(
        cohorts,
        retained,
        cohort_size,
        retention_rate,
        "mart_customer_cohorts",
    )

    return cohorts.sort_values([cohort, period], kind="stable").reset_index(drop=True)


def repeat_purchase_summary(
    customers: pd.DataFrame,
    frequency: str = "frequency_transactions",
    recency: str = "recency_days",
    monetary_value: str = "monetary_value_usd",
) -> pd.DataFrame:
    """Summarise repeat purchasing and observed RFM medians from SQL fields.

    The repeat label is a transparent descriptive grouping of the source
    transaction-frequency count; it is not a new SQL-defined KPI.
    """
    require_nonempty(customers, "mart_customer_rfm")
    require_non_null(customers, [frequency, recency], "mart_customer_rfm")
    frequency_values = _numeric(customers, frequency)
    recency_values = _numeric(customers, recency)
    monetary_values = _numeric(customers, monetary_value, allow_null=True)
    if (frequency_values < 1).any() or (frequency_values % 1 != 0).any():
        raise ValueError("frequency_transactions must be a positive integer")
    if (recency_values < 0).any() or (recency_values % 1 != 0).any():
        raise ValueError("recency_days must be a non-negative integer")

    data = pd.DataFrame(
        {
            "frequency": frequency_values,
            "recency": recency_values,
            "monetary_value": monetary_values,
        },
        index=customers.index,
    )
    data["repeat_purchase_group"] = data["frequency"].gt(1).map(
        {
            True: "repeat (2+ observed transactions)",
            False: "single observed transaction",
        }
    )
    return (
        data.groupby("repeat_purchase_group", observed=True, dropna=False)
        .agg(
            customers=("frequency", "size"),
            median_observed_frequency=("frequency", "median"),
            median_recency_days=("recency", "median"),
            median_observed_monetary_value_usd=("monetary_value", "median"),
        )
        .reset_index()
    )


def customer_metrics(
    customers: pd.DataFrame,
    customer_id: str = "customer_id",
    frequency: str = "frequency_transactions",
    recency: str = "recency_days",
    monetary_value: str = "monetary_value_usd",
    aov: str = "average_order_value_usd",
) -> pd.DataFrame:
    """Select observed RFM values without extrapolating lifetime value."""
    require_nonempty(customers, "mart_customer_rfm")
    required = [customer_id, frequency, recency, monetary_value]
    require_non_null(customers, [customer_id, frequency, recency], "mart_customer_rfm")
    require_unique(customers, [customer_id], "mart_customer_rfm")
    columns = required + ([aov] if aov in customers.columns else [])
    if "snapshot_date" in customers.columns:
        columns.append("snapshot_date")
    if "customer_key_type" in customers.columns:
        columns.append("customer_key_type")
    result = customers[columns].copy()
    result[frequency] = _numeric(result, frequency)
    result[recency] = _numeric(result, recency)
    result[monetary_value] = _numeric(result, monetary_value, allow_null=True)
    if aov in result.columns:
        result[aov] = _numeric(result, aov, allow_null=True)
    if "snapshot_date" in result.columns:
        validate_date_column(result, "snapshot_date", "mart_customer_rfm")
    if (result[frequency] < 1).any() or (result[frequency] % 1 != 0).any():
        raise ValueError("frequency_transactions must be a positive integer")
    if (result[recency] < 0).any() or (result[recency] % 1 != 0).any():
        raise ValueError("recency_days must be a non-negative integer")
    return result.sort_values([recency, frequency], ascending=[True, False], kind="stable")


def customer_segment_comparison(
    customers: pd.DataFrame,
    frequency: str = "frequency_transactions",
    recency: str = "recency_days",
    monetary_value: str = "monetary_value_usd",
    recent_days: int = 30,
    cooling_days: int = 60,
) -> pd.DataFrame:
    """Compare configurable descriptive RFM bands; these are not SQL segments.

    Frequency bands: single (1), repeat (2–3), frequent (4+).
    Recency bands: recent (<= recent_days), cooling (<= cooling_days),
    and lapsed (> cooling_days).
    """
    require_nonempty(customers, "mart_customer_rfm")
    if recent_days < 0 or cooling_days < recent_days:
        raise ValueError("Recency thresholds must satisfy 0 <= recent_days <= cooling_days")
    require_non_null(customers, [frequency, recency], "mart_customer_rfm")
    data = pd.DataFrame(index=customers.index)
    data[frequency] = _numeric(customers, frequency)
    data[recency] = _numeric(customers, recency)
    data[monetary_value] = _numeric(customers, monetary_value, allow_null=True)
    if (data[frequency] < 1).any() or (data[frequency] % 1 != 0).any():
        raise ValueError("frequency_transactions must be a positive integer")
    if (data[recency] < 0).any() or (data[recency] % 1 != 0).any():
        raise ValueError("recency_days must be a non-negative integer")

    data["frequency_band"] = pd.cut(
        data[frequency],
        bins=[-float("inf"), 1, 3, float("inf")],
        labels=["single", "repeat", "frequent"],
    )
    data["recency_band"] = pd.cut(
        data[recency],
        bins=[-1, recent_days, cooling_days, float("inf")],
        labels=["recent", "cooling", "lapsed"],
    )
    return (
        data.groupby(
            ["frequency_band", "recency_band"], observed=True, dropna=False
        )
        .agg(
            customer_count=(frequency, "size"),
            median_frequency=(frequency, "median"),
            median_recency_days=(recency, "median"),
            median_observed_monetary_value_usd=(monetary_value, "median"),
        )
        .reset_index()
        .sort_values(["frequency_band", "recency_band"], kind="stable")
    )
