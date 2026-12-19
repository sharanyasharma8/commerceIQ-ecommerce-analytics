import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.run_staging_benchmark import ParityError, run_staging_benchmark


class FakeConfig:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


class FakeJob:
    def __init__(self, job_id, rows=None, total_bytes_processed=1000, dry_run=False):
        self.job_id = job_id
        self.rows = rows or []
        self.total_bytes_processed = total_bytes_processed
        self.total_bytes_billed = None if dry_run else 1024
        self.total_slot_ms = None if dry_run else 200
        self.cache_hit = None if dry_run else False
        self.state = "DONE"
        self.start_time = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
        self.end_time = self.start_time + timedelta(milliseconds=250)

    def result(self):
        return self.rows


class FakeBigQueryClient:
    def __init__(self, parity=None, estimate=1000):
        self.parity = parity or {
            "baseline_row_count": 10,
            "optimized_row_count": 10,
            "optimized_only_rows": 0,
            "baseline_only_rows": 0,
            "mismatched_rows": 0,
        }
        self.estimate = estimate
        self.calls = []

    def get_dataset(self, dataset_id):
        return SimpleNamespace(location="US")

    def get_table(self, table_id):
        if table_id.endswith(".ga4_events_gcs"):
            return type("ExternalTable", (), {"external_data_configuration": object()})()
        if table_id.endswith(".ga4_events_source"):
            return type(
                "SourceView",
                (),
                {"view_query": "SELECT * FROM `commerceiq-ecommerce-analytics.commerceiq_raw.ga4_events_gcs`"},
            )()
        raise KeyError(table_id)

    def query(self, query, location, job_config):
        phase = job_config.labels["phase"]
        self.calls.append(
            {
                "phase": phase,
                "query": query,
                "location": location,
                "config": job_config,
            }
        )
        if job_config.dry_run:
            return FakeJob(
                f"dry-{phase}-{len(self.calls)}",
                total_bytes_processed=self.estimate,
                dry_run=True,
            )
        rows = [self.parity] if phase == "parity" else []
        return FakeJob(f"job-{phase}-{len(self.calls)}", rows=rows)


def run_fake(client, output_dir, maximum_bytes_billed=5000):
    return run_staging_benchmark(
        client=client,
        project="commerceiq-ecommerce-analytics",
        location="US",
        source_mode="public",
        output_dir=output_dir,
        sql_root="sql",
        read_start_date="2021-01-01",
        read_end_date="2021-01-31",
        maximum_bytes_billed=maximum_bytes_billed,
        query_job_config_factory=FakeConfig,
    )


def test_benchmark_runs_parity_gate_then_identical_uncached_filtered_reads(tmp_path):
    client = FakeBigQueryClient()
    report = run_fake(client, tmp_path)

    assert report["parity_passed"] is True
    assert report["filtered_reads"] == "completed"
    assert [call["phase"] for call in client.calls if not call["config"].dry_run] == [
        "commerceiq_raw_setup",
        "commerceiq_staging_setup",
        "public_source_view",
        "baseline_build",
        "optimized_build",
        "parity",
        "baseline_filtered_read",
        "optimized_filtered_read",
    ]
    assert all(call["config"].use_query_cache is False for call in client.calls)
    assert all(call["location"] == "US" for call in client.calls)
    assert all(call["config"].maximum_bytes_billed == 5000 for call in client.calls)
    assert "commerceiq-ecommerce-analytics.commerceiq_staging.stg_events_baseline" in (
        report["jobs"][3].get("query_excerpt", "")
        if "query_excerpt" in report["jobs"][3]
        else next(
            call["query"]
            for call in client.calls
            if call["phase"] == "baseline_filtered_read" and not call["config"].dry_run
        )
    )
    assert (tmp_path / "staging_benchmark.json").is_file()
    assert (tmp_path / "staging_benchmark.md").is_file()
    saved = json.loads((tmp_path / "staging_benchmark.json").read_text())
    assert saved["parity_passed"] is True
    assert len(saved["jobs"]) == 8
    assert saved["source_view_definition"] == "public GA4 wildcard source"


def test_benchmark_stops_filtered_reads_when_parity_fails(tmp_path):
    client = FakeBigQueryClient(
        parity={
            "baseline_row_count": 10,
            "optimized_row_count": 9,
            "optimized_only_rows": 0,
            "baseline_only_rows": 1,
            "mismatched_rows": 0,
        }
    )
    with pytest.raises(ParityError, match="parity failed"):
        run_fake(client, tmp_path)

    saved = json.loads((tmp_path / "staging_benchmark.json").read_text())
    assert saved["parity_passed"] is False
    assert saved["filtered_reads"] == "skipped_due_to_parity_failure"
    actual_phases = [call["phase"] for call in client.calls if not call["config"].dry_run]
    assert actual_phases == [
        "commerceiq_raw_setup",
        "commerceiq_staging_setup",
        "public_source_view",
        "baseline_build",
        "optimized_build",
        "parity",
    ]


def test_benchmark_cost_preflight_stops_before_build_when_estimate_exceeds_cap(tmp_path):
    client = FakeBigQueryClient(estimate=20_000)
    with pytest.raises(RuntimeError, match="exceeds the configured maximum"):
        run_fake(client, tmp_path, maximum_bytes_billed=10_000)

    benchmark_phases = {
        "baseline_build",
        "optimized_build",
        "parity",
        "baseline_filtered_read",
        "optimized_filtered_read",
    }
    assert not [
        call
        for call in client.calls
        if not call["config"].dry_run and call["phase"] in benchmark_phases
    ]


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2021-02-01", "2021-01-31"),
        ("not-a-date", "2021-01-31"),
    ],
)
def test_benchmark_rejects_invalid_read_windows(tmp_path, start, end):
    client = FakeBigQueryClient()
    with pytest.raises(ValueError):
        run_staging_benchmark(
            client=client,
            project="commerceiq-ecommerce-analytics",
            location="US",
            source_mode="public",
            output_dir=tmp_path,
            sql_root="sql",
            read_start_date=start,
            read_end_date=end,
            maximum_bytes_billed=5000,
            query_job_config_factory=FakeConfig,
        )


def test_gcs_source_mode_requires_the_view_to_reference_the_verified_external_table(tmp_path):
    client = FakeBigQueryClient()
    report = run_staging_benchmark(
        client=client,
        project="commerceiq-ecommerce-analytics",
        location="US",
        source_mode="gcs_snapshot",
        output_dir=tmp_path,
        sql_root="sql",
        read_start_date="2021-01-01",
        read_end_date="2021-01-31",
        maximum_bytes_billed=5000,
        query_job_config_factory=FakeConfig,
    )
    assert report["source_view_definition"].endswith(".ga4_events_gcs")
    assert any(call["phase"] == "baseline_build" for call in client.calls)
    assert not any(call["phase"] == "public_source_view" for call in client.calls)


def test_gcs_source_mode_rejects_a_public_source_view(tmp_path):
    class PublicSourceClient(FakeBigQueryClient):
        def get_table(self, table_id):
            if table_id.endswith(".ga4_events_gcs"):
                return type("ExternalTable", (), {"external_data_configuration": object()})()
            if table_id.endswith(".ga4_events_source"):
                return type("SourceView", (), {"view_query": "SELECT * FROM public_source"})()
            raise KeyError(table_id)

    client = PublicSourceClient()
    with pytest.raises(RuntimeError, match="does not reference ga4_events_gcs"):
        run_staging_benchmark(
            client=client,
            project="commerceiq-ecommerce-analytics",
            location="US",
            source_mode="gcs_snapshot",
            output_dir=tmp_path,
            sql_root="sql",
            read_start_date="2021-01-01",
            read_end_date="2021-01-31",
            maximum_bytes_billed=5000,
            query_job_config_factory=FakeConfig,
        )
