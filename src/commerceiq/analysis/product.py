"""Product and funnel investigations using KPI values supplied by SQL."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from commerceiq.quality import require_columns, validate_rate


def product_engagement_vs_conversion(
    products: pd.DataFrame,
    product_id: str = "product_id",
    product_name: str = "product_name",
    engagement: str = "product_view_users",
    conversion_rate: str = "add_to_cart_rate",
) -> dict[str, object]:
    """Compare SQL-supplied product engagement and add-to-cart rate.

    The returned Spearman statistic describes the association across products;
    it is not a causal estimate and does not recalculate the supplied KPI.
    """
    require_columns(products, [product_id, engagement, conversion_rate], "product_performance")
    validate_rate(products, conversion_rate, "product_performance")
    data = products.copy()
    data[engagement] = pd.to_numeric(data[engagement], errors="coerce")
    data = data.dropna(subset=[engagement, conversion_rate])
    if (data[engagement] < 0).any():
        raise ValueError("Product engagement counts cannot be negative")
    correlation = spearmanr(data[engagement], data[conversion_rate]) if len(data) >= 3 else None
    ordered_columns = [product_id]
    if product_name in data.columns:
        ordered_columns.append(product_name)
    ordered_columns.extend([engagement, conversion_rate])
    return {
        "products": data[ordered_columns].sort_values(conversion_rate, ascending=False),
        "spearman_r": float(correlation.statistic) if correlation is not None else None,
        "spearman_p": float(correlation.pvalue) if correlation is not None else None,
        "n_products": int(len(data)),
    }


def funnel_stage_comparison(
    funnel: pd.DataFrame,
    stage: str = "stage",
    users: str = "users",
    stage_rate: str = "stage_conversion_rate",
) -> pd.DataFrame:
    """Return stage-level values as curated by SQL, preserving source ordering."""
    require_columns(funnel, [stage, users, stage_rate], "funnel_by_stage")
    validate_rate(funnel, stage_rate, "funnel_by_stage")
    if pd.to_numeric(funnel[users], errors="coerce").isna().any():
        raise ValueError("Funnel user counts must be numeric")
    if (pd.to_numeric(funnel[users]) < 0).any():
        raise ValueError("Funnel user counts cannot be negative")
    return funnel[[stage, users, stage_rate]].copy()


def device_funnel_comparison(
    funnel: pd.DataFrame,
    device: str = "device_category",
    stage: str = "stage",
    users: str = "users",
    stage_rate: str = "stage_conversion_rate",
) -> pd.DataFrame:
    """Pivot SQL-supplied stage rates to compare devices without redefining KPIs."""
    require_columns(funnel, [device, stage, users, stage_rate], "device_funnel")
    validate_rate(funnel, stage_rate, "device_funnel")
    return funnel.pivot_table(
        index=device, columns=stage, values=stage_rate, aggfunc="first", sort=False
    ).reset_index()


def category_price_band_comparison(
    products: pd.DataFrame,
    category: str = "category",
    price_band: str = "price_band",
    engagement: str = "product_view_users",
    conversion_rate: str = "add_to_cart_rate",
) -> pd.DataFrame:
    """Summarise distributions of source KPIs by category and price band."""
    require_columns(
        products, [category, price_band, engagement, conversion_rate], "product_performance"
    )
    validate_rate(products, conversion_rate, "product_performance")
    return (
        products.groupby([category, price_band], dropna=False)
        .agg(
            product_count=(conversion_rate, "size"),
            median_product_views=(engagement, "median"),
            median_sql_add_to_cart_rate=(conversion_rate, "median"),
        )
        .reset_index()
        .sort_values([category, price_band], kind="stable")
    )


def product_rate_outliers(
    products: pd.DataFrame,
    metric: str = "add_to_cart_rate",
    product_id: str = "product_id",
    threshold: float = 3.5,
) -> pd.DataFrame:
    """Flag robust MAD outliers in a supplied product-level metric.

    This is a descriptive anomaly screen. It does not modify or re-estimate
    the source metric, and it returns an empty result for a zero-MAD series.
    """
    if threshold <= 0:
        raise ValueError("threshold must be positive")
    require_columns(products, [product_id, metric], "product_performance")
    values = pd.to_numeric(products[metric], errors="coerce")
    median = values.median()
    mad = (values - median).abs().median()
    if pd.isna(mad) or mad == 0:
        return products.iloc[0:0].copy()
    robust_z = 0.67448975 * (values - median) / mad
    result = products.loc[robust_z.abs() > threshold].copy()
    result["robust_z_score"] = robust_z.loc[result.index]
    return result.sort_values("robust_z_score", key=lambda col: col.abs(), ascending=False)
