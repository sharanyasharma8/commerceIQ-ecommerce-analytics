"""Customer behaviour summaries using Account 1 cohort and RFM marts."""

from __future__ import annotations

import pandas as pd

from commerceiq.quality import require_columns, require_non_null, validate_rate


def cohort_retention_summary(
    cohorts: pd.DataFrame,
    cohort: str = "cohort_month",
    activity_month: str = "activity_month",
    period: str = "months_since_first_purchase",
    retained: str = "retained_customers",
    cohort_size: str = "cohort_customers",
    retention_rate: str = "retention_rate",
) -> pd.DataFrame:
    """Return Account 1's purchase-retention curve in cohort/period order."""
    require_columns(
        cohorts,
        [cohort, activity_month, period, retained, cohort_size, retention_rate],
        "mart_customer_cohorts",
    )
    require_non_null(
        cohorts,
        [cohort, activity_month, period, retained, cohort_size],
        "mart_customer_cohorts",
    )
    validate_rate(cohorts, retention_rate, "mart_customer_cohorts")
    if (pd.to_numeric(cohorts[retained], errors="coerce") < 0).any():
        raise ValueError("retained_customers cannot be negative")
    if (pd.to_numeric(cohorts[cohort_size], errors="coerce") <= 0).any():
        raise ValueError("cohort_customers must be positive")
    if (pd.to_numeric(cohorts[period], errors="coerce") < 0).any():
        raise ValueError("months_since_first_purchase cannot be negative")
    return cohorts.sort_values([cohort, period], kind="stable").reset_index(drop=True)


def repeat_purchase_summary(
    customers: pd.DataFrame,
    frequency: str = "frequency_transactions",
) -> pd.DataFrame:
    """Summarise repeat purchase behaviour from the SQL transaction frequency.

    A repeat purchaser is a descriptive grouping with more than one observed
    canonical transaction in the source window; it is not an additional SQL KPI.
    """
    require_columns(customers, [frequency], "mart_customer_rfm")
    data = customers.copy()
    data[frequency] = pd.to_numeric(data[frequency], errors="coerce")
    if data[frequency].isna().any() or (data[frequency] < 0).any():
        raise ValueError("frequency_transactions must be numeric and non-negative")
    data["repeat_purchase_group"] = data[frequency].gt(1).map(
        {True: "repeat (2+ observed transactions)", False: "single observed transaction"}
    )
    return (
        data.groupby("repeat_purchase_group", dropna=False)
        .agg(
            customers=(frequency, "size"),
            median_observed_frequency=(frequency, "median"),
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
    """Select RFM values bounded by the SQL snapshot's observation window."""
    required = [customer_id, frequency, recency, monetary_value]
    require_columns(customers, required, "mart_customer_rfm")
    columns = required + ([aov] if aov in customers.columns else [])
    require_non_null(customers, [customer_id, frequency, recency], "mart_customer_rfm")
    result = customers[columns].copy()
    for column in columns[1:]:
        raw = result[column]
        result[column] = pd.to_numeric(raw, errors="coerce")
        invalid_numeric = result[column].isna() & ~raw.isna()
        if invalid_numeric.any():
            raise ValueError(f"{column} must be numeric")
        if column in {frequency, recency} and result[column].isna().any():
            raise ValueError(f"{column} cannot be NULL")
        if (result[column].dropna() < 0).any():
            raise ValueError(f"{column} cannot be negative")
    return result.sort_values([recency, frequency], ascending=[True, False], kind="stable")


def customer_segment_comparison(
    customers: pd.DataFrame,
    frequency: str = "frequency_transactions",
    recency: str = "recency_days",
    monetary_value: str = "monetary_value_usd",
    recent_days: int = 30,
    cooling_days: int = 60,
) -> pd.DataFrame:
    """Compare transparent descriptive RFM bands (not SQL-defined segments).

    Frequency bands are single (1), repeat (2-3), and frequent (4+)
    transactions. Recency bands are recent (<= recent_days), cooling
    (<= cooling_days), and lapsed (> cooling_days). Thresholds are configurable.
    """
    if recent_days < 0 or cooling_days < recent_days:
        raise ValueError("Recency thresholds must satisfy 0 <= recent_days <= cooling_days")
    require_columns(customers, [frequency, recency, monetary_value], "mart_customer_rfm")
    data = customers.copy()
    for column in [frequency, recency, monetary_value]:
        raw = data[column]
        data[column] = pd.to_numeric(raw, errors="coerce")
        if data[column].isna().any() and not raw.isna().any() and column != monetary_value:
            raise ValueError(f"{column} must be numeric")
        invalid_numeric = data[column].isna() & ~raw.isna()
        if invalid_numeric.any():
            raise ValueError(f"{column} contains non-numeric values")
    if data[[frequency, recency]].isna().any().any():
        raise ValueError("Frequency and recency must be present and numeric")
    if (data[[frequency, recency, monetary_value]].dropna() < 0).any().any():
        raise ValueError("RFM inputs cannot be negative")
    data["frequency_band"] = pd.cut(
        data[frequency], bins=[-float("inf"), 1, 3, float("inf")],
        labels=["single", "repeat", "frequent"],
    )
    data["recency_band"] = pd.cut(
        data[recency], bins=[-1, recent_days, cooling_days, float("inf")],
        labels=["recent", "cooling", "lapsed"],
    )
    return (
        data.groupby(["frequency_band", "recency_band"], observed=False, dropna=False)
        .agg(
            customer_count=(frequency, "size"),
            median_frequency=(frequency, "median"),
            median_recency_days=(recency, "median"),
            median_observed_monetary_value_usd=(monetary_value, "median"),
        )
        .reset_index()
    )