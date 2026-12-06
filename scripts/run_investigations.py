"""Run the three investigations from Account 1's curated SQL marts."""

from __future__ import annotations

import argparse
from pathlib import Path

from commerceiq.contracts import MetricContract
from commerceiq.data_loading import load_views, require_nonempty_views
from commerceiq.reporting.investigations import write_investigation_reports


REQUIRED_VIEWS = [
    "product_performance",
    "funnel_performance",
    "device_performance",
    "customer_rfm",
    "customer_cohorts",
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate the three investigation reports from curated SQL marts"
    )
    parser.add_argument("--source", choices=["local", "bigquery"], default="local")
    parser.add_argument("--input-dir", type=Path, default=None)
    parser.add_argument(
        "--contract", type=Path, default=Path("config/metric_contract.example.json")
    )
    parser.add_argument("--output-dir", type=Path, default=Path("reports/investigations"))
    parser.add_argument(
        "--data-label",
        default=None,
        help="Explicit provenance label for generated reports (e.g. fixture/demo extracts).",
    )
    args = parser.parse_args()

    contract = MetricContract.from_file(args.contract)
    frames = load_views(
        args.source,
        contract,
        input_dir=args.input_dir,
        required=REQUIRED_VIEWS,
    )
    require_nonempty_views(frames, REQUIRED_VIEWS)
    data_label = args.data_label or (
        "BigQuery curated Account 1 marts"
        if args.source == "bigquery"
        else "Local curated Account 1 mart extracts"
    )
    paths = write_investigation_reports(
        frames,
        args.output_dir,
        data_label=data_label,
        contract=contract,
    )
    for path in paths:
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
