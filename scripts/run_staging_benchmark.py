#!/usr/bin/env python3
"""Execute the BigQuery staging parity and performance benchmark."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Callable


class ParityError(RuntimeError):
    """Raised when baseline and optimized staging outputs do not match."""


def _read_sql(sql_root: Path, relative_path: str, project: str) -> str:
    path = sql_root / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"Required benchmark SQL file is missing: {path}")
    query = path.read_text(encoding="utf-8").replace("YOUR_GCP_PROJECT", project)
    if "YOUR_GCP_PROJECT" in query:
        raise ValueError(f"Project placeholder was not replaced in {relative_path}")
    return query


def _validate_project(project: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9-]{6,30}", project):
        raise ValueError("project must be a valid Google Cloud project ID")


def _validate_date(value: str, name: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{name} must use YYYY-MM-DD format") from exc


def _job_metrics(job: Any, phase: str) -> dict[str, Any]:
    start = getattr(job, "started", None) or getattr(job, "start_time", None)
    end = getattr(job, "ended", None) or getattr(job, "end_time", None)
    execution_ms = None
    if start is not None and end is not None:
        execution_ms = max(0, int((end - start).total_seconds() * 1000))
    return {
        "phase": phase,
        "job_id": getattr(job, "job_id", None),
        "state": getattr(job, "state", None),
        "cache_hit": getattr(job, "cache_hit", None),
        "total_bytes_processed": getattr(job, "total_bytes_processed", None),
        "total_bytes_billed": getattr(job, "total_bytes_billed", None),
        "total_slot_ms": getattr(job, "total_slot_ms", None),
        "execution_ms": execution_ms,
        "started": start.isoformat() if start is not None else None,
        "ended": end.isoformat() if end is not None else None,
    }


def _dry_run(
    client: Any,
    query: str,
    location: str,
    phase: str,
    query_job_config_factory: Callable[..., Any],
    maximum_bytes_billed: int | None,
) -> dict[str, Any]:
    config = query_job_config_factory(
        dry_run=True,
        use_query_cache=False,
        maximum_bytes_billed=maximum_bytes_billed,
        labels={"commerceiq": "sql_benchmark", "phase": phase},
    )
    job = client.query(query, location=location, job_config=config)
    estimated = getattr(job, "total_bytes_processed", None)
    result = {
        "phase": phase,
        "estimated_bytes_processed": estimated,
        "dry_run_job_id": getattr(job, "job_id", None),
    }
    if (
        maximum_bytes_billed is not None
        and estimated is not None
        and estimated > maximum_bytes_billed
    ):
        raise RuntimeError(
            f"{phase} dry-run estimate ({estimated:,} bytes) exceeds the configured "
            f"maximum ({maximum_bytes_billed:,} bytes). No benchmark query was run."
        )
    return result


def _execute(
    client: Any,
    query: str,
    location: str,
    phase: str,
    query_job_config_factory: Callable[..., Any],
    maximum_bytes_billed: int | None,
) -> tuple[Any, list[Any]]:
    config = query_job_config_factory(
        dry_run=False,
        use_query_cache=False,
        maximum_bytes_billed=maximum_bytes_billed,
        labels={"commerceiq": "sql_benchmark", "phase": phase},
    )
    job = client.query(query, location=location, job_config=config)
    rows = list(job.result())
    return job, rows


def _filtered_read_sql(project: str, table_suffix: str, start_date: str, end_date: str) -> str:
    table = f"{project}.commerceiq_staging.stg_events{table_suffix}"
    return f"""SELECT
  event_date,
  event_name,
  user_pseudo_id,
  ga_session_id,
  COUNT(*) AS event_rows
FROM `{table}`
WHERE event_date BETWEEN DATE '{start_date}' AND DATE '{end_date}'
  AND event_name IN ('purchase', 'add_to_cart')
  AND user_pseudo_id IS NOT NULL
GROUP BY event_date, event_name, user_pseudo_id, ga_session_id"""


def _parity_values(rows: list[Any]) -> dict[str, int]:
    if not rows:
        raise RuntimeError("Parity query returned no result row")
    row = rows[0]
    names = (
        "baseline_row_count",
        "optimized_row_count",
        "optimized_only_rows",
        "baseline_only_rows",
        "mismatched_rows",
    )
    values: dict[str, int] = {}
    for name in names:
        value = row[name] if isinstance(row, dict) else getattr(row, name)
        values[name] = int(value or 0)
    return values


def _write_report(output: Path, report: dict[str, Any]) -> None:
    (output / "staging_benchmark.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    (output / "staging_benchmark.md").write_text(
        _markdown_report(report), encoding="utf-8"
    )


def _markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# CommerceIQ BigQuery staging benchmark",
        "",
        f"- Run date (UTC): {report['run_date_utc']}",
        f"- Project: `{report['project']}`",
        f"- Location: {report['location']}",
        f"- Source mode: {report['source_mode']}",
        f"- Source window: {report['source_window']}",
        "",
        "## Correctness gate",
        "",
    ]
    parity = report.get("parity")
    if parity:
        for key, value in parity.items():
            lines.append(f"- {key}: **{value:,}**")
        lines.append(
            f"- Result: **{'PASS' if report['parity_passed'] else 'FAIL'}**"
        )
    else:
        lines.append("Parity result unavailable. The benchmark stopped before parity completed.")
    lines.extend(["", "## Query job metrics", ""])
    lines.append(
        "| Phase | Job ID | Cache hit | Bytes processed | Bytes billed | Slot ms | Duration ms |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for metric in report.get("jobs", []):
        lines.append(
            "| {phase} | {job} | {cache} | {processed} | {billed} | {slots} | {duration} |".format(
                phase=metric.get("phase", ""),
                job=metric.get("job_id") or "n/a",
                cache=metric.get("cache_hit"),
                processed=metric.get("total_bytes_processed"),
                billed=metric.get("total_bytes_billed"),
                slots=metric.get("total_slot_ms"),
                duration=metric.get("execution_ms"),
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "All query jobs disable query caching. Compare build metrics separately from the "
            "identical filtered-read metrics. The optimized layout is not assumed to be faster; "
            "use the recorded values.",
            "",
            "A BigQuery dry run against a Cloud Storage external source can understate bytes "
            "because external-source bytes may not be known before execution. Treat dry-run "
            "estimates as a preflight check, not a cost guarantee.",
            "",
            "The benchmark is not accepted unless the parity counters match exactly. If parity "
            "fails, filtered-read comparisons are skipped.",
            "",
        ]
    )
    return "\n".join(lines)


def run_staging_benchmark(
    *,
    client: Any,
    project: str,
    location: str,
    source_mode: str,
    output_dir: str | Path,
    sql_root: str | Path,
    read_start_date: str,
    read_end_date: str,
    maximum_bytes_billed: int | None,
    query_job_config_factory: Callable[..., Any],
) -> dict[str, Any]:
    """Build baseline and optimized tables, enforce parity, then compare filtered reads."""
    _validate_project(project)
    if source_mode not in {"public", "gcs_snapshot"}:
        raise ValueError("source_mode must be public or gcs_snapshot")
    start = _validate_date(read_start_date, "read_start_date")
    end = _validate_date(read_end_date, "read_end_date")
    if start > end:
        raise ValueError("read_start_date must be on or before read_end_date")
    if maximum_bytes_billed is not None and maximum_bytes_billed <= 0:
        raise ValueError("maximum_bytes_billed must be a positive integer")

    root = Path(sql_root)
    baseline_sql = _read_sql(root, "96_performance/00_baseline_stg_events.sql", project)
    optimized_sql = _read_sql(root, "10_staging/stg_events.sql", project)
    parity_sql = _read_sql(root, "96_performance/02_staging_parity.sql", project)
    baseline_read = _filtered_read_sql(project, "_baseline", start.isoformat(), end.isoformat())
    optimized_read = _filtered_read_sql(project, "", start.isoformat(), end.isoformat())

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone

    report: dict[str, Any] = {
        "project": project,
        "location": location,
        "source_mode": source_mode,
        "source_view": f"{project}.commerceiq_raw.ga4_events_source",
        "source_window": "2020-11-01 through 2021-01-31",
        "read_window": f"{start.isoformat()} through {end.isoformat()}",
        "maximum_bytes_billed_per_query": maximum_bytes_billed,
        "run_date_utc": datetime.now(timezone.utc).isoformat(),
        "preflight": [],
        "jobs": [],
        "parity": None,
        "parity_passed": False,
        "filtered_reads": "not_run",
    }

    _write_report(output, report)

    for dataset_name in ("commerceiq_raw", "commerceiq_staging"):
        dataset_id = f"{project}.{dataset_name}"
        dataset_setup_sql = (
            f"CREATE SCHEMA IF NOT EXISTS `{dataset_id}` "
            f"OPTIONS(location = '{location}')"
        )
        job, _ = _execute(
            client,
            dataset_setup_sql,
            location,
            f"{dataset_name}_setup",
            query_job_config_factory,
            maximum_bytes_billed,
        )
        report["jobs"].append(_job_metrics(job, f"{dataset_name}_setup"))
        dataset = client.get_dataset(dataset_id)
        actual_location = (getattr(dataset, "location", None) or "").upper()
        if actual_location != location.upper():
            raise RuntimeError(
                f"Dataset {dataset_id} is in {actual_location}, not {location.upper()}."
            )
        _write_report(output, report)

    if source_mode == "public":
        public_view_sql = f"""CREATE OR REPLACE VIEW `{project}.commerceiq_raw.ga4_events_source` AS
SELECT
  _TABLE_SUFFIX AS source_table_suffix,
  source_record AS source_record
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS source_record"""
        view_job, _ = _execute(
            client,
            public_view_sql,
            location,
            "public_source_view",
            query_job_config_factory,
            maximum_bytes_billed,
        )
        report["jobs"].append(_job_metrics(view_job, "public_source_view"))
        report["source_view_definition"] = "public GA4 wildcard source"
        _write_report(output, report)
    else:
        external_table_id = f"{project}.commerceiq_raw.ga4_events_gcs"
        source_view_id = f"{project}.commerceiq_raw.ga4_events_source"
        external_table = client.get_table(external_table_id)
        source_view = client.get_table(source_view_id)
        view_query = getattr(source_view, "view_query", None) or ""
        if not getattr(external_table, "external_data_configuration", None):
            raise RuntimeError("The GCS source table is not a BigQuery external table.")
        if "ga4_events_gcs" not in view_query:
            raise RuntimeError(
                "The raw-source view does not reference ga4_events_gcs. "
                "Run scripts/land_ga4_source_to_gcs.py before the GCS benchmark."
            )
        report["source_view_definition"] = external_table_id
        _write_report(output, report)

    for phase, query in (
        ("baseline_build", baseline_sql),
        ("optimized_build", optimized_sql),
    ):
        report["preflight"].append(
            _dry_run(
                client,
                query,
                location,
                phase,
                query_job_config_factory,
                maximum_bytes_billed,
            )
        )
        _write_report(output, report)

    for phase, query in (
        ("baseline_build", baseline_sql),
        ("optimized_build", optimized_sql),
    ):
        job, _ = _execute(
            client,
            query,
            location,
            phase,
            query_job_config_factory,
            maximum_bytes_billed,
        )
        report["jobs"].append(_job_metrics(job, phase))
        _write_report(output, report)

    parity_job, parity_rows = _execute(
        client,
        parity_sql,
        location,
        "parity",
        query_job_config_factory,
        maximum_bytes_billed,
    )
    report["jobs"].append(_job_metrics(parity_job, "parity"))
    report["parity"] = _parity_values(parity_rows)
    parity = report["parity"]
    report["parity_passed"] = (
        parity["baseline_row_count"] == parity["optimized_row_count"]
        and parity["optimized_only_rows"] == 0
        and parity["baseline_only_rows"] == 0
        and parity["mismatched_rows"] == 0
    )

    _write_report(output, report)

    if report["parity_passed"]:
        for phase, query in (
            ("baseline_filtered_read", baseline_read),
            ("optimized_filtered_read", optimized_read),
        ):
            _dry_run(
                client,
                query,
                location,
                phase,
                query_job_config_factory,
                maximum_bytes_billed,
            )
            job, _ = _execute(
                client,
                query,
                location,
                phase,
                query_job_config_factory,
                maximum_bytes_billed,
            )
            report["jobs"].append(_job_metrics(job, phase))
            _write_report(output, report)
        report["filtered_reads"] = "completed"
    else:
        report["filtered_reads"] = "skipped_due_to_parity_failure"

    _write_report(output, report)

    if not report["parity_passed"]:
        raise ParityError(
            f"Staging parity failed. Results were written to "
            f"{output / 'staging_benchmark.json'} and {output / 'staging_benchmark.md'}."
        )
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the baseline and optimised staging benchmark."
    )
    parser.add_argument("--project", required=True)
    parser.add_argument("--location", default="US")
    parser.add_argument("--source-mode", choices=("public", "gcs_snapshot"), default="public")
    parser.add_argument("--read-start-date", default="2021-01-01")
    parser.add_argument("--read-end-date", default="2021-01-31")
    parser.add_argument("--maximum-bytes-billed", type=int, default=100_000_000_000)
    parser.add_argument("--output-dir", default="artifacts/bigquery-runtime")
    parser.add_argument("--sql-root", default="sql")
    args = parser.parse_args(argv)

    try:
        from google.cloud import bigquery

        client = bigquery.Client(project=args.project)
        report = run_staging_benchmark(
            client=client,
            project=args.project,
            location=args.location,
            source_mode=args.source_mode,
            output_dir=args.output_dir,
            sql_root=args.sql_root,
            read_start_date=args.read_start_date,
            read_end_date=args.read_end_date,
            maximum_bytes_billed=args.maximum_bytes_billed,
            query_job_config_factory=bigquery.QueryJobConfig,
        )
    except ParityError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"BigQuery staging benchmark failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
