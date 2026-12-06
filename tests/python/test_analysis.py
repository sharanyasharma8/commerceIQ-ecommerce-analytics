from pathlib import Path

import pandas as pd

from commerceiq.analysis.customer import (
    cohort_retention_summary,
    customer_metrics,
    customer_segment_comparison,
    repeat_purchase_summary,
)
from commerceiq.analysis.product import (
    category_price_band_comparison,
    device_funnel_comparison,
    funnel_stage_comparison,
    product_engagement_vs_conversion,
    product_rate_outliers,
)

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return pd.read_csv(ROOT / f"tests/fixtures/{name}.csv")


def test_product_engagement_association_uses_supplied_rate():
    frame = load("product_performance")
    result = product_engagement_vs_conversion(frame)
    assert result["n_products"] == 8
    assert result["spearman_r"] is not None
    assert result["products"].iloc[0]["product_id"] == "P006"
    assert "add_to_cart_rate" in result["products"].columns


def test_product_category_price_band_and_outlier_screen():
    frame = load("product_performance")
    summary = category_price_band_comparison(frame)
    assert {"category", "price_band", "median_sql_add_to_cart_rate"}.issubset(summary.columns)
    assert product_rate_outliers(frame).empty


def test_funnel_stage_comparison_preserves_source_rates():
    frame = load("funnel_by_stage")
    result = funnel_stage_comparison(frame)
    assert result.iloc[1]["stage"] == "add_to_cart"
    assert result.iloc[1]["stage_conversion_rate"] == 0.176


def test_device_funnel_pivot_has_device_rows():
    result = device_funnel_comparison(load("device_funnel"))
    assert set(result["device_category"]) == {"mobile", "desktop", "tablet"}
    assert "purchase" in result.columns


def test_cohort_retention_summary_orders_cohort_period():
    result = cohort_retention_summary(load("cohort_retention"))
    assert list(result["period_number"].head(3)) == [0, 1, 2]
    assert result.iloc[0]["retention_rate"] == 1.0


def test_customer_metrics_and_segmentation_use_sql_fields():
    customers = load("customer_summary")
    metrics = customer_metrics(customers)
    assert metrics.iloc[0]["customer_id"] == "C006"
    repeat = repeat_purchase_summary(customers)
    assert repeat["customers"].sum() == len(customers)
    segment = customer_segment_comparison(customers)
    assert set(segment["customer_segment"]) == {"loyal", "repeat", "new", "one_time"}
