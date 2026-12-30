import argparse
import json
from pathlib import Path

from commerceiq.research.customer_value import load_online_retail_ii, run_customer_value_study


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--horizon-months", type=int, default=6)
    parser.add_argument("--output-dir", type=Path, default=Path("reports/customer_value"))
    args = parser.parse_args()
    transactions = load_online_retail_ii(args.input)
    result = run_customer_value_study(transactions, horizon_months=args.horizon_months)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    summary = {key: value for key, value in result.items() if not hasattr(value, "to_csv")}
    (args.output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False), encoding="utf-8"
    )
    result["predictions"].to_csv(args.output_dir / "predictions.csv", index=False)
    result["decile_summary"].to_csv(args.output_dir / "decile_summary.csv", index=False)
    result["segment_profiles"].to_csv(args.output_dir / "segment_profiles.csv", index=False)
    print(f"Wrote customer-value research outputs to {args.output_dir}")


if __name__ == "__main__":
    main()
