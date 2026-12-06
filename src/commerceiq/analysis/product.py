"""Product and funnel analysis over the Account 1 SQL marts.

All rates consumed by these functions are passed through from SQL. The v1.0
product mart publishes item-row event counts and user counts, but no product
add-to-cart conversion-rate field; this module therefore analyses counts and
does not invent a conversion denominator.
"""

from __future__ import annotations

import pandas as pd
from scipy.stats import spearmanr

from commerceiq.quality import (
    require_columns, require_non_null, require_non_negative, require_unique, validate_rate,
)

FUNNEL_RATE_COLUMNS = [
    "view_to_cart_rate",
    "cart_to_checkout_rate",
    "checkout_to_purchase_rate",
    "session_purchase_conversion_rate",
]


def _require_non_negative_numeric(frame: pd.DataFrame, columns: list[str]) -> None:
    for column in columns:
        values = pd.to_numeric(frame[column], errors="coerce")
        if values.isna().any() or (values < 0).any():
            raise ValueError(f"{column} must contain non-negative numeric values")


def product_engagement_vs_conversion(
    products: pd.DataFrame,
    product_id: str = "product_id",
    product_name: str = "product_name",
    engagement: str = "product_view_events",
    cart_activity: str = "add_to_cart_events",
) -> dict[str, object]:
    """Compare product-view and add-to-cart item-event volumes.

    Spearman association is descriptive, not causal. Account 1 v1.0 exposes
    item-row event counts and distinct product-view/buyer users, but not a
    product-level add-to-cart rate; no rate is recomputed here.
    """
    require_columns(products, [product_id, engagement, cart_activity], "mart_product_performance")
    require_non_null(products, [product_id, engagement, cart_activity], "mart_product_performance")
    data = products.copy()
    data[engagement] = pd.to_numeric(data[engagement], errors="coerce")
    data[cart_activity] = pd.to_numeric(data[cart_activity], errors="coerce")
    _require_non_negative_numeric(data, [engagement, cart_activity])
    correlation = spearmanr(data[engagement], data[cart_activity]) if len(data) >= 3 else None
    columns = [product_id]
    if product_name in data.columns:
        columns.append(product_name)
    for column in ["category", "product_view_users", "buyer_users", engagement, cart_activity]:
        if column in data.columns and column not in columns:
            columns.append(column)
    return {
        "products": data[columns].sort_values(cart_activity, ascending=False),
        "spearman_r": float(correlation.statistic) if correlation is not None else None,
        "spearman_p": float(correlation.pvalue) if correlation is not None else None,
        "n_products": int(len(data)),
        "engagement_measure": engagement,
        "cart_activity_measure": cart_activity,
        "conversion_rate_available": "add_to_cart_rate" in products.columns,
    }


def funnel_stage_comparison(
    funnel: pd.DataFrame,
    rate_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Reshape the source-supplied wide funnel rates to a stage-long table."""
    rates = rate_columns or [column for column in FUNNEL_RATE_COLUMNS if column in funnel.columns]
    require_columns(funnel, rates + ["device_category"], "mart_funnel_performance")
    for column in rates:
        validate_rate(funnel, column, "mart_funnel_performance")
    id_columns = [column for column in ["event_date", "device_category", "operating_system", "browser"] if column in funnel]
    return funnel[id_columns + rates].melt(
        id_vars=id_columns,
        value_vars=rates,
        var_name="stage_metric",
        value_name="sql_stage_rate",
    )


def device_funnel_comparison(
    funnel: pd.DataFrame,
    rate_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Compare devices using median SQL stage rates across source rows.

    This is a descriptive median across source rows (date/device/OS/browser),
    not a re-aggregated SQL KPI. Source denominators remain available in the original mart
    and should be reviewed when interpreting differences.
    """
    rates = rate_columns or [column for column in FUNNEL_RATE_COLUMNS if column in funnel.columns]
    require_columns(funnel, ["device_category"] + rates, "mart_funnel_performance")
    for column in rates:
        validate_rate(funnel, column, "mart_funnel_performance")
    return (
        funnel.groupby("device_category", dropna=False)[rates]
        .median()
        .reset_index()
        .sort_values("device_category", kind="stable")
    )



def device_performance_summary(device_performance: pd.DataFrame) -> pd.DataFrame:
    """Return Account 1's device/OS/browser metrics without re-aggregating KPIs."""
    dimensions = ["device_category", "operating_system", "browser"]
    count_columns = ["sessions", "active_users", "purchase_sessions", "transactions", "purchasers"]
    revenue_column = "gross_revenue_usd" if "gross_revenue_usd" in device_performance else "revenue"
    aov_column = (
        "average_order_value_usd" if "average_order_value_usd" in device_performance else "aov"
    )
    financial_columns = [revenue_column, aov_column]
    required = dimensions + count_columns + financial_columns + ["purchase_conversion_rate"]
    require_columns(device_performance, required, "mart_device_performance")
    require_non_null(device_performance, count_columns, "mart_device_performance")
    require_unique(device_performance, dimensions, "mart_device_performance")
    require_non_negative(device_performance, count_columns, "mart_device_performance")
    require_non_negative(
        device_performance, financial_columns, "mart_device_performance", allow_null=True
    )
    validate_rate(device_performance, "purchase_conversion_rate", "mart_device_performance")
    return device_performance[required].sort_values(dimensions, kind="stable", na_position="last")

def category_price_band_comparison(
    products: pd.DataFrame,
    category: str = "category",
    price_band: str = "price_band",
    engagement: str = "product_view_events",
    cart_activity: str = "add_to_cart_events",
) -> pd.DataFrame:
    """Summarise source counts by category and, only when supplied, price band."""
    require_columns(products, [category, engagement, cart_activity], "mart_product_performance")
    require_non_null(products, [engagement, cart_activity], "mart_product_performance")
    _require_non_negative_numeric(products, [engagement, cart_activity])
    group_columns = [category] + ([price_band] if price_band in products.columns else [])
    return (
        products.groupby(group_columns, dropna=False)
        .agg(
            product_count=(cart_activity, "size"),
            median_product_view_events=(engagement, "median"),
            median_add_to_cart_events=(cart_activity, "median"),
        )
        .reset_index()
        .sort_values(group_columns, kind="stable")
    )


def product_rate_outliers(
    products: pd.DataFrame,
    metric: str = "add_to_cart_events",
    product_id: str = "product_id",
    threshold: float = 3.5,
) -> pd.DataFrame:
    """Flag robust MAD outliers in a source product count (not a conversion rate)."""
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    require_columns(products, [product_id, metric], "mart_product_performance")
    require_non_null(products, [product_id, metric], "mart_product_performance")
    values = pd.to_numeric(products[metric], errors="coerce")
    if values.isna().any() or (values < 0).any():
        raise ValueError(f"{metric} must contain non-negative numeric values")
    median = values.median()
    mad = (values - median).abs().median()
    if pd.isna(mad) or mad == 0:
        return products.iloc[0:0].copy()
    robust_z = 0.67448975 * (values - median) / mad
    result = products.loc[robust_z.abs() > threshold].copy()
    result["robust_z_score"] = robust_z.loc[result.index]
    return result.sort_values("robust_z_score", key=lambda col: col.abs(), ascending=False)