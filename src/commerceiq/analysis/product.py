"""Product and funnel analysis over the curated SQL marts.

Source rates are preserved as supplied by SQL. Product v1.0 contains item-row
counts and distinct user counts, but no product add-to-cart conversion rate or
price-band field; this module reports counts and descriptive comparisons only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from commerceiq.quality import (
    require_columns,
    require_nonempty,
    require_non_null,
    require_non_negative,
    require_finite_numeric,
    require_unique,
    validate_rate_matches_counts,
    validate_date_column,
)

FUNNEL_RATE_COLUMNS = [
    "view_to_cart_rate",
    "cart_to_checkout_rate",
    "checkout_to_purchase_rate",
    "session_purchase_conversion_rate",
]

FUNNEL_COUNT_COLUMNS = [
    "sessions",
    "product_view_sessions",
    "add_to_cart_sessions",
    "checkout_sessions",
    "purchase_sessions",
]


def product_engagement_vs_conversion(
    products: pd.DataFrame,
    product_id: str = "product_id",
    product_name: str = "product_name",
    engagement: str = "product_view_item_rows",
    cart_activity: str = "add_to_cart_item_rows",
) -> dict[str, object]:
    """Compare published product activity counts and identify a review shortlist.

    Spearman correlation is between source item-row counts, not conversion rates.
    The optional shortlist marks products at/above median product-view item rows and
    at/below median buyer users. It is a descriptive screening rule, not a KPI.
    """
    required = [
        product_id, product_name, "category", engagement, cart_activity,
        "product_view_users", "buyer_users", "purchase_item_rows", "units_sold",
        "item_revenue_usd",
    ]
    require_nonempty(products, "mart_product_performance")
    require_columns(products, required, "mart_product_performance")
    require_non_null(
        products,
        [product_id, engagement, cart_activity, "product_view_users", "buyer_users", "purchase_item_rows", "units_sold"],
        "mart_product_performance",
    )
    require_unique(products, [product_id], "mart_product_performance")
    require_non_negative(products, [engagement, cart_activity], "mart_product_performance")

    data = products.copy()
    optional_counts = [
        "product_view_users", "buyer_users", "purchase_item_rows", "units_sold",
        "item_revenue_usd",
    ]
    for column in optional_counts:
        if column in data.columns:
            if column == "item_revenue_usd":
                require_finite_numeric(data, [column], "mart_product_performance", allow_null=True)
            else:
                require_non_negative(data, [column], "mart_product_performance")
    correlation = None
    correlation_p = None
    if len(data) >= 3 and data[engagement].nunique() > 1 and data[cart_activity].nunique() > 1:
        result = spearmanr(data[engagement], data[cart_activity])
        if np.isfinite(result.statistic) and np.isfinite(result.pvalue):
            correlation = float(result.statistic)
            correlation_p = float(result.pvalue)

    columns = [product_id]
    if product_name in data.columns:
        columns.append(product_name)
    for column in [
        "category", "product_view_users", "buyer_users", "purchase_item_rows",
        "units_sold", "item_revenue_usd", engagement, cart_activity,
    ]:
        if column in data.columns and column not in columns:
            columns.append(column)

    shortlist = data.iloc[0:0].copy()
    if {"product_view_users", "buyer_users"}.issubset(data.columns):
        high_engagement = data[engagement] >= data[engagement].median()
        lower_buyers = data["buyer_users"] <= data["buyer_users"].median()
        shortlist = data.loc[high_engagement & lower_buyers, columns].copy()
        shortlist = shortlist.sort_values(
            [engagement, "buyer_users", product_id],
            ascending=[False, True, True],
            kind="stable",
        )

    return {
        "products": data[columns].sort_values(
            [engagement, cart_activity, product_id],
            ascending=[False, False, True],
            kind="stable",
        ),
        "high_engagement_lower_buyer_count": shortlist,
        "spearman_r": correlation,
        "spearman_p": correlation_p,
        "n_products": int(len(data)),
        "engagement_measure": engagement,
        "cart_activity_measure": cart_activity,
        "conversion_rate_available": "add_to_cart_rate" in products.columns,
        "price_band_available": "price_band" in products.columns,
    }


def funnel_stage_comparison(
    funnel: pd.DataFrame,
    rate_columns: list[str] | None = None,
) -> pd.DataFrame:
    """Reshape SQL-supplied funnel rates to long format without recomputation."""
    require_nonempty(funnel, "mart_funnel_performance")
    rates = rate_columns or FUNNEL_RATE_COLUMNS
    require_columns(
        funnel,
        rates + FUNNEL_COUNT_COLUMNS + ["event_date", "device_category", "operating_system", "browser"],
        "mart_funnel_performance",
    )
    validate_date_column(funnel, "event_date", "mart_funnel_performance")
    rate_counts = [
        ("add_to_cart_sessions", "product_view_sessions", "view_to_cart_rate", None),
        ("checkout_sessions", "add_to_cart_sessions", "cart_to_checkout_rate", None),
        ("purchase_sessions", "checkout_sessions", "checkout_to_purchase_rate", None),
        ("purchase_sessions", "sessions", "session_purchase_conversion_rate", 1.0),
    ]
    for numerator, denominator, rate, max_rate in rate_counts:
        if rate in rates:
            validate_rate_matches_counts(
                funnel,
                numerator,
                denominator,
                rate,
                "mart_funnel_performance",
                max_rate=max_rate,
            )
    id_columns = [
        column for column in ["event_date", "device_category", "operating_system", "browser"]
        if column in funnel.columns
    ]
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
    """Compare median SQL rates by device and retain sample/denominator context.

    The median is descriptive across source rows at date/device/OS/browser grain.
    The summed session and stage counts are counts only; no percentage is rebuilt.
    """
    require_nonempty(funnel, "mart_funnel_performance")
    rates = rate_columns or FUNNEL_RATE_COLUMNS
    required = ["event_date", "device_category", "operating_system", "browser"] + rates + FUNNEL_COUNT_COLUMNS
    require_columns(funnel, required, "mart_funnel_performance")
    validate_date_column(funnel, "event_date", "mart_funnel_performance")
    # Device dimensions are nullable in the published contract. Keep their
    # rows and group NULL device categories explicitly instead of dropping them.
    require_non_null(
        funnel, ["event_date"] + FUNNEL_COUNT_COLUMNS,
        "mart_funnel_performance",
    )
    dimensions = ["event_date", "device_category"]
    dimensions.extend(
        column for column in ["operating_system", "browser"] if column in funnel.columns
    )
    require_unique(funnel, dimensions, "mart_funnel_performance")
    require_non_negative(funnel, FUNNEL_COUNT_COLUMNS, "mart_funnel_performance")
    rate_counts = [
        ("add_to_cart_sessions", "product_view_sessions", "view_to_cart_rate", None),
        ("checkout_sessions", "add_to_cart_sessions", "cart_to_checkout_rate", None),
        ("purchase_sessions", "checkout_sessions", "checkout_to_purchase_rate", None),
        ("purchase_sessions", "sessions", "session_purchase_conversion_rate", 1.0),
    ]
    for numerator, denominator, rate, max_rate in rate_counts:
        if rate in rates:
            validate_rate_matches_counts(
                funnel,
                numerator,
                denominator,
                rate,
                "mart_funnel_performance",
                max_rate=max_rate,
            )

    aggregations: dict[str, tuple[str, str]] = {
        "source_rows": ("sessions", "size"),
        "source_sessions": ("sessions", "sum"),
        "median_sessions_per_source_row": ("sessions", "median"),
        "median_product_view_sessions": ("product_view_sessions", "median"),
        "median_add_to_cart_sessions": ("add_to_cart_sessions", "median"),
        "median_checkout_sessions": ("checkout_sessions", "median"),
        "median_purchase_sessions": ("purchase_sessions", "median"),
    }
    aggregations.update({column: (column, "median") for column in rates})
    return (
        funnel.groupby("device_category", dropna=False)
        .agg(**aggregations)
        .reset_index()
        .sort_values("device_category", kind="stable", na_position="last")
    )


def device_performance_summary(device_performance: pd.DataFrame) -> pd.DataFrame:
    """Return the device mart at its published device/OS/browser grain."""
    require_nonempty(device_performance, "mart_device_performance")
    dimensions = ["device_category", "operating_system", "browser"]
    count_columns = ["sessions", "active_users", "purchase_sessions", "transactions", "purchasers"]
    revenue_column = (
        "gross_revenue_usd" if "gross_revenue_usd" in device_performance.columns else "revenue"
    )
    aov_column = (
        "average_order_value_usd"
        if "average_order_value_usd" in device_performance.columns
        else "aov"
    )
    required = dimensions + count_columns + [revenue_column, aov_column, "purchase_conversion_rate"]
    require_columns(device_performance, required, "mart_device_performance")
    require_non_null(device_performance, count_columns, "mart_device_performance")
    require_unique(device_performance, dimensions, "mart_device_performance")
    require_non_negative(device_performance, count_columns, "mart_device_performance")
    require_finite_numeric(
        device_performance, [revenue_column, aov_column],
        "mart_device_performance", allow_null=True,
    )
    validate_rate_matches_counts(
        device_performance,
        "purchase_sessions",
        "sessions",
        "purchase_conversion_rate",
        "mart_device_performance",
        max_rate=1.0,
    )
    return device_performance[required].sort_values(
        dimensions, kind="stable", na_position="last"
    )


def category_price_band_comparison(
    products: pd.DataFrame,
    category: str = "category",
    price_band: str = "price_band",
    engagement: str = "product_view_item_rows",
    cart_activity: str = "add_to_cart_item_rows",
) -> pd.DataFrame:
    """Summarise source product counts by category and only supplied price bands."""
    require_nonempty(products, "mart_product_performance")
    require_columns(products, [category, engagement, cart_activity], "mart_product_performance")
    require_non_null(products, [engagement, cart_activity], "mart_product_performance")
    require_non_negative(products, [engagement, cart_activity], "mart_product_performance")
    for source in ["purchase_item_rows", "buyer_users", "units_sold"]:
        if source in products.columns:
            require_non_negative(products, [source], "mart_product_performance")
    if "item_revenue_usd" in products.columns:
        require_finite_numeric(
            products, ["item_revenue_usd"], "mart_product_performance", allow_null=True
        )
    group_columns = [category] + ([price_band] if price_band in products.columns else [])
    aggregations: dict[str, tuple[str, str]] = {
        "product_count": (cart_activity, "size"),
        "median_product_view_item_rows": (engagement, "median"),
        "median_add_to_cart_item_rows": (cart_activity, "median"),
    }
    optional = {
        "median_purchase_item_rows": "purchase_item_rows",
        "median_buyer_users": "buyer_users",
        "median_units_sold": "units_sold",
        "median_item_revenue_usd": "item_revenue_usd",
    }
    for output, source in optional.items():
        if source in products.columns:
            aggregations[output] = (source, "median")
    return (
        products.groupby(group_columns, dropna=False)
        .agg(**aggregations)
        .reset_index()
        .sort_values(group_columns, kind="stable", na_position="last")
    )


def product_rate_outliers(
    products: pd.DataFrame,
    metric: str = "add_to_cart_item_rows",
    product_id: str = "product_id",
    threshold: float = 3.5,
) -> pd.DataFrame:
    """Flag robust MAD outliers in a source product item-row count, not a conversion rate."""
    if not np.isfinite(threshold) or threshold <= 0:
        raise ValueError("threshold must be a finite number greater than zero")
    require_nonempty(products, "mart_product_performance")
    require_columns(products, [product_id, metric], "mart_product_performance")
    require_non_null(products, [product_id, metric], "mart_product_performance")
    values = pd.to_numeric(products[metric], errors="coerce")
    if values.isna().any() or (~np.isfinite(values)).any() or (values < 0).any():
        raise ValueError(f"{metric} must contain finite non-negative numeric values")
    median = values.median()
    mad = (values - median).abs().median()
    if pd.isna(mad) or mad == 0:
        return products.iloc[0:0].copy()
    robust_z = 0.67448975 * (values - median) / mad
    result = products.loc[robust_z.abs() > threshold].copy()
    result["robust_z_score"] = robust_z.loc[result.index]
    return result.sort_values(
        "robust_z_score", key=lambda col: col.abs(), ascending=False
    )


def category_purchase_summary(
    products: pd.DataFrame,
    category: str = "category",
    product_id: str = "product_id",
    units: str = "units_sold",
    item_revenue: str = "item_revenue_usd",
) -> pd.DataFrame:
    """Sum product-item units and item revenue by the source category label."""
    require_nonempty(products, "mart_product_performance")
    require_columns(products, [category, product_id, units, item_revenue], "mart_product_performance")
    require_non_null(products, [product_id], "mart_product_performance")
    require_unique(products, [product_id], "mart_product_performance")
    data = products[[category, product_id, units, item_revenue]].copy()
    for column in [units, item_revenue]:
        values = pd.to_numeric(data[column], errors="coerce")
        invalid = values.isna() & data[column].notna()
        non_finite = values.notna() & ~np.isfinite(values)
        if invalid.any() or non_finite.any():
            raise ValueError(f"{column} must contain finite numeric values or NULL")
        if (values.dropna() < 0).any():
            raise ValueError(f"{column} must be non-negative")
        data[column] = values

    summary = (
        data.groupby(category, dropna=False)
        .agg(
            product_count=(product_id, "nunique"),
            units_sold=(units, lambda values: values.sum(min_count=1)),
            item_revenue_usd=(item_revenue, lambda values: values.sum(min_count=1)),
        )
        .reset_index()
        .sort_values("item_revenue_usd", ascending=False, kind="stable", na_position="last")
    )
    return summary
