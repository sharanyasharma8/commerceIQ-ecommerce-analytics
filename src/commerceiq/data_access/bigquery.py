"""Optional BigQuery reader for curated analytical marts."""

from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd

_TABLE_RE = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+$")


class BigQueryReader:
    """Read fully-qualified tables/views using Application Default Credentials.

    Credential material is not stored by this package. Authentication uses Application Default Credentials.
    """

    def __init__(self, client: Any | None = None, project: str | None = None) -> None:
        self.project = project or os.getenv("BIGQUERY_PROJECT")
        if client is None:
            try:
                from google.cloud import bigquery
            except ImportError as exc:
                raise ImportError(
                    "BigQuery support is optional. Install with pip install -e '.[bigquery]'."
                ) from exc
            try:
                client = bigquery.Client(project=self.project)
            except Exception as exc:
                raise RuntimeError(
                    "Could not initialise the BigQuery client. Configure BIGQUERY_PROJECT "
                    "and authenticate with Application Default Credentials."
                ) from exc
        self.client = client

    @staticmethod
    def _validate_table(table: str) -> None:
        if not isinstance(table, str) or not _TABLE_RE.fullmatch(table):
            raise ValueError(
                "BigQuery mart must be a fully qualified project.dataset.table identifier; "
                "the example project placeholder must be resolved first."
            )

    def read_table(self, table: str) -> pd.DataFrame:
        """Read every row and preserve the returned schema, including zero-row results."""
        self._validate_table(table)
        try:
            rows = self.client.list_rows(table)
            frame = rows.to_dataframe()
        except Exception as exc:
            raise RuntimeError(
                f"Unable to read BigQuery mart '{table}'. Verify that the table/view exists, "
                "the configured project is correct, and the active ADC identity has "
                "BigQuery Data Viewer (bigquery.tables.getData) access on the table."
            ) from exc
        if not isinstance(frame, pd.DataFrame):
            raise TypeError(f"BigQuery mart '{table}' did not return a pandas DataFrame")
        return frame

    def read_views(self, views: dict[str, str]) -> dict[str, pd.DataFrame]:
        """Read configured views sequentially so errors identify the failed mart."""
        result: dict[str, pd.DataFrame] = {}
        for logical_name, table in views.items():
            try:
                result[logical_name] = self.read_table(table)
            except Exception as exc:
                raise RuntimeError(
                    f"Failed loading logical mart '{logical_name}' ({table}): {exc}"
                ) from exc
        return result
