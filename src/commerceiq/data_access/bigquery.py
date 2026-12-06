"""Small optional BigQuery reader for curated analytical views."""

from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd

_TABLE_RE = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+$")


class BigQueryReader:
    """Read configured BigQuery tables/views using Application Default Credentials.

    No credentials are embedded in this package. Authentication is delegated to
    google-cloud-bigquery's normal ADC chain (for example, a local gcloud login
    or a workload identity in a managed environment).
    """

    def __init__(self, client: Any | None = None, project: str | None = None) -> None:
        self.project = project or os.getenv("BIGQUERY_PROJECT")
        if client is None:
            try:
                from google.cloud import bigquery
            except ImportError as exc:
                raise ImportError(
                    "BigQuery support is optional. Install with `pip install -e '.[bigquery]'`."
                ) from exc
            client = bigquery.Client(project=self.project)
        self.client = client

    @staticmethod
    def _validate_table(table: str) -> None:
        if not _TABLE_RE.fullmatch(table):
            raise ValueError(
                "BigQuery view must be a fully qualified project.dataset.table identifier"
            )

    def read_table(self, table: str) -> pd.DataFrame:
        self._validate_table(table)
        table_ref = f"{table}"
        return self.client.list_rows(table_ref).to_dataframe()

    def read_views(self, views: dict[str, str]) -> dict[str, pd.DataFrame]:
        return {logical_name: self.read_table(table) for logical_name, table in views.items()}
