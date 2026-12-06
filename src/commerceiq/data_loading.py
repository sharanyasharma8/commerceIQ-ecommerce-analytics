"""Load the six curated analytical marts from local files or BigQuery."""

from __future__ import annotations

from pathlib import Path
from typing import Literal, Mapping

import pandas as pd

from commerceiq.contracts import MetricContract


def read_frame(path: str | Path) -> pd.DataFrame:
    """Read a CSV or Parquet frame and report malformed/empty file errors clearly."""
    source = Path(path)
    if not source.is_file():
        raise FileNotFoundError(f"Analytical input not found: {source}")
    suffix = source.suffix.lower()
    try:
        if suffix == ".csv":
            frame = pd.read_csv(source)
        elif suffix in {".parquet", ".pq"}:
            try:
                frame = pd.read_parquet(source)
            except ImportError as exc:
                raise ImportError(
                    "Parquet input requires pip install -e '.[parquet]'."
                ) from exc
        else:
            raise ValueError(f"Unsupported input format '{suffix}'. Use CSV or Parquet.")
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"Analytical input is an empty file with no header: {source}") from exc
    except pd.errors.ParserError as exc:
        raise ValueError(f"Analytical input is malformed: {source}: {exc}") from exc
    if not isinstance(frame, pd.DataFrame):
        raise TypeError(f"Analytical input did not produce a DataFrame: {source}")
    return frame


def load_local_views(
    directory: str | Path, contract: MetricContract, required: list[str] | None = None
) -> dict[str, pd.DataFrame]:
    """Load logical mart CSV/Parquet files; Parquet takes precedence."""
    root = Path(directory)
    if not root.is_dir():
        raise FileNotFoundError(f"Analytical input directory not found: {root}")
    keys = required if required is not None else list(contract.views)
    if not keys:
        raise ValueError("No analytical marts were requested")
    unknown = sorted(set(keys) - set(contract.views))
    if unknown:
        raise KeyError(f"Contract does not define requested logical marts: {unknown}")
    loaded: dict[str, pd.DataFrame] = {}
    for key in keys:
        candidates = [root / f"{key}.parquet", root / f"{key}.csv"]
        match = next((candidate for candidate in candidates if candidate.is_file()), None)
        if match is None:
            raise FileNotFoundError(
                f"No CSV/Parquet file found for logical mart '{key}' in {root}"
            )
        loaded[key] = read_frame(match)
    return loaded


def load_bigquery_views(
    contract: MetricContract,
    required: list[str] | None = None,
    client: object | None = None,
) -> dict[str, pd.DataFrame]:
    """Read configured BigQuery marts; authentication is delegated to ADC."""
    from commerceiq.data_access.bigquery import BigQueryReader

    keys = required if required is not None else list(contract.views)
    if not keys:
        raise ValueError("No analytical marts were requested")
    views = {key: contract.view(key) for key in keys}
    return BigQueryReader(client=client).read_views(views)


def load_views(
    source: Literal["local", "bigquery"],
    contract: MetricContract,
    input_dir: str | Path | None = None,
    required: list[str] | None = None,
    bigquery_client: object | None = None,
) -> dict[str, pd.DataFrame]:
    """Load requested mart frames without silently changing source values."""
    if source == "local":
        if input_dir is None:
            raise ValueError("input_dir is required for local loading")
        return load_local_views(input_dir, contract, required)
    if source == "bigquery":
        return load_bigquery_views(contract, required, bigquery_client)
    raise ValueError("source must be either 'local' or 'bigquery'")


def require_nonempty_views(
    frames: Mapping[str, pd.DataFrame], required: list[str] | None = None
) -> None:
    """Fail explicitly when a requested mart query/extract returned zero rows."""
    keys = required if required is not None else list(frames)
    empty = [key for key in keys if key not in frames or frames[key].empty]
    if empty:
        raise ValueError(
            "The following required analytical marts returned no rows: "
            f"{empty}. Confirm source date coverage and that the six required marts have been materialised."
        )
