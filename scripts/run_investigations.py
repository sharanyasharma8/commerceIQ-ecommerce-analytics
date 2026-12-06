"""Run the three investigations from the Account 1 curated SQL marts."""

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
        required=[
            "product_performance", "funnel_performance", "device_performance",
            "customer_rfm", "customer_cohorts",
        ],
    )
    paths = write_investigation_reports(
        frames,
        args.output_dir,
        data_label=f"{args.source} curated Account 1 marts",
        contract=contract,
    )
    for path in paths:
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()