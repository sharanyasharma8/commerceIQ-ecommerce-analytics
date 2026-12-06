from pathlib import Path

import pandas as pd
import pytest

from commerceiq.contracts import MetricContract
from commerceiq.reporting.investigations import (
    build_customer_investigation,
    write_investigation_reports,
)
from commerceiq.reporting.weekly_report import build_weekly_report

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return pd.read_csv(ROOT / f"tests/fixtures/{name}.csv")


def test_weekly_report_uses_canonical_daily_mart_and_documents_limits():
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    report = build_weekly_report(
        load("daily_kpis"),
        load("product_performance"),
        load("funnel_performance"),
        load("customer_rfm"),
        as_of="2021-01-31",
        contract=contract,
        data_label="SYNTHETIC FIXTURES",
    )
    assert "2021-01-25 to 2021-01-31" in report
    assert "SYNTHETIC FIXTURES" in report
    assert "Gross revenue" in report and "Distinct transactions" in report
    assert "Mean daily SQL average order value" in report
    assert "Product and category observations" in report
    assert "median_product_view_item_rows" in report
    assert "median_add_to_cart_item_rows" in report
    assert "Funnel and device performance" in report
    assert "Customer activity" in report
    assert "does not trigger a scheduled refresh" in report
    assert "not in the v1.0 contract" in report
    assert "2021-01-30 to 2021-01-31" in report


def test_weekly_report_includes_source_row_count_and_date_coverage():
    report = build_weekly_report(
        load("daily_kpis"),
        as_of="2021-01-31",
        data_label="BigQuery curated marts BigQuery exports",
    )
    assert "Data label:** BigQuery curated marts BigQuery exports" in report
    assert "Daily KPI mart source rows:** 14" in report
    assert "Daily KPI extract date coverage:** 2021-01-18 to 2021-01-31" in report


def test_weekly_report_rejects_duplicate_dates_and_non_seven_day_window():
    daily = load("daily_kpis")
    duplicate = pd.concat([daily, daily.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        build_weekly_report(duplicate)
    with pytest.raises(ValueError, match="fixed at seven"):
        build_weekly_report(daily, window_days=14)


def test_weekly_period_comparison_is_suppressed_when_previous_week_is_incomplete():
    daily = load("daily_kpis")
    daily = daily.loc[daily["event_date"] != "2021-01-18"]
    report = build_weekly_report(daily, as_of="2021-01-31")
    assert "Comparison period dates with source rows:** 6 of 7" in report
    assert "Gross revenue:** Not available" in report
    assert "Distinct transactions:** Not available" in report


def test_weekly_totals_are_not_reported_as_complete_when_a_current_day_is_missing():
    daily = load("daily_kpis")
    daily = daily.loc[daily["event_date"] != "2021-01-30"]
    report = build_weekly_report(daily, as_of="2021-01-31")
    assert "Current period dates with source rows:** 6 of 7" in report
    assert "Gross revenue (USD):** Not available" in report


def test_weekly_mean_metrics_are_suppressed_when_current_week_is_incomplete():
    daily = load("daily_kpis")
    daily = daily.loc[daily["event_date"] != "2021-01-30"]
    report = build_weekly_report(daily, as_of="2021-01-31")
    assert "Current period dates with source rows:** 6 of 7" in report
    assert "Mean daily SQL average order value (USD):** Not available" in report
    assert "Mean daily active users (SQL metric):** Not available" in report
    assert "Mean daily purchasers (SQL metric):** Not available" in report


def test_weekly_mean_aov_is_suppressed_when_one_daily_source_value_is_null():
    daily = load("daily_kpis")
    daily.loc[daily["event_date"] == "2021-01-30", "average_order_value_usd"] = None
    report = build_weekly_report(daily, as_of="2021-01-31")
    assert "Current period dates with source rows:** 7 of 7" in report
    assert "Mean daily SQL average order value (USD):** Not available" in report
    assert "Mean daily active users (SQL metric):** Not available" not in report


def test_weekly_report_does_not_use_funnel_rows_outside_the_reporting_window():
    funnel = load("funnel_performance")
    historical = funnel.iloc[[0]].copy()
    historical["event_date"] = "2021-01-20"
    historical["device_category"] = "mobile"
    historical["view_to_cart_rate"] = 0.99
    historical["sessions"] = 4000
    funnel = pd.concat([funnel, historical, historical.assign(event_date="2021-01-21")], ignore_index=True)
    report = build_weekly_report(
        load("daily_kpis"),
        funnel_performance=funnel,
        as_of="2021-01-31",
    )
    assert "For 2021-01-25 to 2021-01-31, the median view-to-cart SQL rate was highest for desktop" in report


def test_weekly_report_does_not_use_an_rfm_snapshot_from_after_as_of():
    customers = load("customer_rfm")
    customers["snapshot_date"] = "2021-02-01"
    report = build_weekly_report(
        load("daily_kpis"),
        customer_rfm=customers,
        as_of="2021-01-31",
    )
    assert "No RFM snapshot exists on or before the reporting end date 2021-01-31" in report


def test_customer_investigation_rejects_mixed_rfm_snapshot_dates():
    customers = load("customer_rfm")
    customers.loc[0, "snapshot_date"] = "2021-01-30"
    with pytest.raises(ValueError, match="multiple snapshot dates"):
        build_customer_investigation(customers, load("customer_cohorts"))


def test_investigations_are_written_from_canonical_mart_frames(tmp_path):
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    frames = {
        "product_performance": load("product_performance"),
        "funnel_performance": load("funnel_performance"),
        "device_performance": load("device_performance"),
        "customer_rfm": load("customer_rfm"),
        "customer_cohorts": load("customer_cohorts"),
    }
    paths = write_investigation_reports(frames, tmp_path, "FIXTURE DATA", contract)
    assert len(paths) == 3
    product_report = paths[0].read_text(encoding="utf-8")
    device_report = paths[1].read_text(encoding="utf-8")
    customer_report = paths[2].read_text(encoding="utf-8")
    assert "Spearman rho" in product_report
    assert "does not publish a product-level add-to-cart conversion rate" in product_report
    assert "high-engagement / lower-buyer diagnostic shortlist" in product_report.lower()
    assert "FIXTURE DATA" in product_report
    assert "percentage points" in device_report
    assert "cohort comparison at equal observed age" in customer_report.lower()
    assert "Product-category units and item revenue" in customer_report
    assert "item-level revenue" in customer_report
    assert all(path.exists() for path in paths)


def test_investigation_runner_reports_empty_mart_inputs(tmp_path):
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    frames = {
        "product_performance": load("product_performance"),
        "funnel_performance": load("funnel_performance"),
        "device_performance": load("device_performance"),
        "customer_rfm": load("customer_rfm"),
        "customer_cohorts": load("customer_cohorts"),
    }
    frames["customer_cohorts"] = frames["customer_cohorts"].iloc[0:0]
    with pytest.raises(ValueError, match="returned no rows"):
        write_investigation_reports(frames, tmp_path, "FIXTURE DATA", contract)
