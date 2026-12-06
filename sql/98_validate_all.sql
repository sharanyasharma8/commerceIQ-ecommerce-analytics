-- CommerceIQ complete data-quality validation batch
-- Project: commerceiq-ecommerce-analytics
-- Run this entire script in BigQuery Studio with GoogleSQL after sql/99_build_all.sql succeeds.
-- It executes the regression fixture and all 25 SQL checks in numeric order.
-- Each SELECT produces its own result set in BigQuery's All results panel.
-- FAIL rows/statuses require investigation; WARN and REVIEW outcomes are diagnostic and must be documented.
-- Empty results from exception-only checks mean no exception rows were found; check 24 also reports first-user acquisition coverage.
-- Checks 04, 05, 19, 23 and 25 use source or cross-model comparisons and can scan the sample window or materialized bridge.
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
-- Warning condition: a transaction_id appears on multiple purchase events.
SELECT
  transaction_id,
  COUNT(*) AS purchase_event_count,
  COUNT(DISTINCT user_pseudo_id) AS distinct_pseudonymous_users,
  MIN(event_timestamp) AS first_purchase_event,
  MAX(event_timestamp) AS last_purchase_event,
  'WARN' AS status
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
    COUNTIF(event_name = 'refund' AND refund_value_usd IS NULL) AS null_refund_value_usd_rows,
    COUNTIF(event_name = 'refund' AND refund_value_local IS NULL) AS null_refund_value_local_rows,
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
    COUNTIF(price_usd IS NULL) AS null_item_price_usd_rows,
    COUNTIF(price_local IS NULL) AS null_item_price_local_rows,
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
      OR null_refund_value_usd_rows > 0
      OR null_refund_value_local_rows > 0
      OR null_purchase_item_revenue_rows > 0
      OR null_item_price_usd_rows > 0
      OR null_item_price_local_rows > 0 THEN 'WARN'
    ELSE 'PASS'
  END AS status
FROM event_financials CROSS JOIN item_financials;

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

-- =============================================================================
-- sql/90_tests/11_session_key_coverage.sql
-- =============================================================================
-- Compare source and modeled session-key pairs exactly in both directions.
-- Count equality alone is insufficient because two different sets can have the same size.
-- Missing source key components are reported separately as WARN.
WITH source_sessions AS (
  SELECT DISTINCT user_pseudo_id, ga_session_id
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
),
model_sessions AS (
  SELECT user_pseudo_id, ga_session_id
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
),
source_only AS (
  SELECT user_pseudo_id, ga_session_id FROM source_sessions
  EXCEPT DISTINCT
  SELECT user_pseudo_id, ga_session_id FROM model_sessions
),
model_only AS (
  SELECT user_pseudo_id, ga_session_id FROM model_sessions
  EXCEPT DISTINCT
  SELECT user_pseudo_id, ga_session_id FROM source_sessions
),
model_duplicates AS (
  SELECT COUNT(*) AS duplicate_model_session_keys
  FROM (
    SELECT user_pseudo_id, ga_session_id
    FROM model_sessions
    GROUP BY user_pseudo_id, ga_session_id
    HAVING COUNT(*) > 1
  )
),
source_counts AS (
  SELECT COUNT(*) AS identified_source_sessions FROM source_sessions
),
model_counts AS (
  SELECT
    COUNT(*) AS modeled_sessions,
    COUNT(DISTINCT TO_JSON_STRING(STRUCT(
      user_pseudo_id AS user_pseudo_id,
      ga_session_id AS ga_session_id
    ))) AS distinct_modeled_session_keys
  FROM model_sessions
),
difference_counts AS (
  SELECT
    (SELECT COUNT(*) FROM source_only) AS source_pairs_missing_from_model,
    (SELECT COUNT(*) FROM model_only) AS unexpected_model_pairs
),
missing_counts AS (
  SELECT
    COUNTIF(user_pseudo_id IS NULL) AS events_missing_user_pseudo_id,
    COUNTIF(ga_session_id IS NULL) AS events_missing_ga_session_id,
    COUNTIF(user_pseudo_id IS NULL OR ga_session_id IS NULL) AS events_missing_complete_session_key
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
)
SELECT
  source_counts.identified_source_sessions,
  model_counts.modeled_sessions,
  model_counts.distinct_modeled_session_keys,
  difference_counts.source_pairs_missing_from_model,
  difference_counts.unexpected_model_pairs,
  model_duplicates.duplicate_model_session_keys,
  missing_counts.events_missing_user_pseudo_id,
  missing_counts.events_missing_ga_session_id,
  missing_counts.events_missing_complete_session_key,
  IF(
    difference_counts.source_pairs_missing_from_model = 0
    AND difference_counts.unexpected_model_pairs = 0
    AND model_duplicates.duplicate_model_session_keys = 0
    AND source_counts.identified_source_sessions = model_counts.modeled_sessions
    AND model_counts.modeled_sessions = model_counts.distinct_modeled_session_keys,
    'PASS', 'FAIL'
  ) AS session_model_status,
  IF(missing_counts.events_missing_complete_session_key = 0, 'PASS', 'WARN')
    AS source_key_coverage_status
FROM source_counts
CROSS JOIN model_counts
CROSS JOIN difference_counts
CROSS JOIN model_duplicates
CROSS JOIN missing_counts;

-- =============================================================================
-- sql/90_tests/12_funnel_event_sequence_diagnostics.sql
-- =============================================================================
-- Session-level event-order diagnostics, not a sequential funnel pass/fail test.
-- GA4 event_timestamp is a received timestamp. Equal timestamps are ambiguous;
-- batch ordering fields are absent from published examples of this sample's schema.
WITH diagnostics AS (
  SELECT
    COUNT(*) AS identified_sessions,
    COUNTIF(first_view_item_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp < first_view_item_timestamp) AS cart_timestamp_before_view,
    COUNTIF(first_view_item_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp IS NOT NULL
            AND first_add_to_cart_timestamp = first_view_item_timestamp) AS tied_view_cart_timestamps,
    COUNTIF(first_add_to_cart_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp < first_add_to_cart_timestamp) AS checkout_timestamp_before_cart,
    COUNTIF(first_add_to_cart_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp IS NOT NULL
            AND first_begin_checkout_timestamp = first_add_to_cart_timestamp) AS tied_cart_checkout_timestamps,
    COUNTIF(first_begin_checkout_timestamp IS NOT NULL
            AND first_purchase_timestamp IS NOT NULL
            AND first_purchase_timestamp < first_begin_checkout_timestamp) AS purchase_timestamp_before_checkout,
    COUNTIF(first_begin_checkout_timestamp IS NOT NULL
            AND first_purchase_timestamp IS NOT NULL
            AND first_purchase_timestamp = first_begin_checkout_timestamp) AS tied_checkout_purchase_timestamps
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
)
SELECT
  *,
  CASE
    WHEN cart_timestamp_before_view > 0
      OR checkout_timestamp_before_cart > 0
      OR purchase_timestamp_before_checkout > 0
      OR tied_view_cart_timestamps > 0
      OR tied_cart_checkout_timestamps > 0
      OR tied_checkout_purchase_timestamps > 0 THEN 'WARN'
    ELSE 'PASS'
  END AS event_order_diagnostic_status
FROM diagnostics;

-- =============================================================================
-- sql/90_tests/13_product_catalog_consistency.sql
-- =============================================================================
-- Report product IDs with conflicting names, brands, or primary categories.
-- WARN is expected where obfuscated source attributes vary; dim_products selects
-- the latest non-null observed attribute with a deterministic tie-break.
SELECT
  product_id,
  COUNT(*) AS observed_item_rows,
  COUNT(DISTINCT item_name) AS distinct_non_null_names,
  COUNT(DISTINCT item_brand) AS distinct_non_null_brands,
  COUNT(DISTINCT item_category) AS distinct_non_null_primary_categories,
  ARRAY_AGG(DISTINCT item_name IGNORE NULLS LIMIT 10) AS observed_names,
  ARRAY_AGG(DISTINCT item_category IGNORE NULLS LIMIT 10) AS observed_primary_categories,
  'WARN' AS status
FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
WHERE product_id IS NOT NULL
GROUP BY product_id
HAVING COUNT(DISTINCT item_name) > 1
    OR COUNT(DISTINCT item_brand) > 1
    OR COUNT(DISTINCT item_category) > 1
ORDER BY observed_item_rows DESC, product_id;

-- =============================================================================
-- sql/90_tests/14_transaction_identifier_coverage.sql
-- =============================================================================
-- Quantify purchase events versus distinct transaction IDs and reconcile exact ID sets.
-- Missing/duplicate IDs are warnings; any set mismatch or duplicate model key fails.
WITH source_purchases AS (
  SELECT
    COUNT(*) AS purchase_event_rows,
    COUNTIF(transaction_id IS NULL) AS purchase_events_missing_transaction_id,
    COUNTIF(transaction_id IS NOT NULL) AS purchase_events_with_transaction_id,
    COUNT(DISTINCT transaction_id) AS distinct_source_transaction_ids
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE event_name = 'purchase'
),
source_ids AS (
  SELECT DISTINCT transaction_id
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
  WHERE event_name = 'purchase' AND transaction_id IS NOT NULL
),
model_ids AS (
  SELECT transaction_id
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
),
source_only AS (
  SELECT transaction_id FROM source_ids
  EXCEPT DISTINCT
  SELECT transaction_id FROM model_ids
),
model_only AS (
  SELECT transaction_id FROM model_ids
  EXCEPT DISTINCT
  SELECT transaction_id FROM source_ids
),
duplicate_ids AS (
  SELECT COUNT(*) AS duplicated_transaction_ids
  FROM (
    SELECT transaction_id
    FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
    WHERE event_name = 'purchase' AND transaction_id IS NOT NULL
    GROUP BY transaction_id
    HAVING COUNT(*) > 1
  )
),
model_duplicates AS (
  SELECT COUNT(*) AS duplicate_model_transaction_ids
  FROM (
    SELECT transaction_id
    FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
    GROUP BY transaction_id
    HAVING COUNT(*) > 1
  )
),
model_counts AS (
  SELECT COUNT(*) AS canonical_transaction_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions`
)
SELECT
  source_purchases.*,
  duplicate_ids.duplicated_transaction_ids,
  model_counts.canonical_transaction_rows,
  model_duplicates.duplicate_model_transaction_ids,
  (SELECT COUNT(*) FROM source_only) AS source_ids_missing_from_model,
  (SELECT COUNT(*) FROM model_only) AS unexpected_model_ids,
  IF(
    (SELECT COUNT(*) FROM source_only) = 0
    AND (SELECT COUNT(*) FROM model_only) = 0
    AND model_duplicates.duplicate_model_transaction_ids = 0
    AND source_purchases.distinct_source_transaction_ids = model_counts.canonical_transaction_rows,
    'PASS', 'FAIL'
  ) AS transaction_model_status,
  IF(
    source_purchases.purchase_events_missing_transaction_id = 0
    AND duplicate_ids.duplicated_transaction_ids = 0,
    'PASS', 'WARN'
  ) AS identifier_quality_status
FROM source_purchases
CROSS JOIN duplicate_ids
CROSS JOIN model_duplicates
CROSS JOIN model_counts;

-- =============================================================================
-- sql/90_tests/15_customer_rfm_cohort_quality.sql
-- =============================================================================
-- Validate RFM uniqueness/cutoff and cohort month offsets, denominators, and rates.
WITH expected_snapshot AS (
  SELECT MAX(event_date) AS snapshot_date
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
),
rfm AS (
  SELECT
    COUNT(*) AS rfm_rows,
    COUNT(DISTINCT customer_id) AS distinct_customer_ids,
    COUNTIF(customer_id IS NULL) AS null_customer_ids,
    COUNTIF(snapshot_date IS NULL) AS null_snapshot_dates,
    COUNTIF(first_purchase_date IS NULL OR last_purchase_date IS NULL) AS null_purchase_dates,
    COUNTIF(first_purchase_date > last_purchase_date) AS invalid_purchase_date_order_rows,
    COUNTIF(recency_days < 0) AS negative_recency_rows,
    COUNTIF(frequency_transactions < 1) AS invalid_frequency_rows,
    COUNTIF(snapshot_date < last_purchase_date) AS snapshot_before_last_purchase_rows,
    COUNTIF(monetary_value_usd < 0 OR average_order_value_usd < 0) AS negative_rfm_financial_rows,
    COUNT(DISTINCT snapshot_date) AS distinct_snapshot_dates,
    COUNTIF(snapshot_date != expected_snapshot.snapshot_date) AS rows_with_wrong_snapshot_date
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_rfm`
  CROSS JOIN expected_snapshot
),
cohort AS (
  SELECT
    COUNT(*) AS cohort_rows,
    COUNTIF(cohort_month IS NULL OR activity_month IS NULL) AS null_cohort_dates,
    COUNTIF(cohort_month != DATE_TRUNC(cohort_month, MONTH)
            OR activity_month != DATE_TRUNC(activity_month, MONTH)) AS non_month_start_dates,
    COUNTIF(months_since_first_purchase < 0) AS negative_month_offsets,
    COUNTIF(
      months_since_first_purchase != DATE_DIFF(activity_month, cohort_month, MONTH)
    ) AS inconsistent_month_offsets,
    COUNTIF(cohort_customers <= 0) AS invalid_cohort_denominators,
    COUNTIF(retained_customers > cohort_customers) AS retained_above_cohort_rows,
    COUNTIF(months_since_first_purchase = 0 AND retained_customers != cohort_customers) AS invalid_month_zero_rows,
    COUNTIF(
      retention_rate IS NULL
      OR retention_rate < 0
      OR retention_rate > 1
      OR ABS(retention_rate - SAFE_DIVIDE(
        CAST(retained_customers AS NUMERIC),
        CAST(cohort_customers AS NUMERIC)
      )) > 0.000001
    ) AS invalid_retention_rates
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_cohorts`
),
cohort_denominators AS (
  SELECT COUNT(*) AS cohorts_with_inconsistent_denominators
  FROM (
    SELECT cohort_month
    FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_customer_cohorts`
    GROUP BY cohort_month
    HAVING COUNT(DISTINCT cohort_customers) != 1
  )
)
SELECT
  rfm.*,
  cohort.*,
  cohort_denominators.cohorts_with_inconsistent_denominators,
  IF(
    rfm.rfm_rows = rfm.distinct_customer_ids
    AND rfm.null_customer_ids = 0
    AND rfm.null_snapshot_dates = 0
    AND rfm.null_purchase_dates = 0
    AND rfm.invalid_purchase_date_order_rows = 0
    AND rfm.negative_recency_rows = 0
    AND rfm.invalid_frequency_rows = 0
    AND rfm.snapshot_before_last_purchase_rows = 0
    AND rfm.negative_rfm_financial_rows = 0
    AND rfm.distinct_snapshot_dates <= 1
    AND rfm.rows_with_wrong_snapshot_date = 0,
    'PASS', 'FAIL'
  ) AS rfm_status,
  IF(
    cohort.null_cohort_dates = 0
    AND cohort.non_month_start_dates = 0
    AND cohort.negative_month_offsets = 0
    AND cohort.inconsistent_month_offsets = 0
    AND cohort.invalid_cohort_denominators = 0
    AND cohort.retained_above_cohort_rows = 0
    AND cohort.invalid_month_zero_rows = 0
    AND cohort.invalid_retention_rates = 0
    AND cohort_denominators.cohorts_with_inconsistent_denominators = 0,
    'PASS', 'FAIL'
  ) AS cohort_status
FROM rfm
CROSS JOIN cohort
CROSS JOIN cohort_denominators;

-- =============================================================================
-- sql/90_tests/16_event_date_validity.sql
-- =============================================================================
-- Ensure every event date parses and remains within the requested source window.
-- Invalid dates would be excluded from date-based marts and therefore fail.
SELECT
  COUNT(*) AS event_rows,
  COUNTIF(event_date IS NULL) AS invalid_or_null_event_dates,
  COUNTIF(event_date < DATE '2020-11-01' OR event_date > DATE '2021-01-31') AS out_of_window_event_dates,
  IF(
    COUNTIF(event_date IS NULL) = 0
    AND COUNTIF(event_date < DATE '2020-11-01' OR event_date > DATE '2021-01-31') = 0,
    'PASS', 'FAIL'
  ) AS status
FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`;

-- =============================================================================
-- sql/90_tests/17_item_grain_integrity.sql
-- =============================================================================
-- Validate uniqueness of (event_id, item_offset), parent linkage, offset range, and row preservation.
WITH item_integrity AS (
  SELECT
    COUNT(*) AS staged_item_rows,
    COUNTIF(item.event_id IS NULL OR item.item_offset IS NULL) AS null_item_key_rows,
    COUNTIF(parent.event_id IS NULL) AS orphan_item_rows,
    COUNTIF(parent.item_count IS NULL) AS item_rows_with_null_parent_array_length,
    COUNTIF(item.item_offset < 0 OR item.item_offset >= parent.item_count) AS out_of_range_item_offsets
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events` AS item
  LEFT JOIN `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events` AS parent
    ON item.event_id = parent.event_id
),
duplicate_keys AS (
  SELECT COUNT(*) AS duplicate_event_item_keys
  FROM (
    SELECT event_id, item_offset
    FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events`
    GROUP BY event_id, item_offset
    HAVING COUNT(*) > 1
  )
),
source_count AS (
  SELECT SUM(item_count) AS expected_item_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events`
)
SELECT
  item_integrity.*,
  duplicate_keys.duplicate_event_item_keys,
  source_count.expected_item_rows,
  IF(
    duplicate_keys.duplicate_event_item_keys = 0
    AND item_integrity.null_item_key_rows = 0
    AND item_integrity.orphan_item_rows = 0
    AND item_integrity.item_rows_with_null_parent_array_length = 0
    AND item_integrity.out_of_range_item_offsets = 0
    AND COALESCE(source_count.expected_item_rows, 0) = item_integrity.staged_item_rows,
    'PASS', 'FAIL'
  ) AS status
FROM item_integrity
CROSS JOIN duplicate_keys
CROSS JOIN source_count;

-- =============================================================================
-- sql/90_tests/18_item_vs_order_revenue_diagnostic.sql
-- =============================================================================
-- Diagnostic only: item revenue is not assumed to equal order-level purchase revenue.
-- Mismatches are REVIEW, not FAIL, because source semantics may differ.
WITH item_totals AS (
  SELECT
    transaction_id,
    COUNT(*) AS purchase_item_rows,
    COUNTIF(item_revenue_usd IS NULL) AS item_rows_missing_revenue,
    SUM(item_revenue_usd) AS item_revenue_usd
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transaction_items`
  GROUP BY transaction_id
)
SELECT
  txn.transaction_id,
  txn.transaction_revenue_usd AS order_revenue_usd,
  item.item_revenue_usd,
  item.purchase_item_rows,
  item.item_rows_missing_revenue,
  ABS(txn.transaction_revenue_usd - item.item_revenue_usd) AS absolute_difference_usd,
  CASE
    WHEN txn.transaction_revenue_usd IS NULL OR item.item_revenue_usd IS NULL THEN 'UNAVAILABLE'
    WHEN ABS(txn.transaction_revenue_usd - item.item_revenue_usd) > 0.01 THEN 'REVIEW'
    ELSE 'MATCH'
  END AS reconciliation_status
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_transactions` AS txn
LEFT JOIN item_totals AS item USING (transaction_id)
ORDER BY absolute_difference_usd DESC, txn.transaction_id;

-- =============================================================================
-- sql/90_tests/19_required_source_field_schema.sql
-- =============================================================================
-- Verify all source field paths referenced by staging/profiling exist in every daily table.
-- Metadata-only check: no event payload scan. No rows means all required paths are present.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
),
required_fields AS (
  SELECT field_path
  FROM UNNEST([
    'event_date',
    'event_name',
    'event_timestamp',
    'user_pseudo_id',
    'user_id',
    'event_params.key',
    'event_params.value.int_value',
    'event_params.value.string_value',
    'event_params.value.float_value',
    'event_params.value.double_value',
    'ecommerce.transaction_id',
    'ecommerce.total_item_quantity',
    'ecommerce.purchase_revenue_in_usd',
    'ecommerce.purchase_revenue',
    'ecommerce.refund_value_in_usd',
    'ecommerce.refund_value',
    'device.category',
    'device.operating_system',
    'device.web_info.browser',
    'traffic_source.source',
    'traffic_source.medium',
    'traffic_source.name',
    'items.item_id',
    'items.item_name',
    'items.item_brand',
    'items.item_category',
    'items.item_variant',
    'items.price',
    'items.price_in_usd',
    'items.quantity',
    'items.item_revenue_in_usd'
  ]) AS field_path
),
field_coverage AS (
  SELECT
    field_path,
    COUNT(DISTINCT table_name) AS tables_with_field
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  GROUP BY field_path
)
SELECT
  required.field_path,
  COALESCE(coverage.tables_with_field, 0) AS tables_with_field,
  daily_tables.daily_table_count,
  IF(COALESCE(coverage.tables_with_field, 0) = daily_tables.daily_table_count,
     'PASS', 'FAIL') AS status
FROM required_fields AS required
CROSS JOIN daily_tables
LEFT JOIN field_coverage AS coverage USING (field_path)
WHERE COALESCE(coverage.tables_with_field, 0) != daily_tables.daily_table_count
ORDER BY required.field_path;

-- =============================================================================
-- sql/90_tests/20_duplicate_event_parameter_keys.sql
-- =============================================================================
-- Report event-level parameter keys appearing multiple times in one source event.
-- Staging uses MAX of typed values; duplicate keys with conflicting payloads are ambiguous.
WITH parameter_rows AS (
  SELECT
    _TABLE_SUFFIX AS source_table_suffix,
    TO_HEX(SHA256(TO_JSON_STRING(event_row))) AS event_fingerprint,
    parameter.key AS parameter_key,
    TO_JSON_STRING(parameter.value) AS parameter_value
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event_row
  CROSS JOIN UNNEST(event_params) AS parameter
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
duplicates AS (
  SELECT
    source_table_suffix,
    event_fingerprint,
    parameter_key,
    COUNT(*) AS parameter_occurrences,
    COUNT(DISTINCT parameter_value) AS distinct_parameter_values
  FROM parameter_rows
  GROUP BY source_table_suffix, event_fingerprint, parameter_key
  HAVING COUNT(*) > 1
)
SELECT
  *,
  'WARN' AS status
FROM duplicates
ORDER BY parameter_occurrences DESC, source_table_suffix, parameter_key;

-- sql/90_tests/21_funnel_segment_schema_contract.sql
-- Verify the additive v1.1 funnel segment mart has its documented 14 columns and types.
WITH expected AS (
  SELECT * FROM UNNEST([
    STRUCT('event_date' AS column_name, 'DATE' AS data_type),
    STRUCT('product_category', 'STRING'),
    STRUCT('device_category', 'STRING'),
    STRUCT('first_user_source', 'STRING'),
    STRUCT('first_user_medium', 'STRING'),
    STRUCT('sessions', 'INT64'),
    STRUCT('product_view_sessions', 'INT64'),
    STRUCT('add_to_cart_sessions', 'INT64'),
    STRUCT('checkout_sessions', 'INT64'),
    STRUCT('purchase_sessions', 'INT64'),
    STRUCT('view_to_cart_rate', 'NUMERIC'),
    STRUCT('cart_to_checkout_rate', 'NUMERIC'),
    STRUCT('checkout_to_purchase_rate', 'NUMERIC'),
    STRUCT('session_purchase_conversion_rate', 'NUMERIC')
  ])
),
actual AS (
  SELECT column_name, data_type
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.INFORMATION_SCHEMA.COLUMNS`
  WHERE table_name = 'mart_funnel_segment_performance'
),
issues AS (
  SELECT 'MISSING_COLUMN' AS issue, expected.column_name, expected.data_type AS expected_type,
         CAST(NULL AS STRING) AS actual_type
  FROM expected LEFT JOIN actual USING (column_name)
  WHERE actual.column_name IS NULL
  UNION ALL
  SELECT 'TYPE_MISMATCH', expected.column_name, expected.data_type, actual.data_type
  FROM expected JOIN actual USING (column_name)
  WHERE expected.data_type != actual.data_type
  UNION ALL
  SELECT 'UNEXPECTED_COLUMN', actual.column_name, CAST(NULL AS STRING), actual.data_type
  FROM actual LEFT JOIN expected USING (column_name)
  WHERE expected.column_name IS NULL
)
SELECT issue, column_name, expected_type, actual_type, 'FAIL' AS status
FROM issues
ORDER BY issue, column_name;

-- sql/90_tests/22_funnel_segment_grain.sql
-- Exception-only validation for the segment mart logical key and session-category bridge key.
WITH duplicate_mart_keys AS (
  SELECT
    'MART_SEGMENT_KEY' AS key_type,
    TO_JSON_STRING(STRUCT(
      event_date, product_category, device_category, first_user_source, first_user_medium
    )) AS key_value,
    COUNT(*) AS duplicate_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  GROUP BY event_date, product_category, device_category, first_user_source, first_user_medium
  HAVING COUNT(*) > 1
),
duplicate_session_category_keys AS (
  SELECT
    'SESSION_CATEGORY_KEY' AS key_type,
    TO_JSON_STRING(STRUCT(user_pseudo_id, ga_session_id, product_category)) AS key_value,
    COUNT(*) AS duplicate_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  GROUP BY user_pseudo_id, ga_session_id, product_category
  HAVING COUNT(*) > 1
)
SELECT key_type, key_value, duplicate_rows, 'FAIL' AS status
FROM duplicate_mart_keys
UNION ALL
SELECT key_type, key_value, duplicate_rows, 'FAIL' AS status
FROM duplicate_session_category_keys
ORDER BY key_type, key_value;

-- sql/90_tests/23_funnel_segment_category_nulls.sql
-- Validate source category attribution and preservation of NULL product-category segments.
WITH source_categories AS (
  SELECT DISTINCT item.item_category AS product_category
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events` AS event
  JOIN `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events` AS item
    ON item.event_id = event.event_id
  WHERE event.event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND item.item_category IS NOT NULL
),
mart_categories AS (
  SELECT DISTINCT product_category
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE product_category IS NOT NULL
),
invalid_categories AS (
  SELECT mart.product_category
  FROM mart_categories AS mart
  WHERE NOT EXISTS (
    SELECT 1
    FROM source_categories AS source
    WHERE source.product_category = mart.product_category
  )
),
expected_null_segments AS (
  SELECT
    TO_JSON_STRING(STRUCT(event_date, device_category, first_user_source, first_user_medium)) AS segment_key,
    COUNT(*) AS session_category_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  WHERE product_category IS NULL
  GROUP BY event_date, device_category, first_user_source, first_user_medium
),
actual_null_segments AS (
  SELECT
    TO_JSON_STRING(STRUCT(event_date, device_category, first_user_source, first_user_medium)) AS segment_key,
    sessions AS session_category_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE product_category IS NULL
),
null_segment_differences AS (
  SELECT
    COALESCE(expected.segment_key, actual.segment_key) AS segment_key,
    COALESCE(expected.session_category_rows, 0) AS expected_rows,
    COALESCE(actual.session_category_rows, 0) AS actual_rows
  FROM expected_null_segments AS expected
  FULL OUTER JOIN actual_null_segments AS actual USING (segment_key)
  WHERE COALESCE(expected.session_category_rows, 0)
        != COALESCE(actual.session_category_rows, 0)
),
expected_null_dimensions AS (
  SELECT 'product_category' AS dimension_name, COUNT(*) AS expected_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  WHERE product_category IS NULL
  UNION ALL
  SELECT 'device_category', COUNT(*)
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  WHERE device_category IS NULL
  UNION ALL
  SELECT 'first_user_source', COUNT(*)
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  WHERE first_user_source IS NULL
  UNION ALL
  SELECT 'first_user_medium', COUNT(*)
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  WHERE first_user_medium IS NULL
),
actual_null_dimensions AS (
  SELECT 'product_category' AS dimension_name, COALESCE(SUM(sessions), 0) AS actual_rows
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE product_category IS NULL
  UNION ALL
  SELECT 'device_category', COALESCE(SUM(sessions), 0)
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE device_category IS NULL
  UNION ALL
  SELECT 'first_user_source', COALESCE(SUM(sessions), 0)
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE first_user_source IS NULL
  UNION ALL
  SELECT 'first_user_medium', COALESCE(SUM(sessions), 0)
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
  WHERE first_user_medium IS NULL
),
null_dimension_differences AS (
  SELECT
    expected.dimension_name,
    expected.expected_rows,
    actual.actual_rows
  FROM expected_null_dimensions AS expected
  JOIN actual_null_dimensions AS actual USING (dimension_name)
  WHERE expected.expected_rows != actual.actual_rows
)
SELECT
  'CATEGORY_NOT_FOUND_IN_FUNNEL_SOURCE' AS issue,
  product_category AS issue_detail,
  'FAIL' AS status
FROM invalid_categories
UNION ALL
SELECT
  'NULL_CATEGORY_SEGMENT_NOT_PRESERVED',
  CONCAT(segment_key, ' expected=', CAST(expected_rows AS STRING),
         ' actual=', CAST(actual_rows AS STRING)),
  'FAIL'
FROM null_segment_differences
UNION ALL
SELECT
  'NULL_DIMENSION_ROW_COUNT_MISMATCH',
  CONCAT(dimension_name, ' expected=', CAST(expected_rows AS STRING),
         ' actual=', CAST(actual_rows AS STRING)),
  'FAIL'
FROM null_dimension_differences
ORDER BY issue, issue_detail;

-- sql/90_tests/24_funnel_segment_metric_checks.sql
-- Validate segment stage counts/rates and report actual first-user acquisition coverage.
WITH mart AS (
  SELECT *
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
),
metric_issues AS (
  SELECT 'NEGATIVE_OR_EXCESS_STAGE_COUNT' AS check_name,
         TO_JSON_STRING(STRUCT(event_date, product_category, device_category,
                               first_user_source, first_user_medium)) AS segment_key,
         CONCAT('sessions=', CAST(sessions AS STRING)) AS observed_value,
         'Non-negative stage counts no greater than sessions' AS expected_value
  FROM mart
  WHERE sessions < 0
     OR product_view_sessions < 0 OR product_view_sessions > sessions
     OR add_to_cart_sessions < 0 OR add_to_cart_sessions > sessions
     OR checkout_sessions < 0 OR checkout_sessions > sessions
     OR purchase_sessions < 0 OR purchase_sessions > sessions

  UNION ALL
  SELECT 'VIEW_TO_CART_RATE_MISMATCH',
         TO_JSON_STRING(STRUCT(event_date, product_category, device_category,
                               first_user_source, first_user_medium)),
         CAST(view_to_cart_rate AS STRING),
         CAST(SAFE_DIVIDE(CAST(add_to_cart_sessions AS NUMERIC),
                          CAST(product_view_sessions AS NUMERIC)) AS STRING)
  FROM mart
  WHERE view_to_cart_rate IS DISTINCT FROM
        SAFE_DIVIDE(CAST(add_to_cart_sessions AS NUMERIC),
                    CAST(product_view_sessions AS NUMERIC))

  UNION ALL
  SELECT 'CART_TO_CHECKOUT_RATE_MISMATCH',
         TO_JSON_STRING(STRUCT(event_date, product_category, device_category,
                               first_user_source, first_user_medium)),
         CAST(cart_to_checkout_rate AS STRING),
         CAST(SAFE_DIVIDE(CAST(checkout_sessions AS NUMERIC),
                          CAST(add_to_cart_sessions AS NUMERIC)) AS STRING)
  FROM mart
  WHERE cart_to_checkout_rate IS DISTINCT FROM
        SAFE_DIVIDE(CAST(checkout_sessions AS NUMERIC),
                    CAST(add_to_cart_sessions AS NUMERIC))

  UNION ALL
  SELECT 'CHECKOUT_TO_PURCHASE_RATE_MISMATCH',
         TO_JSON_STRING(STRUCT(event_date, product_category, device_category,
                               first_user_source, first_user_medium)),
         CAST(checkout_to_purchase_rate AS STRING),
         CAST(SAFE_DIVIDE(CAST(purchase_sessions AS NUMERIC),
                          CAST(checkout_sessions AS NUMERIC)) AS STRING)
  FROM mart
  WHERE checkout_to_purchase_rate IS DISTINCT FROM
        SAFE_DIVIDE(CAST(purchase_sessions AS NUMERIC),
                    CAST(checkout_sessions AS NUMERIC))

  UNION ALL
  SELECT 'SESSION_PURCHASE_RATE_MISMATCH',
         TO_JSON_STRING(STRUCT(event_date, product_category, device_category,
                               first_user_source, first_user_medium)),
         CAST(session_purchase_conversion_rate AS STRING),
         CAST(SAFE_DIVIDE(CAST(purchase_sessions AS NUMERIC),
                          CAST(sessions AS NUMERIC)) AS STRING)
  FROM mart
  WHERE session_purchase_conversion_rate IS DISTINCT FROM
        SAFE_DIVIDE(CAST(purchase_sessions AS NUMERIC),
                    CAST(sessions AS NUMERIC))
),
acquisition_coverage AS (
  SELECT
    'first_user_source' AS field_name,
    COUNT(*) AS sessions,
    COUNTIF(first_user_source IS NOT NULL) AS populated_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
  UNION ALL
  SELECT
    'first_user_medium',
    COUNT(*),
    COUNTIF(first_user_medium IS NOT NULL)
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions`
)
SELECT check_name, segment_key, observed_value, expected_value, 'FAIL' AS status
FROM metric_issues
UNION ALL
SELECT
  CONCAT(field_name, '_COVERAGE'),
  'Identified sessions',
  CAST(populated_sessions AS STRING),
  CAST(sessions AS STRING),
  CASE
    WHEN populated_sessions = 0 THEN 'WARN'
    WHEN populated_sessions < sessions THEN 'REVIEW'
    ELSE 'PASS'
  END
FROM acquisition_coverage
ORDER BY check_name, segment_key;

-- sql/90_tests/25_funnel_segment_reconciliation.sql
-- Reconcile all-session and stage reach to the existing general funnel at date/device grain.
-- Distinct session keys across categories are used because category rows are non-additive.
WITH segmented AS (
  SELECT
    event_date,
    device_category,
    COUNT(DISTINCT session_key) AS sessions,
    COUNT(DISTINCT IF(has_view_item, session_key, NULL)) AS product_view_sessions,
    COUNT(DISTINCT IF(has_add_to_cart, session_key, NULL)) AS add_to_cart_sessions,
    COUNT(DISTINCT IF(has_begin_checkout, session_key, NULL)) AS checkout_sessions,
    COUNT(DISTINCT IF(has_purchase, session_key, NULL)) AS purchase_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
  GROUP BY event_date, device_category
),
general AS (
  SELECT
    event_date,
    device_category,
    SUM(sessions) AS sessions,
    SUM(product_view_sessions) AS product_view_sessions,
    SUM(add_to_cart_sessions) AS add_to_cart_sessions,
    SUM(checkout_sessions) AS checkout_sessions,
    SUM(purchase_sessions) AS purchase_sessions
  FROM `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_performance`
  GROUP BY event_date, device_category
)
SELECT
  COALESCE(segmented.event_date, general.event_date) AS event_date,
  COALESCE(segmented.device_category, general.device_category) AS device_category,
  segmented.sessions AS segmented_sessions,
  general.sessions AS general_sessions,
  segmented.product_view_sessions AS segmented_product_view_sessions,
  general.product_view_sessions AS general_product_view_sessions,
  segmented.add_to_cart_sessions AS segmented_add_to_cart_sessions,
  general.add_to_cart_sessions AS general_add_to_cart_sessions,
  segmented.checkout_sessions AS segmented_checkout_sessions,
  general.checkout_sessions AS general_checkout_sessions,
  segmented.purchase_sessions AS segmented_purchase_sessions,
  general.purchase_sessions AS general_purchase_sessions,
  IF(
    segmented.sessions = general.sessions
    AND segmented.product_view_sessions = general.product_view_sessions
    AND segmented.add_to_cart_sessions = general.add_to_cart_sessions
    AND segmented.checkout_sessions = general.checkout_sessions
    AND segmented.purchase_sessions = general.purchase_sessions,
    'PASS',
    'FAIL'
  ) AS status
FROM segmented
FULL OUTER JOIN general
  ON segmented.event_date IS NOT DISTINCT FROM general.event_date
 AND segmented.device_category IS NOT DISTINCT FROM general.device_category
ORDER BY event_date, device_category;
