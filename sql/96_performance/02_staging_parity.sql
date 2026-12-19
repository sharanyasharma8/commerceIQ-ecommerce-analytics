-- Compare all staging columns, including nested item arrays, by deterministic event_id.
-- Run after both 00_baseline_stg_events.sql and the optimized stg_events.sql.
WITH baseline AS (
  SELECT event_id, TO_JSON_STRING(source_row) AS row_json
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events_baseline` AS source_row
),
optimized AS (
  SELECT event_id, TO_JSON_STRING(source_row) AS row_json
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events` AS source_row
)
SELECT
  (SELECT COUNT(*) FROM baseline) AS baseline_row_count,
  (SELECT COUNT(*) FROM optimized) AS optimized_row_count,
  COUNTIF(baseline.event_id IS NULL) AS optimized_only_rows,
  COUNTIF(optimized.event_id IS NULL) AS baseline_only_rows,
  COUNTIF(
    baseline.event_id IS NOT NULL
    AND optimized.event_id IS NOT NULL
    AND baseline.row_json IS DISTINCT FROM optimized.row_json
  ) AS mismatched_rows
FROM baseline
FULL OUTER JOIN optimized
  ON baseline.event_id = optimized.event_id;
