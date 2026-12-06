"""Generate an example weekly report from deterministic, synthetic fixtures."""

from pathlib import Path

import pandas as pd

from commerceiq.contracts import MetricContract
from commerceiq.reporting.weekly_report import build_weekly_report


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
contract = MetricContract.from_file(ROOT / "config" / "metric_contract.example.json")
frames = {
    name: pd.read_csv(FIXTURES / f"{name}.csv")
    for name in ["weekly_kpis", "product_performance", "device_funnel", "customer_summary"]
}
report = build_weekly_report(
    frames["weekly_kpis"],
    frames["product_performance"],
    frames["device_funnel"],
    frames["customer_summary"],
    as_of="2026-12-06",
    contract=contract,
    data_label="SYNTHETIC FIXTURES — demonstration only; not historical GA4 data",
)
output = ROOT / "reports" / "examples" / "weekly_report_fixture.md"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(report, encoding="utf-8")
print(f"Wrote {output}")
