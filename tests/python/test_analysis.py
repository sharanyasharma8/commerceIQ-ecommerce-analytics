from pathlib import Path

import pandas as pd
import pytest

from commerceiq.analysis.customer import (
    cohort_retention_summary,
    customer_metrics,
    customer_segment_comparison,
    repeat_purchase_summary,
)
from commerceiq.analysis.product import (
    category_price_band_comparison,
    device_funnel_comparison,
    device_performance_summary,
    funnel_stage_comparison,
    product_engagement_vs_conversion,
    product_rate_outliers,
)

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return pd.read_csv(ROOT / f"tests/fixtures/{name}.csv")


def test_product_view_and_add_to_cart_event_association_uses_source_counts():
    frame = load("product_performance")
    result = product_engagement_vs_conversion(frame)
    assert result["n_products"] == 8
    assert result["spearman_r"] is not None
    assert result["products"].iloc[0]["product_id"] == "P002"
    assert result["conversion_rate_available"] is False
    assert "add_to_cart_events" in result["products"].columns


def test_category_summary_does_not_invent_missing_price_band():
    frame = load("product_performance")
    summary = category_price_band_comparison(frame)
    assert {"category", "product_count", "median_add_to_cart_events"}.issubset(summary.columns)
    assert "price_band" not in summary.columns
    outliers = product_rate_outliers(frame)
    assert list(outliers["product_id"]) == ["P002"]


def test_funnel_stage_comparison_preserves_sql_rates():
    result = funnel_stage_comparison(load("funnel_performance"))
    assert set(result["stage_metric"]) == {
        "view_to_cart_rate", "cart_to_checkout_rate", "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    }
    assert result.iloc[0]["sql_stage_rate"] == 0.1714


def test_device_funnel_comparison_uses_median_sql_rates():
    result = device_funnel_comparison(load("funnel_performance"))
    assert set(result["device_category"]) == {"mobile", "desktop", "tablet"}
    assert "view_to_cart_rate" in result.columns


def test_cohort_retention_summary_uses_contract_columns_and_orders_periods():
    result = cohort_retention_summary(load("customer_cohorts"))
    assert list(result["months_since_first_purchase"].head(3)) == [0, 1, 2]
    assert result.iloc[0]["retention_rate"] == 1.0


def test_customer_metrics_repeat_purchase_and_rule_based_segmentation():
    customers = load("customer_rfm")
    metrics = customer_metrics(customers)
    assert metrics.iloc[0]["customer_id"] == "C006"
    repeat = repeat_purchase_summary(customers)
    assert repeat["customers"].sum() == len(customers)
    segments = customer_segment_comparison(customers)
    assert {"single", "repeat", "frequent"}.issubset(set(segments["frequency_band"].astype(str)))


def test_product_counts_reject_null_or_non_numeric_rows_instead_of_dropping_them():
    products = load("product_performance")
    products.loc[0, "product_view_events"] = None
    with pytest.raises(ValueError, match="null values"):
        product_engagement_vs_conversion(products)


def test_customer_frequency_and_recency_are_required_but_monetary_value_can_be_null():
    customers = load("customer_rfm")
    customers.loc[0, "monetary_value_usd"] = None
    assert customer_metrics(customers)["monetary_value_usd"].isna().sum() == 1
    customers.loc[0, "frequency_transactions"] = None
    with pytest.raises(ValueError, match="null values"):
        customer_metrics(customers)


def test_device_performance_preserves_source_metrics_and_grain():
    result = device_performance_summary(load("device_performance"))
    assert set(result["device_category"]) == {"desktop", "mobile", "tablet"}
    assert "purchase_conversion_rate" in result.columns
    assert {"gross_revenue_usd", "average_order_value_usd"}.issubset(result.columns)
    duplicate = pd.concat([load("device_performance")] * 2, ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        device_performance_summary(duplicate)