"""Validated adapter between the published SQL contract and Python consumers."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_VIEW_RE = re.compile(r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_]+\.[A-Za-z0-9_]+$")


@dataclass(frozen=True)
class MetricContract:
    """Logical mart names and source-column aliases from the shared SQL contract."""

    views: dict[str, str]
    columns: dict[str, str]

    @classmethod
    def from_file(cls, path: str | Path) -> "MetricContract":
        contract_path = Path(path)
        if not contract_path.is_file():
            raise FileNotFoundError(f"Metric contract not found: {contract_path}")
        try:
            payload: Any = json.loads(contract_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"Metric contract is not valid JSON: {contract_path} "
                f"(line {exc.lineno}, column {exc.colno})"
            ) from exc
        if not isinstance(payload, dict):
            raise ValueError("Metric contract root must be a JSON object")
        views = payload.get("views")
        columns = payload.get("columns")
        if not isinstance(views, dict) or not isinstance(columns, dict):
            raise ValueError("Contract must contain object-valued 'views' and 'columns'")
        if not views or not columns:
            raise ValueError("Contract 'views' and 'columns' mappings cannot be empty")
        for mapping in (views, columns):
            for name, value in mapping.items():
                if not isinstance(name, str) or not name.strip():
                    raise ValueError("Contract mapping keys must be non-empty strings")
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Contract mapping '{name}' must have a non-empty string value")
        return cls(
            views={str(key): str(value).strip() for key, value in views.items()},
            columns={str(key): str(value).strip() for key, value in columns.items()},
        )

    def view(self, key: str) -> str:
        """Resolve a fully-qualified mart identifier.

        The example contract uses YOUR_GCP_PROJECT. BIGQUERY_PROJECT may supply
        that value at runtime; credentials are still provided through ADC.
        """
        try:
            raw = self.views[key]
        except KeyError as exc:
            raise KeyError(f"Contract does not define view '{key}'") from exc
        project = os.getenv("BIGQUERY_PROJECT")
        resolved = raw.replace("$" + "{BIGQUERY_PROJECT}", project or "")
        if "YOUR_GCP_PROJECT" in resolved:
            if not project:
                raise ValueError(
                    f"View '{key}' still contains YOUR_GCP_PROJECT. Set BIGQUERY_PROJECT "
                    "or replace the project placeholder in your contract."
                )
            resolved = resolved.replace("YOUR_GCP_PROJECT", project)
        if not _VIEW_RE.fullmatch(resolved):
            raise ValueError(
                f"View '{key}' must resolve to project.dataset.table; received '{resolved}'."
            )
        return resolved

    def column(self, key: str) -> str:
        try:
            return self.columns[key]
        except KeyError as exc:
            raise KeyError(f"Contract does not define column '{key}'") from exc

    def required_columns(self, keys: list[str]) -> list[str]:
        return [self.column(key) for key in keys]
