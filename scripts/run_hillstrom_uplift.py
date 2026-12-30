import argparse
import json
from pathlib import Path

import pandas as pd

from commerceiq.research.hillstrom_uplift import evaluate_hillstrom_uplift


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("reports/hillstrom_uplift.json"))
    args = parser.parse_args()
    result = evaluate_hillstrom_uplift(pd.read_csv(args.input))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Wrote Hillstrom uplift results to {args.output}")


if __name__ == "__main__":
    main()
