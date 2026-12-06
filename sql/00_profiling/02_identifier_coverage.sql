-- Actual identifier, device, acquisition, and event-level financial coverage.
WITH profiled AS (
  SELECT
    event_name,
    user_pseudo_id,
    user_id,
    (SELECT MAX(p.value.int_value) FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    ecommerce.transaction_id AS transaction_id,
    ecommerce.purchase_revenue_in_usd AS purchase_revenue_usd,
    ecommerce.purchase_revenue AS purchase_revenue_local,
    device.category AS device_category,
    device.operating_system AS operating_system,
    device.web_info.browser AS browser,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    traffic_source.name AS first_user_campaign,
    (SELECT MAX(p.value.string_value) FROM UNNEST(event_params) AS p WHERE p.key = 'page_location') AS page_location
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)
SELECT
  COUNT(*) AS event_rows,
  COUNTIF(user_pseudo_id IS NOT NULL AND user_pseudo_id != '') AS rows_with_pseudonymous_user,
  COUNTIF(user_id IS NOT NULL AND user_id != '') AS rows_with_user_id,
  COUNTIF(ga_session_id IS NOT NULL AND user_pseudo_id IS NOT NULL AND user_pseudo_id != '') AS rows_with_complete_session_key,
  COUNTIF(event_name = 'purchase') AS purchase_events,
  COUNTIF(event_name = 'purchase' AND NULLIF(TRIM(transaction_id), '') IS NOT NULL) AS purchases_with_transaction_id,
  COUNTIF(event_name = 'purchase' AND purchase_revenue_usd IS NOT NULL) AS purchases_with_usd_revenue,
  COUNTIF(event_name = 'purchase' AND purchase_revenue_local IS NOT NULL) AS purchases_with_local_revenue,
  COUNTIF(device_category IS NOT NULL) AS rows_with_device_category,
  COUNTIF(operating_system IS NOT NULL) AS rows_with_operating_system,
  COUNTIF(browser IS NOT NULL) AS rows_with_browser,
  COUNTIF(first_user_source IS NOT NULL) AS rows_with_first_user_source,
  COUNTIF(first_user_medium IS NOT NULL) AS rows_with_first_user_medium,
  COUNTIF(first_user_campaign IS NOT NULL) AS rows_with_first_user_campaign,
  COUNTIF(page_location IS NOT NULL) AS rows_with_page_location_parameter
FROM profiled;
