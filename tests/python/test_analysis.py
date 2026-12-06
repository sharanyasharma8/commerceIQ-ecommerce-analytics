from pathlib import Path

import pandas as pd
import pytest

from commerceiq.reporting.investigations import (
    build_device_investigation,
    build_product_investigation,
)

from commerceiq.analysis.customer import (
    cohort_retention_summary,
    customer_metrics,
    customer_segment_comparison,
    repeat_purchase_summary,
)
from commerceiq.analysis.product import (
    category_price_band_comparison,
    category_purchase_summary,
    device_funnel_comparison,
    device_performance_summary,
    funnel_stage_comparison,
    product_engagement_vs_conversion,
    product_rate_outliers,
)

ROOT = Path(__file__).resolve().parents[2]


def load_raw(name):
    return pd.read_csv(ROOT / f"tests/fixtures/{name}.csv")


def load(name):
    return load_raw(name)


def test_product_activity_uses_published_counts_and_diagnostic_shortlist():
    result = product_engagement_vs_conversion(load("product_performance"))
    assert result["n_products"] == 8
    assert result["spearman_r"] is not None
    assert result["products"].iloc[0]["product_id"] == "P001"
    assert result["conversion_rate_available"] is False
    assert result["price_band_available"] is False
    assert "add_to_cart_item_rows" in result["products"].columns
    assert "buyer_users" in result["products"].columns
    assert set(result["high_engagement_lower_buyer_count"]["product_id"]) == {"P003"}



def test_final_account1_item_row_columns_feed_product_investigation_directly():
    source = load_raw("product_performance")
    assert {
        "product_view_item_rows", "add_to_cart_item_rows", "purchase_item_rows"
    }.issubset(source.columns)
    result = product_engagement_vs_conversion(source)
    assert result["n_products"] == 8

    report = build_product_investigation(source)
    assert "product_view_item_rows" in report
    assert "add_to_cart_item_rows" in report
    assert "purchase_item_rows" in report

def test_category_summary_uses_purchase_fields_and_does_not_invent_price_band():
    summary = category_price_band_comparison(load("product_performance"))
    assert {
        "category", "product_count", "median_add_to_cart_item_rows",
        "median_purchase_item_rows", "median_buyer_users",
    }.issubset(summary.columns)
    assert "price_band" not in summary.columns
    outliers = product_rate_outliers(load("product_performance"))
    assert list(outliers["product_id"]) == ["P002"]


def test_category_purchase_summary_uses_item_revenue_and_units_sold():
    summary = category_purchase_summary(load("product_performance"))
    assert {"category", "product_count", "units_sold", "item_revenue_usd"}.issubset(
        summary.columns
    )
    assert summary["units_sold"].sum() == load("product_performance")["units_sold"].sum()
    assert summary["item_revenue_usd"].sum() == pytest.approx(
        load("product_performance")["item_revenue_usd"].sum()
    )


def test_funnel_stage_comparison_preserves_sql_rates_and_all_stages():
    result = funnel_stage_comparison(load("funnel_performance"))
    assert set(result["stage_metric"]) == {
        "view_to_cart_rate",
        "cart_to_checkout_rate",
        "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    }
    assert result.iloc[0]["sql_stage_rate"] == 0.1714


def test_device_funnel_summary_includes_source_rows_and_session_context():
    result = device_funnel_comparison(load("funnel_performance"))
    assert set(result["device_category"]) == {"mobile", "desktop", "tablet"}
    assert "view_to_cart_rate" in result.columns
    assert result.set_index("device_category").loc["mobile", "source_rows"] == 2
    assert result.set_index("device_category").loc["mobile", "source_sessions"] == 5700


def test_cohort_retention_summary_uses_source_rates_and_orders_periods():
    result = cohort_retention_summary(load("customer_cohorts"))
    assert list(result["months_since_first_purchase"].head(3)) == [0, 1, 2]
    assert result.iloc[0]["retention_rate"] == 1.0
    assert result.iloc[1]["retention_rate"] == 0.42


def test_stage_reach_ratio_can_exceed_one_when_stage_sets_are_not_nested():
    funnel = load("funnel_performance")
    funnel.loc[0, "product_view_sessions"] = 100
    funnel.loc[0, "add_to_cart_sessions"] = 110
    funnel.loc[0, "view_to_cart_rate"] = 1.1
    funnel.loc[0, "cart_to_checkout_rate"] = 210 / 110

    result = funnel_stage_comparison(funnel)
    source_row = result.loc[
        (result["event_date"] == "2021-01-30")
        & (result["device_category"] == "mobile")
        & (result["stage_metric"] == "view_to_cart_rate")
    ]
    assert source_row.iloc[0]["sql_stage_rate"] == pytest.approx(1.1)

    comparison = device_funnel_comparison(funnel)
    assert comparison["view_to_cart_rate"].notna().all()


def test_true_subset_rates_still_cannot_exceed_one():
    funnel = load("funnel_performance")
    funnel.loc[0, "purchase_sessions"] = 2900
    funnel.loc[0, "session_purchase_conversion_rate"] = 2900 / 2800
    with pytest.raises(ValueError, match="does not reconcile"):
        device_funnel_comparison(funnel)


def test_funnel_rates_must_match_sql_published_numerators_and_denominators():
    funnel = load("funnel_performance")
    funnel.loc[0, "view_to_cart_rate"] = 0.99
    with pytest.raises(ValueError, match="does not reconcile"):
        device_funnel_comparison(funnel)


def test_cohort_retention_rate_must_match_sql_published_counts():
    cohorts = load("customer_cohorts")
    cohorts.loc[0, "retention_rate"] = 0.95
    with pytest.raises(ValueError, match="does not reconcile"):
        cohort_retention_summary(cohorts)


def test_device_purchase_conversion_rate_must_match_sql_published_counts():
    device = load("device_performance")
    device.loc[0, "purchase_conversion_rate"] = 0.5
    with pytest.raises(ValueError, match="does not reconcile"):
        device_performance_summary(device)


def test_cohort_retention_rejects_duplicate_grain_and_invalid_counts():
    cohorts = load("customer_cohorts")
    duplicate = pd.concat([cohorts, cohorts.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        cohort_retention_summary(duplicate)
    invalid = cohorts.copy()
    invalid.loc[0, "retained_customers"] = 101
    with pytest.raises(ValueError, match="cannot exceed"):
        cohort_retention_summary(invalid)


def test_customer_metrics_repeat_purchase_and_rule_based_segmentation():
    customers = load("customer_rfm")
    metrics = customer_metrics(customers)
    assert metrics.iloc[0]["customer_id"] == "C006"
    repeat = repeat_purchase_summary(customers)
    assert repeat["customers"].sum() == len(customers)
    assert {"median_recency_days", "median_observed_monetary_value_usd"}.issubset(repeat.columns)
    segments = customer_segment_comparison(customers)
    assert {"single", "repeat", "frequent"}.issubset(set(segments["frequency_band"].astype(str)))


def test_canonical_product_and_funnel_schema_gaps_fail_explicitly():
    products = load("product_performance").drop(columns=["buyer_users"])
    with pytest.raises(ValueError, match="buyer_users"):
        product_engagement_vs_conversion(products)

    funnel = load("funnel_performance").drop(columns=["cart_to_checkout_rate"])
    with pytest.raises(ValueError, match="cart_to_checkout_rate"):
        device_funnel_comparison(funnel)


def test_product_counts_reject_null_or_non_numeric_rows_instead_of_dropping_them():
    products = load("product_performance")
    products.loc[0, "product_view_item_rows"] = None
    with pytest.raises(ValueError, match="null values"):
        product_engagement_vs_conversion(products)
    products = load("product_performance")
    products["add_to_cart_item_rows"] = products["add_to_cart_item_rows"].astype(object)
    products.loc[0, "add_to_cart_item_rows"] = "not-a-count"
    with pytest.raises(ValueError, match="numeric"):
        product_engagement_vs_conversion(products)


def test_customer_frequency_and_recency_are_required_but_monetary_value_can_be_null():
    customers = load("customer_rfm")
    customers.loc[0, "monetary_value_usd"] = None
    assert customer_metrics(customers)["monetary_value_usd"].isna().sum() == 1
    customers.loc[0, "frequency_transactions"] = None
    with pytest.raises(ValueError, match="null values"):
        customer_metrics(customers)


def test_device_funnel_keeps_null_device_categories():
    funnel = load("funnel_performance")
    funnel.loc[0, "device_category"] = None

    result = device_funnel_comparison(funnel)

    null_device = result.loc[result["device_category"].isna()]
    assert len(null_device) == 1
    assert null_device.iloc[0]["source_rows"] == 1
    assert pd.notna(null_device.iloc[0]["session_purchase_conversion_rate"])


def test_device_investigation_labels_null_device_category():
    funnel = load("funnel_performance")
    funnel.loc[0, "device_category"] = None
    report = build_device_investigation(funnel)

    assert "Unspecified / NULL" in report
    assert "nan highest" not in report
    assert "nan lowest" not in report


def test_customer_segment_thresholds_must_define_three_distinct_bands():
    with pytest.raises(ValueError, match="recent_days < cooling_days"):
        customer_segment_comparison(
            load("customer_rfm"),
            recent_days=30,
            cooling_days=30,
        )


def test_product_outlier_threshold_must_be_finite():
    with pytest.raises(ValueError, match="finite number"):
        product_rate_outliers(load("product_performance"), threshold=float("nan"))


def test_device_performance_preserves_source_metrics_and_grain():
    result = device_performance_summary(load("device_performance"))
    assert set(result["device_category"]) == {"desktop", "mobile", "tablet"}
    assert "purchase_conversion_rate" in result.columns
    assert {"gross_revenue_usd", "average_order_value_usd"}.issubset(result.columns)
    duplicate = pd.concat([load("device_performance")] * 2, ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        device_performance_summary(duplicate)



