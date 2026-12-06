"""Run the three business investigations from local curated SQL output files."""

from __future__ import annotations

import argparse
from pathlib import Path

from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views
from commerceiq.reporting.investigations import write_investigation_reports


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["local", "bigquery"], default="local")
    parser.add_argument("--input-dir", type=Path, default=None)
    parser.add_argument("--contract", type=Path, default=Path("config/metric_contract.example.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("reports/investigations"))
    args = parser.parse_args()
    contract = MetricContract.from_file(args.contract)
    frames = load_views(
        args.source,
        contract,
        input_dir=args.input_dir,
        required=["product_performance", "device_funnel", "customer_summary", "cohort_retention"],
    )
    paths = write_investigation_reports(
        frames, args.output_dir, data_label=f"Local curated outputs in {args.input_dir}", contract=contract
    )
    for path in paths:
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
