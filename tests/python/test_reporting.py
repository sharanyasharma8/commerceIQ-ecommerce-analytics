from pathlib import Path

import pandas as pd
import pytest

from commerceiq.contracts import MetricContract
from commerceiq.reporting.investigations import write_investigation_reports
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
    assert "Funnel and device performance" in report
    assert "Customer activity" in report
    assert "does not trigger a scheduled refresh" in report
    assert "not a conversion probability" in report


def test_weekly_report_rejects_duplicate_dates_and_non_seven_day_window():
    daily = load("daily_kpis")
    duplicate = pd.concat([daily, daily.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        build_weekly_report(duplicate)
    with pytest.raises(ValueError, match="fixed at seven"):
        build_weekly_report(daily, window_days=14)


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
    assert "Spearman rho" in product_report
    assert "does not publish a product-level add-to-cart conversion rate" in product_report
    assert "FIXTURE DATA" in product_report
    assert all(path.exists() for path in paths)