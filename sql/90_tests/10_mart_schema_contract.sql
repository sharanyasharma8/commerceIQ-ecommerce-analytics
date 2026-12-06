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
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.INFORMATION_SCHEMA.COLUMNS`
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
