-- Validate segment stage counts/rates and report actual first-user acquisition coverage.
WITH mart AS (
  SELECT *
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_funnel_segment_performance`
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
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
  UNION ALL
  SELECT
    'first_user_medium',
    COUNT(*),
    COUNTIF(first_user_medium IS NOT NULL)
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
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
