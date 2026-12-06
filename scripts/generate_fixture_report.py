"""Generate a sample weekly report from deterministic synthetic fixtures."""

from pathlib import Path

import pandas as pd

from commerceiq.contracts import MetricContract
from commerceiq.reporting.weekly_report import build_weekly_report

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
contract = MetricContract.from_file(ROOT / "config" / "metric_contract.example.json")
frames = {
    name: pd.read_csv(FIXTURES / f"{name}.csv")
    for name in ["daily_kpis", "product_performance", "funnel_performance", "customer_rfm"]
}
report = build_weekly_report(
    frames["daily_kpis"],
    frames["product_performance"],
    frames["funnel_performance"],
    frames["customer_rfm"],
    as_of="2021-01-31",
    contract=contract,
    data_label="SYNTHETIC FIXTURES — demonstration only; not measured Google Merchandise Store results",
)
output = ROOT / "reports" / "examples" / "weekly_report_fixture.md"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(report, encoding="utf-8")
print(f"Wrote {output}")