-- CommerceIQ complete data-quality validation batch
-- Project: commerceiq-ecommerce-analytics
-- Run this entire script in BigQuery Studio with GoogleSQL after sql/99_build_all.sql succeeds.
-- It executes the regression fixture and the 20 existing SQL checks in numeric order.
-- Each SELECT produces its own result set in BigQuery's All results panel.
-- FAIL rows/statuses require investigation; WARN and REVIEW outcomes are diagnostic and must be documented.
-- Empty results from exception-only checks (01, 07, 10, 19) mean no exception rows were found.
-- Checks 04 and 05 compare against the public source and can scan the three-month source window.
-- No billing upgrade is required. Stop if Sandbox reports a quota/storage limitation.


-- =============================================================================
-- sql/95_fixtures/fixture_event_item_grain.sql
-- =============================================================================
-- Regression fixture proving why event revenue must stay at event grain.
CREATE TEMP TABLE fixture_events AS
SELECT
  'event-1' AS event_id,
  CAST(100 AS NUMERIC) AS event_revenue_usd,
  [
    STRUCT('sku-1' AS product_id, 1 AS quantity, CAST(40 AS NUMERIC) AS item_revenue_usd),
    STRUCT('sku-2' AS product_id, 2 AS quantity, CAST(60 AS NUMERIC) AS item_revenue_usd)
  ] AS items
UNION ALL
SELECT
  'event-2',
  CAST(25 AS NUMERIC),
  [STRUCT('sku-3' AS product_id, 1 AS quantity, CAST(25 AS NUMERIC) AS item_revenue_usd)];

ASSERT (SELECT SUM(event_revenue_usd) FROM fixture_events) = 125
  AS 'Event-level total should be 125 before item expansion';
ASSERT (SELECT COUNT(*) FROM fixture_events CROSS JOIN UNNEST(items)) = 3
  AS 'UNNEST should produce exactly three event-item rows';
ASSERT (
  SELECT SUM(event_revenue_usd)
  FROM fixture_events CROSS JOIN UNNEST(items)
) = 225 AS 'Summing event revenue after UNNEST multiplies event-level revenue';
ASSERT (
  SELECT SUM(item.item_revenue_usd)
  FROM fixture_events CROSS JOIN UNNEST(items) AS item
) = 125 AS 'Item revenue must be aggregated from item-level fields';

-- =============================================================================
-- sql/90_tests/01_duplicate_transaction_ids.sql
-- =============================================================================
-- Failure condition: any transaction_id appears on multiple purchase events.
SELECT
  transaction_id,
  COUNT(*) AS purchase_event_count,
  COUNT(DISTINCT user_pseudo_id) AS distinct_pseudonymous_users,
  MIN(event_timestamp) AS first_purchase_event,
  MAX(event_timestamp) AS last_purchase_event,
  'FAIL' AS status
FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
WHERE event_name = 'purchase'
  AND transaction_id IS NOT NULL
GROUP BY transaction_id
HAVING COUNT(*) > 1
ORDER BY purchase_event_count DESC, transaction_id;

-- =============================================================================
-- sql/90_tests/02_missing_identifiers.sql
-- =============================================================================
-- Missing identifiers are reported as WARN, not silently imputed.
WITH coverage AS (
  SELECT
    COUNT(*) AS event_rows,
    COUNTIF(user_pseudo_id IS NULL) AS missing_user_pseudo_id,
    COUNTIF(user_id IS NULL) AS missing_user_id,
    COUNTIF(ga_session_id IS NULL) AS missing_ga_session_id,
    COUNTIF(user_pseudo_id IS NULL OR ga_session_id IS NULL) AS missing_complete_session_key
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
)
SELECT
  *,
  SAFE_DIVIDE(missing_user_pseudo_id, event_rows) AS missing_user_pseudo_id_rate,
  SAFE_DIVIDE(missing_complete_session_key, event_rows) AS missing_session_key_rate,
  IF(missing_user_pseudo_id = 0 AND missing_complete_session_key = 0, 'PASS', 'WARN') AS status
FROM coverage;

-- =============================================================================
-- sql/90_tests/03_invalid_product_identifiers.sql
-- =============================================================================
-- Missing product IDs are warnings; negative quantities fail.
WITH item_quality AS (
  SELECT
    COUNT(*) AS item_rows,
    COUNTIF(product_id IS NULL) AS missing_product_id_rows,
    COUNTIF(quantity IS NULL) AS null_quantity_rows,
    COUNTIF(quantity < 0) AS negative_quantity_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
)
SELECT
  *,
  IF(negative_quantity_rows > 0, 'FAIL',
     IF(missing_product_id_rows > 0 OR null_quantity_rows > 0, 'WARN', 'PASS')) AS status
FROM item_quality;

-- =============================================================================
-- sql/90_tests/04_purchase_revenue_reconciliation.sql
-- =============================================================================
-- Independently compare raw-source canonical transaction revenue, int_transactions,
-- and daily mart revenue. The source-side event surrogate and tie-break rule mirror
-- staging so duplicate timestamps produce the same canonical event selection.
WITH source_rows AS (
  SELECT _TABLE_SUFFIX AS source_table_suffix, t AS source_record,
         TO_JSON_STRING(t) AS source_record_json
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS t
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
source_ranked AS (
  SELECT
    *,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY source_table_suffix, source_record_json
      ORDER BY source_record.event_timestamp, source_record.event_name
    ) AS duplicate_ordinal
  FROM source_rows
),
source_purchase_events AS (
  SELECT
    TO_HEX(SHA256(CONCAT(event_fingerprint, '|', CAST(duplicate_ordinal AS STRING)))) AS event_id,
    source_record.event_timestamp AS event_timestamp,
    NULLIF(TRIM(source_record.ecommerce.transaction_id), '') AS transaction_id,
    SAFE_CAST(source_record.ecommerce.purchase_revenue_in_usd AS NUMERIC) AS revenue_usd
  FROM source_ranked
  WHERE source_record.event_name = 'purchase'
    AND NULLIF(TRIM(source_record.ecommerce.transaction_id), '') IS NOT NULL
),
source_canonical AS (
  SELECT
    transaction_id,
    ARRAY_AGG(STRUCT(event_timestamp, event_id, revenue_usd)
              ORDER BY event_timestamp ASC, event_id ASC LIMIT 1)[OFFSET(0)] AS canonical
  FROM source_purchase_events
  GROUP BY transaction_id
),
source_total AS (
  SELECT SUM(canonical.revenue_usd) AS revenue_usd FROM source_canonical
),
model_total AS (
  SELECT SUM(transaction_revenue_usd) AS revenue_usd
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
),
mart_total AS (
  SELECT SUM(gross_revenue_usd) AS revenue_usd
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_daily_kpis`
)
SELECT
  source_total.revenue_usd AS source_revenue_usd,
  model_total.revenue_usd AS transaction_model_revenue_usd,
  mart_total.revenue_usd AS daily_mart_revenue_usd,
  ABS(COALESCE(source_total.revenue_usd, 0) - COALESCE(model_total.revenue_usd, 0)) AS source_model_difference_usd,
  ABS(COALESCE(model_total.revenue_usd, 0) - COALESCE(mart_total.revenue_usd, 0)) AS model_mart_difference_usd,
  IF(
    ABS(COALESCE(source_total.revenue_usd, 0) - COALESCE(model_total.revenue_usd, 0)) <= 0.01
    AND ABS(COALESCE(model_total.revenue_usd, 0) - COALESCE(mart_total.revenue_usd, 0)) <= 0.01,
    'PASS', 'FAIL'
  ) AS status
FROM source_total CROSS JOIN model_total CROSS JOIN mart_total;

-- =============================================================================
-- sql/90_tests/05_event_item_multiplication.sql
-- =============================================================================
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
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
),
item_stats AS (
  SELECT COUNT(*) AS staged_item_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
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

-- =============================================================================
-- sql/90_tests/06_funnel_event_coverage.sql
-- =============================================================================
-- Event counts and identified-session reach are distinct measures.
-- Zero events is WARN; identified sessions exceeding event rows is impossible and fails.
WITH event_counts AS (
  SELECT event_name, COUNT(*) AS event_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
  GROUP BY event_name
),
session_counts AS (
  SELECT
    COUNTIF(has_view_item) AS view_item_sessions,
    COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
    COUNTIF(has_begin_checkout) AS begin_checkout_sessions,
    COUNTIF(has_purchase) AS purchase_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
)
SELECT
  event_name,
  COALESCE(event_rows, 0) AS event_rows,
  CASE event_name
    WHEN 'view_item' THEN session_counts.view_item_sessions
    WHEN 'add_to_cart' THEN session_counts.add_to_cart_sessions
    WHEN 'begin_checkout' THEN session_counts.begin_checkout_sessions
    WHEN 'purchase' THEN session_counts.purchase_sessions
  END AS identified_sessions,
  CASE
    WHEN COALESCE(event_rows, 0) = 0 THEN 'WARN'
    WHEN CASE event_name
      WHEN 'view_item' THEN session_counts.view_item_sessions
      WHEN 'add_to_cart' THEN session_counts.add_to_cart_sessions
      WHEN 'begin_checkout' THEN session_counts.begin_checkout_sessions
      WHEN 'purchase' THEN session_counts.purchase_sessions
    END > event_rows THEN 'FAIL'
    ELSE 'PASS'
  END AS status
FROM UNNEST(['view_item', 'add_to_cart', 'begin_checkout', 'purchase']) AS event_name
LEFT JOIN event_counts USING (event_name)
CROSS JOIN session_counts
ORDER BY event_name;

-- =============================================================================
-- sql/90_tests/07_invalid_cohort_calculations.sql
-- =============================================================================
-- Failure conditions: negative month offset, retained > cohort, rate outside [0,1],
-- or first-month retention different from 100%.
SELECT
  cohort_month,
  activity_month,
  months_since_first_purchase,
  cohort_customers,
  retained_customers,
  retention_rate,
  'FAIL' AS status
FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_cohorts`
WHERE months_since_first_purchase < 0
   OR retained_customers > cohort_customers
   OR retention_rate < 0
   OR retention_rate > 1
   OR (months_since_first_purchase = 0 AND ABS(retention_rate - 1) > 0.000001)
ORDER BY cohort_month, activity_month;

-- =============================================================================
-- sql/90_tests/08_financial_value_checks.sql
-- =============================================================================
-- Negative purchase/refund/item amounts fail. Null values and gross refund totals remain visible.
-- Refund totals are diagnostic only; they are not subtracted from gross purchase revenue.
WITH event_financials AS (
  SELECT
    COUNTIF(event_name = 'purchase') AS purchase_events,
    COUNTIF(event_name = 'purchase' AND purchase_revenue_usd IS NULL) AS null_purchase_revenue_usd_rows,
    COUNTIF(event_name = 'purchase' AND purchase_revenue_local IS NULL) AS null_purchase_revenue_local_rows,
    COUNTIF(event_name = 'purchase' AND (purchase_revenue_usd < 0 OR purchase_revenue_local < 0)) AS negative_purchase_revenue_rows,
    COUNTIF(event_name = 'refund' AND refund_value_usd IS NULL AND refund_value_local IS NULL) AS null_refund_value_rows,
    COUNTIF(event_name = 'refund' AND (refund_value_usd < 0 OR refund_value_local < 0)) AS negative_refund_value_rows,
    SUM(IF(event_name = 'refund', refund_value_usd, NULL)) AS observed_refund_value_usd,
    SUM(IF(event_name = 'refund', refund_value_local, NULL)) AS observed_refund_value_local
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
),
item_financials AS (
  SELECT
    COUNT(*) AS item_rows,
    COUNTIF(event_name = 'purchase' AND item_revenue_usd IS NULL) AS null_purchase_item_revenue_rows,
    COUNTIF(item_revenue_usd < 0) AS negative_item_revenue_rows,
    COUNTIF(price_usd < 0 OR price_local < 0) AS negative_item_price_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
)
SELECT
  event_financials.*,
  item_financials.*,
  CASE
    WHEN negative_purchase_revenue_rows > 0
      OR negative_refund_value_rows > 0
      OR negative_item_revenue_rows > 0
      OR negative_item_price_rows > 0 THEN 'FAIL'
    WHEN null_purchase_revenue_usd_rows > 0
      OR null_purchase_revenue_local_rows > 0
      OR null_refund_value_rows > 0
      OR null_purchase_item_revenue_rows > 0 THEN 'WARN'
    ELSE 'PASS'
  END AS status
FROM event_financials CROSS JOIN item_financials;

-- =============================================================================
-- sql/90_tests/09_mart_grain_checks.sql
-- =============================================================================
-- No returned rows (zero duplicate key groups) means all mart grains pass.
WITH duplicate_keys AS (
  SELECT 'mart_daily_kpis' AS mart_name, COUNT(*) AS duplicate_key_groups
  FROM (
    SELECT event_date FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_daily_kpis`
    GROUP BY event_date HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_funnel_performance', COUNT(*)
  FROM (
    SELECT event_date, device_category, operating_system, browser
    FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_performance`
    GROUP BY event_date, device_category, operating_system, browser HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_product_performance', COUNT(*)
  FROM (
    SELECT product_id FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_product_performance`
    GROUP BY product_id HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_customer_cohorts', COUNT(*)
  FROM (
    SELECT cohort_month, activity_month
    FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_cohorts`
    GROUP BY cohort_month, activity_month HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_customer_rfm', COUNT(*)
  FROM (
    SELECT customer_id FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_rfm`
    GROUP BY customer_id HAVING COUNT(*) > 1
  )
  UNION ALL
  SELECT 'mart_device_performance', COUNT(*)
  FROM (
    SELECT device_category, operating_system, browser
    FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_device_performance`
    GROUP BY device_category, operating_system, browser HAVING COUNT(*) > 1
  )
)
SELECT
  mart_name,
  duplicate_key_groups,
  IF(duplicate_key_groups = 0, 'PASS', 'FAIL') AS status
FROM duplicate_keys
ORDER BY mart_name;

-- =============================================================================
-- sql/90_tests/10_mart_schema_contract.sql
-- =============================================================================
-- Exact schema test for the six public consumer marts.
-- No returned rows means all expected columns/types are present and no extras exist.
WITH expected AS (
  SELECT * FROM UNNEST([
    STRUCT('mart_daily_kpis' AS table_name, 'event_date' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'event_count' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'active_users' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'product_view_events' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'product_view_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'add_to_cart_events' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'add_to_cart_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'checkout_events' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'checkout_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'purchase_events' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'distinct_transactions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'purchasers' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'gross_revenue_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'average_order_value_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_daily_kpis' AS table_name, 'purchase_conversion_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'event_date' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'device_category' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'operating_system' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'browser' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'product_view_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'add_to_cart_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'checkout_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'purchase_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'view_to_cart_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'cart_to_checkout_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'checkout_to_purchase_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_funnel_performance' AS table_name, 'session_purchase_conversion_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'product_id' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'product_name' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'brand' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'category' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'product_view_item_rows' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'add_to_cart_item_rows' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'purchase_item_rows' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'units_sold' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'item_revenue_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'product_view_users' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_product_performance' AS table_name, 'buyer_users' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'cohort_month' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'activity_month' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'months_since_first_purchase' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'cohort_customers' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'retained_customers' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_cohorts' AS table_name, 'retention_rate' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'customer_id' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'customer_key_type' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'snapshot_date' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'first_purchase_date' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'last_purchase_date' AS column_name, 'DATE' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'recency_days' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'frequency_transactions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'monetary_value_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_customer_rfm' AS table_name, 'average_order_value_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'device_category' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'operating_system' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'browser' AS column_name, 'STRING' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'active_users' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'purchase_sessions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'transactions' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'purchasers' AS column_name, 'INT64' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'gross_revenue_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'average_order_value_usd' AS column_name, 'NUMERIC' AS data_type),
    STRUCT('mart_device_performance' AS table_name, 'purchase_conversion_rate' AS column_name, 'NUMERIC' AS data_type)
  ])
),
actual AS (
  SELECT table_name, column_name, data_type
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.INFORMATION_SCHEMA.COLUMNS`
  WHERE table_name IN (
    'mart_daily_kpis',
    'mart_funnel_performance',
    'mart_product_performance',
    'mart_customer_cohorts',
    'mart_customer_rfm',
    'mart_device_performance'
  )
),
issues AS (
  SELECT
    'MISSING_COLUMN' AS issue,
    expected.table_name,
    expected.column_name,
    expected.data_type AS expected_type,
    CAST(NULL AS STRING) AS actual_type
  FROM expected
  LEFT JOIN actual USING (table_name, column_name)
  WHERE actual.column_name IS NULL

  UNION ALL

  SELECT
    'TYPE_MISMATCH',
    expected.table_name,
    expected.column_name,
    expected.data_type,
    actual.data_type
  FROM expected
  JOIN actual USING (table_name, column_name)
  WHERE expected.data_type != actual.data_type

  UNION ALL

  SELECT
    'UNEXPECTED_COLUMN',
    actual.table_name,
    actual.column_name,
    CAST(NULL AS STRING),
    actual.data_type
  FROM actual
  LEFT JOIN expected USING (table_name, column_name)
  WHERE expected.column_name IS NULL
)
SELECT
  issue,
  table_name,
  column_name,
  expected_type,
  actual_type,
  'FAIL' AS status
FROM issues
ORDER BY table_name, issue, column_name;
