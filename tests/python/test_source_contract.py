from pathlib import Path

import pandas as pd

from commerceiq.contracts import MetricContract
from commerceiq.reporting.investigations import _normalise

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"

EXPECTED_COLUMNS = {
    "daily_kpis": [
        "event_date", "event_count", "active_users", "sessions",
        "product_view_events", "product_view_sessions",
        "add_to_cart_events", "add_to_cart_sessions",
        "checkout_events", "checkout_sessions", "purchase_events",
        "distinct_transactions", "purchasers", "gross_revenue_usd",
        "average_order_value_usd", "purchase_conversion_rate",
    ],
    "funnel_performance": [
        "event_date", "device_category", "operating_system", "browser",
        "sessions", "product_view_sessions", "add_to_cart_sessions",
        "checkout_sessions", "purchase_sessions", "view_to_cart_rate",
        "cart_to_checkout_rate", "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    ],
    "product_performance": [
        "product_id", "product_name", "brand", "category",
        "product_view_item_rows", "add_to_cart_item_rows",
        "purchase_item_rows", "units_sold", "item_revenue_usd",
        "product_view_users", "buyer_users",
    ],
    "customer_cohorts": [
        "cohort_month", "activity_month", "months_since_first_purchase",
        "cohort_customers", "retained_customers", "retention_rate",
    ],
    "customer_rfm": [
        "customer_id", "customer_key_type", "snapshot_date",
        "first_purchase_date", "last_purchase_date", "recency_days",
        "frequency_transactions", "monetary_value_usd",
        "average_order_value_usd",
    ],
    "device_performance": [
        "device_category", "operating_system", "browser", "sessions",
        "active_users", "purchase_sessions", "transactions", "purchasers",
        "gross_revenue_usd", "average_order_value_usd",
        "purchase_conversion_rate",
    ],
}


def test_all_six_fixture_headers_match_the_frozen_account1_mart_contract():
    for mart, expected in EXPECTED_COLUMNS.items():
        actual = pd.read_csv(FIXTURES / f"{mart}.csv", nrows=0).columns.tolist()
        assert actual == expected, f"{mart} fixture does not match the SQL mart contract"


def test_product_item_row_names_remain_source_native_and_daily_events_stay_separate():
    contract = MetricContract.from_file(ROOT / "config" / "metric_contract.example.json")
    frames = {
        mart: pd.read_csv(FIXTURES / f"{mart}.csv")
        for mart in EXPECTED_COLUMNS
    }
    normalised = _normalise(frames, contract)

    # Product mart action columns stay in source-native item-row names.
    product = normalised["product_performance"]
    assert {
        "product_view_item_rows", "add_to_cart_item_rows", "purchase_item_rows"
    }.issubset(product.columns)
    assert "product_view_events" not in product.columns
    assert "add_to_cart_events" not in product.columns
    assert "purchase_events" not in product.columns

    # These daily fields must keep their event-grain meaning and source names.
    daily = normalised["daily_kpis"]
    assert daily.loc[0, "product_view_events"] == frames["daily_kpis"].loc[0, "product_view_events"]
    assert daily.loc[0, "add_to_cart_events"] == frames["daily_kpis"].loc[0, "add_to_cart_events"]
    assert daily.loc[0, "purchase_events"] == frames["daily_kpis"].loc[0, "purchase_events"]

    # Contract selectors distinguish daily event counts from product item rows.
    assert contract.column("product_view_events") == "product_view_events"
    assert contract.column("add_to_cart_events") == "add_to_cart_events"
    assert contract.column("purchase_events") == "purchase_events"
    assert contract.column("product_view_item_rows") == "product_view_item_rows"
    assert contract.column("add_to_cart_item_rows") == "add_to_cart_item_rows"
    assert contract.column("purchase_item_rows") == "purchase_item_rows"

    # Global financial aliases remain consumable by device performance analysis.
    device = normalised["device_performance"]
    assert {"revenue", "aov"}.issubset(device.columns)


def test_cohort_and_device_sql_rates_reconcile_to_their_published_counts():
    cohorts = pd.read_csv(FIXTURES / "customer_cohorts.csv")
    cohort_rate = cohorts["retained_customers"] / cohorts["cohort_customers"]
    assert ((cohort_rate - cohorts["retention_rate"]).abs() <= 0.0002).all()

    devices = pd.read_csv(FIXTURES / "device_performance.csv")
    device_rate = devices["purchase_sessions"] / devices["sessions"]
    assert ((device_rate - devices["purchase_conversion_rate"]).abs() <= 0.0002).all()


def test_sql_funnel_rate_fields_are_preserved_by_contract_normalisation():
    contract = MetricContract.from_file(ROOT / "config" / "metric_contract.example.json")
    source = pd.read_csv(FIXTURES / "funnel_performance.csv")
    normalised = _normalise({"funnel_performance": source}, contract)["funnel_performance"]
    rate_columns = [
        "view_to_cart_rate",
        "cart_to_checkout_rate",
        "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    ]
    for column in rate_columns:
        pd.testing.assert_series_equal(normalised[column], source[column])
