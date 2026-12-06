-- Grain: one row per (user_pseudo_id, ga_session_id).
-- Session date is the first event date observed for that pair in this export.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions`
OPTIONS(description = 'Identified sessions keyed by user_pseudo_id and GA4 ga_session_id.') AS
WITH session_rollup AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    MIN(event_date) AS session_date,
    MIN(event_timestamp) AS first_event_timestamp,
    MAX(event_timestamp) AS last_event_timestamp,
    COUNT(*) AS event_count,
    COUNTIF(event_name = 'view_item') AS view_item_event_count,
    COUNTIF(event_name = 'add_to_cart') AS add_to_cart_event_count,
    COUNTIF(event_name = 'begin_checkout') AS begin_checkout_event_count,
    COUNTIF(event_name = 'purchase') AS purchase_event_count,
    LOGICAL_OR(event_name = 'view_item') AS has_view_item,
    LOGICAL_OR(event_name = 'add_to_cart') AS has_add_to_cart,
    LOGICAL_OR(event_name = 'begin_checkout') AS has_begin_checkout,
    LOGICAL_OR(event_name = 'purchase') AS has_purchase,
    ARRAY_AGG(
      STRUCT(device_category, operating_system, browser,
             first_user_source, first_user_medium, first_user_campaign)
      ORDER BY event_timestamp ASC, event_id ASC
      LIMIT 1
    ) AS first_event_attributes
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
  GROUP BY user_pseudo_id, ga_session_id
)
SELECT
  user_pseudo_id,
  ga_session_id,
  CONCAT(user_pseudo_id, ':', CAST(ga_session_id AS STRING)) AS session_key,
  session_date,
  first_event_timestamp,
  last_event_timestamp,
  event_count,
  view_item_event_count,
  add_to_cart_event_count,
  begin_checkout_event_count,
  purchase_event_count,
  has_view_item,
  has_add_to_cart,
  has_begin_checkout,
  has_purchase,
  first_event_attributes[OFFSET(0)].device_category AS device_category,
  first_event_attributes[OFFSET(0)].operating_system AS operating_system,
  first_event_attributes[OFFSET(0)].browser AS browser,
  first_event_attributes[OFFSET(0)].first_user_source AS first_user_source,
  first_event_attributes[OFFSET(0)].first_user_medium AS first_user_medium,
  first_event_attributes[OFFSET(0)].first_user_campaign AS first_user_campaign
FROM session_rollup;
