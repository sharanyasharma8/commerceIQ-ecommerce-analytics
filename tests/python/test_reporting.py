from pathlib import Path

import pandas as pd
import pytest

from commerceiq.contracts import MetricContract
from commerceiq.reporting.investigations import write_investigation_reports
from commerceiq.reporting.weekly_report import build_weekly_report

ROOT = Path(__file__).resolve().parents[2]


def load(name):
    return pd.read_csv(ROOT / f"tests/fixtures/{name}.csv")


def test_weekly_report_has_period_performance_product_funnel_customer_and_limits():
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    report = build_weekly_report(
        load("weekly_kpis"),
        load("product_performance"),
        load("device_funnel"),
        load("customer_summary"),
        as_of="2026-12-06",
        contract=contract,
        data_label="SYNTHETIC FIXTURES",
    )
    assert "2026-11-30 to 2026-12-06" in report
    assert "SYNTHETIC FIXTURES" in report
    assert "Revenue" in report and "Transactions" in report and "AOV" in report
    assert "Product and category observations" in report
    assert "Funnel and device performance" in report
    assert "Customer activity" in report
    assert "does not trigger a scheduled refresh" in report


def test_weekly_report_rejects_duplicate_days_and_non_seven_day_window():
    weekly = load("weekly_kpis")
    duplicate = pd.concat([weekly, weekly.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="at most one row"):
        build_weekly_report(duplicate)
    with pytest.raises(ValueError, match="fixed at seven"):
        build_weekly_report(weekly, window_days=14)


def test_investigations_are_written_from_contract_mapped_outputs(tmp_path):
    contract = MetricContract.from_file(ROOT / "config/metric_contract.example.json")
    frames = {
        "product_performance": load("product_performance"),
        "device_funnel": load("device_funnel"),
        "customer_summary": load("customer_summary"),
        "cohort_retention": load("cohort_retention"),
    }
    paths = write_investigation_reports(frames, tmp_path, "FIXTURE DATA", contract)
    assert len(paths) == 3
    product_report = paths[0].read_text(encoding="utf-8")
    assert "Spearman rho" in product_report
    assert "FIXTURE DATA" in product_report
    assert all(path.exists() for path in paths)
