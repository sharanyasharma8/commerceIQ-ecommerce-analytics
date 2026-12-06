-- Verify source/staging event counts, item-position counts, and event-level revenue.
-- The event revenue comparison is performed before item expansion.
WITH source_stats AS (
  SELECT
    COUNT(*) AS source_event_rows,
    SUM(ARRAY_LENGTH(items)) AS source_item_rows,
    SUM(SAFE_CAST(ecommerce.purchase_revenue_in_usd AS NUMERIC)) AS source_event_revenue_usd
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
staging_stats AS (
  SELECT
    COUNT(*) AS staged_event_rows,
    SUM(item_count) AS staged_source_item_rows,
    SUM(purchase_revenue_usd) AS staged_event_revenue_usd
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
),
item_stats AS (
  SELECT COUNT(*) AS staged_item_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events`
)
SELECT
  source_stats.source_event_rows,
  staging_stats.staged_event_rows,
  source_stats.source_item_rows,
  staging_stats.staged_source_item_rows,
  item_stats.staged_item_rows,
  source_stats.source_event_revenue_usd,
  staging_stats.staged_event_revenue_usd,
  IF(source_stats.source_event_rows = staging_stats.staged_event_rows, 'PASS', 'FAIL')
    AS event_row_preservation_status,
  IF(COALESCE(source_stats.source_item_rows, 0) = COALESCE(staging_stats.staged_source_item_rows, 0)
     AND COALESCE(staging_stats.staged_source_item_rows, 0) = item_stats.staged_item_rows,
     'PASS', 'FAIL') AS item_row_preservation_status,
  IF(ABS(COALESCE(source_stats.source_event_revenue_usd, 0)
         - COALESCE(staging_stats.staged_event_revenue_usd, 0)) <= 0.01,
     'PASS', 'FAIL') AS event_revenue_preservation_status
FROM source_stats CROSS JOIN staging_stats CROSS JOIN item_stats;
