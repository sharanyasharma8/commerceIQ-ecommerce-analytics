-- Exception-only validation for the segment mart logical key and session-category bridge key.
WITH duplicate_mart_keys AS (
  SELECT
    'MART_SEGMENT_KEY' AS key_type,
    TO_JSON_STRING(STRUCT(
      event_date, product_category, device_category, first_user_source, first_user_medium
    )) AS key_value,
    COUNT(*) AS duplicate_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
  GROUP BY event_date, product_category, device_category, first_user_source, first_user_medium
  HAVING COUNT(*) > 1
),
duplicate_session_category_keys AS (
  SELECT
    'SESSION_CATEGORY_KEY' AS key_type,
    TO_JSON_STRING(STRUCT(user_pseudo_id, ga_session_id, product_category)) AS key_value,
    COUNT(*) AS duplicate_rows
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
  GROUP BY user_pseudo_id, ga_session_id, product_category
  HAVING COUNT(*) > 1
)
SELECT key_type, key_value, duplicate_rows, 'FAIL' AS status
FROM duplicate_mart_keys
UNION ALL
SELECT key_type, key_value, duplicate_rows, 'FAIL' AS status
FROM duplicate_session_category_keys
ORDER BY key_type, key_value;
