-- Validate source category attribution and preservation of NULL product-category segments.
WITH source_categories AS (
  SELECT DISTINCT item.item_category AS product_category
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events` AS event
  JOIN `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events` AS item
    ON item.event_id = event.event_id
  WHERE event.event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND item.item_category IS NOT NULL
),
mart_categories AS (
  SELECT DISTINCT product_category
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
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
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  WHERE product_category IS NULL
  GROUP BY event_date, device_category, first_user_source, first_user_medium
),
actual_null_segments AS (
  SELECT
    TO_JSON_STRING(STRUCT(event_date, device_category, first_user_source, first_user_medium)) AS segment_key,
    sessions AS session_category_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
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
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  WHERE product_category IS NULL
  UNION ALL
  SELECT 'device_category', COUNT(*)
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  WHERE device_category IS NULL
  UNION ALL
  SELECT 'first_user_source', COUNT(*)
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  WHERE first_user_source IS NULL
  UNION ALL
  SELECT 'first_user_medium', COUNT(*)
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  WHERE first_user_medium IS NULL
),
actual_null_dimensions AS (
  SELECT 'product_category' AS dimension_name, COALESCE(SUM(sessions), 0) AS actual_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
  WHERE product_category IS NULL
  UNION ALL
  SELECT 'device_category', COALESCE(SUM(sessions), 0)
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
  WHERE device_category IS NULL
  UNION ALL
  SELECT 'first_user_source', COALESCE(SUM(sessions), 0)
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
  WHERE first_user_source IS NULL
  UNION ALL
  SELECT 'first_user_medium', COALESCE(SUM(sessions), 0)
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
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
