"""Configurable adapter between SQL analytical outputs and Python analyses.

The field names in the example contract are adapter defaults only. Replace the
mappings with Account 1's published SQL output names before analysing production
outputs. KPI values are read from SQL; this module does not define their formulas.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MetricContract:
    """Logical view and field mappings for curated SQL analytical outputs."""

    views: dict[str, str]
    columns: dict[str, str]

    @classmethod
    def from_file(cls, path: str | Path) -> "MetricContract":
        contract_path = Path(path)
        if not contract_path.is_file():
            raise FileNotFoundError(f"Metric contract not found: {contract_path}")
        payload: dict[str, Any] = json.loads(contract_path.read_text(encoding="utf-8"))
        views = payload.get("views", {})
        columns = payload.get("columns", {})
        if not isinstance(views, dict) or not isinstance(columns, dict):
            raise ValueError("Contract must contain object-valued 'views' and 'columns'")
        return cls(
            views={str(key): str(value) for key, value in views.items()},
            columns={str(key): str(value) for key, value in columns.items()},
        )

    def view(self, key: str) -> str:
        try:
            return self.views[key]
        except KeyError as exc:
            raise KeyError(f"Contract does not define view '{key}'") from exc

    def column(self, key: str) -> str:
        try:
            return self.columns[key]
        except KeyError as exc:
            raise KeyError(f"Contract does not define column '{key}'") from exc

    def required_columns(self, keys: list[str]) -> list[str]:
        return [self.column(key) for key in keys]
