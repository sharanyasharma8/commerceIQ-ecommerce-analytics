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
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.INFORMATION_SCHEMA.COLUMNS`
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
