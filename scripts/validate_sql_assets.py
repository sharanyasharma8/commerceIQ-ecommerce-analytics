#!/usr/bin/env python3
"""Validate the checked-in SQL build, profiler, test batch and consumer contract.

This is a static repository check. It does not connect to BigQuery or execute SQL.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TICK = chr(96)

MODEL_FILES = [
    "sql/10_staging/stg_events.sql",
    "sql/10_staging/stg_item_events.sql",
    "sql/20_intermediate/int_sessions.sql",
    "sql/20_intermediate/int_transactions.sql",
    "sql/20_intermediate/int_transaction_items.sql",
    "sql/20_intermediate/int_customer_purchases.sql",
    "sql/20_intermediate/dim_products.sql",
    "sql/30_marts/mart_daily_kpis.sql",
    "sql/30_marts/mart_funnel_performance.sql",
    "sql/30_marts/mart_product_performance.sql",
    "sql/30_marts/mart_customer_cohorts.sql",
    "sql/30_marts/mart_customer_rfm.sql",
    "sql/30_marts/mart_device_performance.sql",
    "sql/20_intermediate/int_session_funnel_segments.sql",
    "sql/30_marts/mart_funnel_segment_performance.sql",
]

PROFILE_FILES = [
    "sql/00_profiling/00_schema_inventory.sql",
    "sql/00_profiling/01_event_inventory.sql",
    "sql/00_profiling/02_identifier_coverage.sql",
    "sql/00_profiling/03_nested_parameter_item_coverage.sql",
    "sql/00_profiling/04_source_duplicate_rows.sql",
    "sql/00_profiling/05_funnel_segment_source_coverage.sql",
]

TEST_NAMES = [
    "duplicate_transaction_ids",
    "missing_identifiers",
    "invalid_product_identifiers",
    "purchase_revenue_reconciliation",
    "event_item_multiplication",
    "funnel_event_coverage",
    "invalid_cohort_calculations",
    "financial_value_checks",
    "mart_grain_checks",
    "mart_schema_contract",
    "session_key_coverage",
    "funnel_event_sequence_diagnostics",
    "product_catalog_consistency",
    "transaction_identifier_coverage",
    "customer_rfm_cohort_quality",
    "event_date_validity",
    "item_grain_integrity",
    "item_vs_order_revenue_diagnostic",
    "required_source_field_schema",
    "duplicate_event_parameter_keys",
    "funnel_segment_schema_contract",
    "funnel_segment_grain",
    "funnel_segment_category_nulls",
    "funnel_segment_metric_checks",
    "funnel_segment_reconciliation",
]
VALIDATION_FILES = [
    "sql/95_fixtures/fixture_event_item_grain.sql",
    *[
        f"sql/90_tests/{number:02d}_{name}.sql"
        for number, name in enumerate(TEST_NAMES, start=1)
    ],
]

errors: list[str] = []
checks = 0


def check(condition: bool, message: str) -> None:
    global checks
    checks += 1
    if not condition:
        errors.append(message)


def read_text(relative_path: str) -> str:
    path = ROOT / relative_path
    check(path.is_file(), f"Missing required file: {relative_path}")
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def wrapper_paths(content: str) -> list[str]:
    return re.findall(
        r"^--\s+(sql/[^\s]+\.sql)\s*$",
        content,
        flags=re.MULTILINE,
    )


def validate_build() -> None:
    build = read_text("sql/99_build_all.sql")
    read_text("sql/00_setup.sql")

    check(
        wrapper_paths(build) == MODEL_FILES,
        "Build wrapper must include all 15 model files once and in dependency order.",
    )

    targets = re.findall(
        r"CREATE\s+OR\s+REPLACE\s+TABLE\s+"
        + re.escape(TICK)
        + r"([^"
        + re.escape(TICK)
        + r"]+)"
        + re.escape(TICK),
        build,
        flags=re.IGNORECASE,
    )
    expected_targets = [
        f"commerceiq-ecommerce-analytics.{dataset}.{Path(file).stem}"
        for file in MODEL_FILES
        for dataset in [
            "commerceiq_staging"
            if file.startswith("sql/10_staging/")
            else "commerceiq_intermediate"
            if file.startswith("sql/20_intermediate/")
            else "commerceiq_marts"
        ]
    ]
    check(len(targets) == 15, f"Expected 15 table builds, found {len(targets)}.")
    check(
        targets == expected_targets,
        "Build targets do not match the 15 modular model names and destination datasets.",
    )

    schemas = re.findall(
        r"CREATE\s+SCHEMA\s+IF\s+NOT\s+EXISTS\s+"
        + re.escape(TICK)
        + r"([^"
        + re.escape(TICK)
        + r"]+)"
        + re.escape(TICK),
        build,
        flags=re.IGNORECASE,
    )
    expected_schemas = [
        "commerceiq-ecommerce-analytics.commerceiq_raw",
        "commerceiq-ecommerce-analytics.commerceiq_staging",
        "commerceiq-ecommerce-analytics.commerceiq_intermediate",
        "commerceiq-ecommerce-analytics.commerceiq_marts",
    ]
    check(
        schemas == expected_schemas,
        "Build wrapper must create the four configured US datasets in order.",
    )

    for file in MODEL_FILES:
        module = read_text(file)
        check(
            Path(file).stem in build,
            f"Build wrapper is missing model name {Path(file).stem}.",
        )
        check(
            bool(re.search(r"CREATE\s+OR\s+REPLACE\s+TABLE", module, re.IGNORECASE)),
            f"Modular model has no CREATE OR REPLACE TABLE statement: {file}.",
        )


def validate_profiler() -> None:
    profiler = read_text("sql/97_profile_all.sql")
    paths = wrapper_paths(profiler)
    check(
        paths == PROFILE_FILES,
        "Profiler wrapper must include the six source profiling files exactly once and in order.",
    )

    for file in PROFILE_FILES:
        module = read_text(file)
        check(Path(file).name in profiler, f"Profiler wrapper is missing {Path(file).name}.")
        check(module.strip() in profiler, f"Profiler wrapper body differs from {file}.")
        if "events_*" in module:
            check(
                "_TABLE_SUFFIX BETWEEN '20201101' AND '20210131'" in module,
                f"Source profiling query has lost its fixed date-window predicate: {file}.",
            )


def validate_data_quality_batch() -> None:
    validation = read_text("sql/98_validate_all.sql")
    paths = wrapper_paths(validation)
    check(
        paths == VALIDATION_FILES,
        "Validation wrapper must include the fixture and 25 standalone checks exactly once and in order.",
    )

    markers = re.findall(
        r"^--\s+sql/90_tests/(\d{2})_[^\s]+\.sql\s*$",
        validation,
        re.MULTILINE,
    )
    check(
        markers == [f"{number:02d}" for number in range(1, 26)],
        "Validation batch must contain each numbered check from 01 through 25 once.",
    )

    for file in VALIDATION_FILES:
        module = read_text(file)
        check(Path(file).name in validation, f"Validation batch is missing {Path(file).name}.")
        embedded = module.replace("YOUR_GCP_PROJECT", "commerceiq-ecommerce-analytics")
        check(embedded.strip() in validation, f"Validation batch body differs from {file}.")


def validate_duplicate_transaction_severity() -> None:
    standalone = read_text("sql/90_tests/01_duplicate_transaction_ids.sql")
    validation = read_text("sql/98_validate_all.sql")
    marker = "-- sql/90_tests/01_duplicate_transaction_ids.sql"
    start = validation.find(marker)
    next_marker = validation.find("\n-- sql/90_tests/02_", start + len(marker))
    embedded = validation[start:next_marker] if start >= 0 and next_marker >= 0 else ""

    check(
        "'WARN' AS status" in standalone and "'FAIL' AS status" not in standalone,
        "Duplicate transaction identifiers must be reported as WARN, not FAIL.",
    )
    check(
        "'WARN' AS status" in embedded and "'FAIL' AS status" not in embedded,
        "The combined validation batch must preserve the duplicate transaction WARN status.",
    )


def validate_contract() -> None:
    contract = read_text("docs/data_contract.md")
    sections = list(
        re.finditer(
            r"^##\s+([1-6])\.\s+(mart_[a-z0-9_]+)\s*$",
            contract,
            flags=re.MULTILINE,
        )
    )
    expected_marts = [
        "mart_daily_kpis",
        "mart_funnel_performance",
        "mart_product_performance",
        "mart_customer_cohorts",
        "mart_customer_rfm",
        "mart_device_performance",
    ]
    check(
        [match.group(2) for match in sections] == expected_marts,
        "The data contract must define the six marts in the published order.",
    )

    total_columns = 0
    for index, match in enumerate(sections):
        if index + 1 < len(sections):
            section_end = sections[index + 1].start()
        else:
            extension_start = contract.find("## Extension 1. mart_funnel_segment_performance", match.start())
            section_end = extension_start if extension_start >= 0 else len(contract)
        section = contract[match.start():section_end]
        columns = re.findall(
            r"^\|\s*([a-z][a-z0-9_]*)\s*\|\s*([A-Z0-9]+)\s*\|",
            section,
            flags=re.MULTILINE,
        )
        names = [name for name, _ in columns]
        check(bool(columns), f"No typed columns found for {match.group(2)}.")
        check(
            len(names) == len(set(names)),
            f"Duplicate column names found in {match.group(2)}.",
        )
        total_columns += len(columns)

    check(
        total_columns == 66,
        f"Expected 66 contract columns across the six marts, found {total_columns}.",
    )



def validate_focused_build() -> None:
    focus = read_text("sql/99_build_funnel_segment_performance.sql")
    focus_targets = re.findall(
        r"CREATE\s+OR\s+REPLACE\s+TABLE\s+"
        + re.escape(TICK)
        + r"([^"
        + re.escape(TICK)
        + r"]+)"
        + re.escape(TICK),
        focus,
        flags=re.IGNORECASE,
    )
    expected_focus_targets = [
        "commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments",
        "commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance",
    ]
    check(
        focus_targets == expected_focus_targets,
        "Focused build must create only the session-category bridge and additive segment mart.",
    )
    for file in [
        "sql/20_intermediate/int_session_funnel_segments.sql",
        "sql/30_marts/mart_funnel_segment_performance.sql",
    ]:
        module = read_text(file).replace("YOUR_GCP_PROJECT", "commerceiq-ecommerce-analytics")
        check(
            module.strip() in focus,
            f"Focused build body does not match the modular definition: {file}.",
        )


def validate_extension_contract() -> None:
    contract = read_text("docs/data_contract.md")
    marker = "## Extension 1. mart_funnel_segment_performance (version 1.1)"
    start = contract.find(marker)
    end = contract.find("## Contract change control", start + len(marker))
    section = contract[start:end] if start >= 0 and end >= 0 else ""
    columns = re.findall(
        r"^\|\s*([a-z][a-z0-9_]*)\s*\|\s*([A-Z0-9]+)\s*\|",
        section,
        flags=re.MULTILINE,
    )
    expected_columns = [
        ("event_date", "DATE"),
        ("product_category", "STRING"),
        ("device_category", "STRING"),
        ("first_user_source", "STRING"),
        ("first_user_medium", "STRING"),
        ("sessions", "INT64"),
        ("product_view_sessions", "INT64"),
        ("add_to_cart_sessions", "INT64"),
        ("checkout_sessions", "INT64"),
        ("purchase_sessions", "INT64"),
        ("view_to_cart_rate", "NUMERIC"),
        ("cart_to_checkout_rate", "NUMERIC"),
        ("checkout_to_purchase_rate", "NUMERIC"),
        ("session_purchase_conversion_rate", "NUMERIC"),
    ]
    check(bool(section), "The version 1.1 funnel segment extension contract is missing.")
    check(
        columns == expected_columns,
        "The version 1.1 funnel segment extension must contain its exact 14 documented columns and types.",
    )




def validate_source_and_performance_layer() -> None:
    setup = read_text("sql/00_setup.sql")
    staging = read_text("sql/10_staging/stg_events.sql")
    build = read_text("sql/99_build_all.sql")
    landing = read_text("src/commerceiq/data_access/gcs_landing.py")
    landing_test = read_text("tests/python/test_gcs_landing.py")
    performance = read_text("sql/96_performance/01_staging_job_metrics.sql")
    baseline = read_text("sql/96_performance/00_baseline_stg_events.sql")
    parity = read_text("sql/96_performance/02_staging_parity.sql")
    benchmark = read_text("scripts/run_staging_benchmark.py")
    benchmark_test = read_text("tests/python/test_staging_benchmark.py")
    runtime_workflow = read_text(".github/workflows/bigquery-runtime-acceptance.yml")
    runtime_guide = read_text("docs/cloud_runtime_acceptance.md")

    source_view = "commerceiq_raw.ga4_events_source"
    check(source_view in setup, "Setup must define the configurable raw-source view.")
    check(source_view in staging, "Event staging must read through the configurable raw-source view.")
    check(source_view in build, "Combined build must preserve the configurable raw-source view.")
    check("CREATE VIEW IF NOT EXISTS" in build, "Combined build must not overwrite an existing GCS-backed source view.")
    check(
        "PARTITION BY event_date" in staging
        and "CLUSTER BY event_name, user_pseudo_id, ga_session_id" in staging,
        "Event staging must be date-partitioned and clustered for common filters.",
    )
    check(
        "GROUP BY source_table_suffix, event_fingerprint" in staging
        and "GENERATE_ARRAY(1, duplicate_count)" in staging,
        "Event deduplication must group on the compact fingerprint and preserve duplicate rows.",
    )
    check(
        staging.replace("YOUR_GCP_PROJECT", "commerceiq-ecommerce-analytics").strip()
        in build,
        "Combined build event-staging body must match the modular model.",
    )
    check(
        "EXPORT DATA OPTIONS" in landing
        and "PARQUET" in landing
        and "ExternalConfig" in landing
        and "manifest.json" in landing
        and "source_table_suffix" in landing,
        "GCS landing must export Parquet, create an external table and preserve source lineage.",
    )
    check(
        "build_export_sql" in landing_test and "build_landing_paths" in landing_test,
        "GCS landing must have deterministic unit tests for URI and export-query construction.",
    )
    check(
        "INFORMATION_SCHEMA.JOBS_BY_PROJECT" in performance
        and "total_bytes_processed" in performance
        and "total_slot_ms" in performance
        and "query_excerpt" in performance
        and "destination_table.table_id" in performance,
        "SQL performance evidence query must expose BigQuery job-cost, slot and query identity metrics.",
    )
    check(
        "stg_events_baseline" in baseline
        and "ROW_NUMBER()" in baseline
        and "UNNEST(source_record.event_params)" in baseline,
        "Performance baseline must preserve the original row-number and nested-parameter implementation.",
    )
    check(
        "FULL OUTER JOIN optimized" in parity
        and "ON baseline.event_id = optimized.event_id" in parity
        and "mismatched_rows" in parity
        and "TO_JSON_STRING(source_row)" in parity,
        "Performance parity query must compare all source columns by event ID.",
    )
    check(
        "dry_run=True" in benchmark
        and "maximum_bytes_billed" in benchmark
        and "use_query_cache=False" in benchmark
        and "baseline_row_count" in benchmark
        and "mismatched_rows" in benchmark
        and "skipped_due_to_parity_failure" in benchmark,
        "Executable benchmark must preflight bytes, disable cache and fail closed on parity.",
    )
    check(
        "CREATE OR REPLACE VIEW" in benchmark
        and "ga4_events_gcs" in benchmark
        and "source_mode == \"public\"" in benchmark,
        "Benchmark must enforce the selected public or verified GCS source mode.",
    )
    check(
        "test_benchmark_stops_filtered_reads_when_parity_fails" in benchmark_test
        and "test_benchmark_cost_preflight_stops_before_build" in benchmark_test
        and "test_gcs_source_mode_rejects_a_public_source_view" in benchmark_test,
        "Runtime benchmark must test parity gating, cost preflight and GCS source selection.",
    )
    check(
        "workflow_dispatch" in runtime_workflow
        and "google-github-actions/auth@v3" in runtime_workflow
        and "id-token: write" in runtime_workflow
        and "maximum-bytes-billed" in runtime_workflow
        and "actions/upload-artifact@v4" in runtime_workflow,
        "Manual runtime workflow must use keyless OIDC auth, a bytes cap and upload evidence.",
    )
    check(
        "actions/checkout@v4" in runtime_workflow
        and runtime_workflow.index("actions/checkout@v4")
        < runtime_workflow.index("google-github-actions/auth@v3")
        and "commerceiq-ecommerce-analytics" in runtime_workflow,
        "Runtime workflow must check out the project before authentication and use its configured project.",
    )
    check(
        "Workload Identity Federation" in runtime_guide
        and "CLOUD_IDENTITY_PROVIDER" in runtime_guide
        and "CLOUD_SERVICE_ACCOUNT" in runtime_guide
        and "attribute.repository_id" in runtime_guide
        and "Power BI steps that remain local" not in runtime_guide
        and "Dashboard refresh" in runtime_guide,
        "Runtime guide must document keyless cloud setup and local dashboard steps.",
    )
    check(
        "maximum_bytes_billed" in landing
        and "QueryJobConfig" in landing
        and "--maximum-bytes-billed" in landing,
        "GCS export and verification jobs must support a BigQuery bytes-billed cap.",
    )


def main() -> int:
    validate_build()
    validate_profiler()
    validate_data_quality_batch()
    validate_duplicate_transaction_severity()
    validate_contract()
    validate_focused_build()
    validate_extension_contract()
    validate_source_and_performance_layer()

    if errors:
        print(f"FAIL: {len(errors)} issue(s) across {checks} SQL source checks.")
        for error in errors:
            print(f"- {error}")
        return 1

    print(
        f"PASS: {checks} SQL source checks; 15 model builds, "
        "6 profilers, 25 data-quality tests, 66 v1.0 contract columns "
        "and 14 v1.1 extension columns."
    )
    print("Static repository validation only. No BigQuery query was executed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
