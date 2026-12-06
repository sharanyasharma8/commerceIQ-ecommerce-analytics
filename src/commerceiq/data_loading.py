"""Load curated SQL analytical outputs from local files or BigQuery."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import pandas as pd

from commerceiq.contracts import MetricContract


def read_frame(path: str | Path) -> pd.DataFrame:
    """Read a CSV or Parquet analytical output based on its file extension."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Analytical input not found: {source}")
    suffix = source.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(source)
    if suffix in {".parquet", ".pq"}:
        try:
            return pd.read_parquet(source)
        except ImportError as exc:
            raise ImportError("Parquet input requires `pip install -e '.[parquet]'`.") from exc
    raise ValueError(f"Unsupported input format '{suffix}'. Use CSV or Parquet.")


def load_local_views(
    directory: str | Path, contract: MetricContract, required: list[str] | None = None
) -> dict[str, pd.DataFrame]:
    """Load configured views from `<directory>/<logical_view>.(csv|parquet)`.

    A view may be supplied as CSV or Parquet. If both exist, Parquet is preferred.
    """
    root = Path(directory)
    if not root.is_dir():
        raise FileNotFoundError(f"Input directory not found: {root}")
    keys = required or list(contract.views)
    loaded: dict[str, pd.DataFrame] = {}
    for key in keys:
        candidates = [root / f"{key}.parquet", root / f"{key}.csv"]
        match = next((candidate for candidate in candidates if candidate.is_file()), None)
        if match is None:
            raise FileNotFoundError(
                f"No CSV/Parquet file found for view '{key}' in {root}"
            )
        loaded[key] = read_frame(match)
    return loaded


def load_bigquery_views(
    contract: MetricContract, required: list[str] | None = None, client: object | None = None
) -> dict[str, pd.DataFrame]:
    """Load configured BigQuery outputs; imports the optional client lazily."""
    from commerceiq.data_access.bigquery import BigQueryReader

    keys = required or list(contract.views)
    views = {key: contract.view(key) for key in keys}
    return BigQueryReader(client=client).read_views(views)


def load_views(
    source: Literal["local", "bigquery"],
    contract: MetricContract,
    input_dir: str | Path | None = None,
    required: list[str] | None = None,
    bigquery_client: object | None = None,
) -> dict[str, pd.DataFrame]:
    if source == "local":
        if input_dir is None:
            raise ValueError("input_dir is required for local loading")
        return load_local_views(input_dir, contract, required)
    if source == "bigquery":
        return load_bigquery_views(contract, required, bigquery_client)
    raise ValueError("source must be either 'local' or 'bigquery'")
