#!/usr/bin/env python3
"""Run a cache-disabled BigQuery staging parity and performance comparison."""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable


class ParityError(RuntimeError):
    """Raised when original and optimized staging outputs are not identical."""


def _read_sql(sql_root: Path, relative_path: str, project: str) -> str:
    path = sql_root / relative_path
    if not path.is_file():
        raise FileNotFoundError(f"Required benchmark SQL file is missing: {path}")
    query = path.read_text(encoding="utf-8").replace("YOUR_GCP_PROJECT", project)
    if "YOUR_GCP_PROJECT" in query:
        raise ValueError(f"Project placeholder was not replaced in {relative_path}")
    return query


def _benchmark_staging_sql(optimized_sql: str, project: str) -> str:
    """Require the candidate SQL to target its benchmark-only table directly."""
    canonical_target = f"`{project}.commerceiq_staging.stg_events`"
    benchmark_target = f"`{project}.commerceiq_staging.stg_events_optimized_benchmark`"
    if canonical_target in optimized_sql:
        raise ValueError("Optimized candidate must not target the canonical staging table.")
    if benchmark_target not in optimized_sql:
        raise ValueError("Optimized candidate does not target the benchmark table.")
    return optimized_sql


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
    elapsed_ms = None
    if start is not None and end is not None:
        elapsed_ms = max(0, int((end - start).total_seconds() * 1000))
    return {
        "phase": phase,
        "job_id": getattr(job, "job_id", None),
        "state": getattr(job, "state", None),
        "cache_hit": getattr(job, "cache_hit", None),
        "total_bytes_processed": getattr(job, "total_bytes_processed", None),
        "total_bytes_billed": getattr(job, "total_bytes_billed", None),
        "total_slot_ms": getattr(job, "total_slot_ms", None),
        "execution_ms": elapsed_ms,
        "started": start.isoformat() if start is not None else None,
        "ended": end.isoformat() if end is not None else None,
    }


def _run_query(
    client: Any,
    query: str,
    *,
    location: str,
    phase: str,
    query_job_config_factory: Callable[..., Any],
    maximum_bytes_billed: int,
    dry_run: bool = False,
) -> tuple[Any, list[Any]]:
    config = query_job_config_factory(
        dry_run=dry_run,
        use_query_cache=False,
        maximum_bytes_billed=maximum_bytes_billed,
        labels={"commerceiq": "sql_benchmark", "phase": phase},
    )
    job = client.query(query, location=location, job_config=config)
    if dry_run:
        return job, []
    return job, list(job.result())


def _filtered_read_sql(project: str, table: str, start_date: str, end_date: str) -> str:
    return f"""SELECT
  event_date,
  event_name,
  user_pseudo_id,
  ga_session_id,
  COUNT(*) AS event_rows
FROM `{project}.commerceiq_staging.{table}`
WHERE event_date BETWEEN DATE '{start_date}' AND DATE '{end_date}'
  AND event_name IN ('purchase', 'add_to_cart')
  AND user_pseudo_id IS NOT NULL
GROUP BY event_date, event_name, user_pseudo_id, ga_session_id"""


def _parity_values(rows: list[Any]) -> dict[str, int]:
    if not rows:
        raise RuntimeError("Parity query returned no result row")
    row = rows[0]
    fields = (
        "baseline_row_count",
        "optimized_row_count",
        "optimized_only_rows",
        "baseline_only_rows",
        "mismatched_rows",
    )
    return {field: int(row[field] or 0) for field in fields}


def _parity_passed(values: dict[str, int]) -> bool:
    return (
        values["baseline_row_count"] == values["optimized_row_count"]
        and values["optimized_only_rows"] == 0
        and values["baseline_only_rows"] == 0
        and values["mismatched_rows"] == 0
    )


def _markdown_report(report: dict[str, Any]) -> str:
    lines = [
        "# CommerceIQ BigQuery staging benchmark",
        "",
        f"- Run date (UTC): {report['run_date_utc']}",
        f"- Project: {report['project']}",
        f"- Location: {report['location']}",
        "- Source: public GA4 ecommerce sample",
        f"- Source window: {report['source_window']}",
        f"- Filtered-read window: {report['read_window']}",
        "",
        "## Correctness gate",
        "",
    ]
    parity = report.get("parity")
    if parity is None:
        lines.append("Parity result unavailable; the benchmark did not reach the parity query.")
    else:
        for key, value in parity.items():
            lines.append(f"- {key}: **{value:,}**")
        lines.append(f"- Result: **{'PASS' if report['parity_passed'] else 'FAIL'}**")
    lines.extend(
        [
            "",
            "## Query job metrics",
            "",
            "| Phase | Job ID | Cache hit | Bytes processed | Bytes billed | Slot ms | Duration ms |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for item in report["jobs"]:
        lines.append(
            "| {phase} | {job} | {cache} | {processed} | {billed} | {slots} | {duration} |".format(
                phase=item.get("phase", ""),
                job=item.get("job_id") or "n/a",
                cache=item.get("cache_hit"),
                processed=item.get("total_bytes_processed"),
                billed=item.get("total_bytes_billed"),
                slots=item.get("total_slot_ms"),
                duration=item.get("execution_ms"),
            )
        )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "All submitted jobs disable query caching. Compare full-table build metrics "
            "separately from the identical filtered-read metrics. The optimized layout "
            "is not assumed to be faster; use the recorded values.",
            "",
            "The benchmark is accepted only when row counts match and both anti-join "
            "counts and the full-row mismatch count are zero.",
            "",
        ]
    )
    if report.get("failure"):
        lines.extend(["## Failure", "", report["failure"], ""])
    return "\n".join(lines)


def _write_report(output: Path, report: dict[str, Any]) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "staging_benchmark.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    (output / "staging_benchmark.md").write_text(
        _markdown_report(report), encoding="utf-8"
    )


def run_staging_benchmark(
    *,
    client: Any,
    project: str,
    location: str,
    output_dir: str | Path,
    sql_root: str | Path,
    read_start_date: str,
    read_end_date: str,
    maximum_bytes_billed: int,
    query_job_config_factory: Callable[..., Any],
) -> dict[str, Any]:
    """Build both tables, enforce full parity, then compare an uncached read."""
    _validate_project(project)
    start = _validate_date(read_start_date, "read_start_date")
    end = _validate_date(read_end_date, "read_end_date")
    if start > end:
        raise ValueError("read_start_date must be on or before read_end_date")
    if maximum_bytes_billed <= 0:
        raise ValueError("maximum_bytes_billed must be a positive integer")

    root = Path(sql_root)
    baseline_sql = _read_sql(root, "96_performance/00_baseline_stg_events.sql", project)
    optimized_sql = _read_sql(root, "96_performance/03_optimized_stg_events_candidate.sql", project)
    # Benchmark against a sibling table; never replace the canonical staging table.
    optimized_sql = _benchmark_staging_sql(optimized_sql, project)
    parity_sql = _read_sql(root, "96_performance/02_staging_parity.sql", project)
    baseline_read = _filtered_read_sql(
        project, "stg_events_baseline", start.isoformat(), end.isoformat()
    )
    optimized_read = _filtered_read_sql(
        project, "stg_events_optimized_benchmark", start.isoformat(), end.isoformat()
    )

    output = Path(output_dir)
    report: dict[str, Any] = {
        "project": project,
        "location": location,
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

    try:
        for phase, query in (
            ("baseline_build", baseline_sql),
            ("optimized_build", optimized_sql),
        ):
            job, _ = _run_query(
                client, query, location=location, phase=phase,
                query_job_config_factory=query_job_config_factory,
                maximum_bytes_billed=maximum_bytes_billed, dry_run=True,
            )
            estimate = getattr(job, "total_bytes_processed", None)
            report["preflight"].append(
                {"phase": phase, "estimated_bytes_processed": estimate}
            )
            if estimate is not None and estimate > maximum_bytes_billed:
                raise RuntimeError(
                    f"{phase} dry-run estimate ({estimate:,}) exceeds the configured "
                    f"bytes-billed limit ({maximum_bytes_billed:,}); no build query was run."
                )

        for phase, query in (
            ("baseline_build", baseline_sql),
            ("optimized_build", optimized_sql),
        ):
            job, _ = _run_query(
                client, query, location=location, phase=phase,
                query_job_config_factory=query_job_config_factory,
                maximum_bytes_billed=maximum_bytes_billed,
            )
            report["jobs"].append(_job_metrics(job, phase))
            _write_report(output, report)

        parity_job, parity_rows = _run_query(
            client, parity_sql, location=location, phase="parity",
            query_job_config_factory=query_job_config_factory,
            maximum_bytes_billed=maximum_bytes_billed,
        )
        report["jobs"].append(_job_metrics(parity_job, "parity"))
        report["parity"] = _parity_values(parity_rows)
        report["parity_passed"] = _parity_passed(report["parity"])
        _write_report(output, report)
        if not report["parity_passed"]:
            report["filtered_reads"] = "skipped_due_to_parity_failure"
            raise ParityError("Full-row staging parity failed; filtered reads were not run.")

        for phase, query in (
            ("baseline_filtered_read", baseline_read),
            ("optimized_filtered_read", optimized_read),
        ):
            preflight_job, _ = _run_query(
                client, query, location=location, phase=phase,
                query_job_config_factory=query_job_config_factory,
                maximum_bytes_billed=maximum_bytes_billed, dry_run=True,
            )
            estimate = getattr(preflight_job, "total_bytes_processed", None)
            if estimate is not None and estimate > maximum_bytes_billed:
                raise RuntimeError(
                    f"{phase} dry-run estimate ({estimate:,}) exceeds the configured "
                    f"bytes-billed limit ({maximum_bytes_billed:,}); read was not run."
                )
            job, _ = _run_query(
                client, query, location=location, phase=phase,
                query_job_config_factory=query_job_config_factory,
                maximum_bytes_billed=maximum_bytes_billed,
            )
            report["jobs"].append(_job_metrics(job, phase))
            _write_report(output, report)
        report["filtered_reads"] = "completed"
        _write_report(output, report)
        return report
    except Exception as exc:
        report["failure"] = f"{type(exc).__name__}: {exc}"
        _write_report(output, report)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the baseline and optimized staging benchmark against public GA4."
    )
    parser.add_argument("--project", required=True, help="Google Cloud project ID.")
    parser.add_argument("--location", default="US")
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
            client=client, project=args.project, location=args.location,
            output_dir=args.output_dir, sql_root=args.sql_root,
            read_start_date=args.read_start_date, read_end_date=args.read_end_date,
            maximum_bytes_billed=args.maximum_bytes_billed,
            query_job_config_factory=bigquery.QueryJobConfig,
        )
    except Exception as exc:
        print(f"BigQuery staging benchmark failed: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
