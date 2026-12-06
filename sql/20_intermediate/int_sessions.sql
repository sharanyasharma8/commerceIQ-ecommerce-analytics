-- Grain: one row per (user_pseudo_id, ga_session_id).
-- The pair of columns is the key; session_key is a JSON-encoded representation of the pair.
-- Session date is the first source event_date observed for the pair in the sample window.
-- Event ordering uses event_timestamp only. Equal timestamps are ambiguous: this sample
-- does not expose GA4 batch_page_id/batch_ordering_id/batch_event_index ordering fields.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
OPTIONS(description = 'Identified sessions keyed by user_pseudo_id and GA4 ga_session_id; stage timestamps support order diagnostics only.') AS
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
    MIN(IF(event_name = 'view_item', event_timestamp, NULL)) AS first_view_item_timestamp,
    MIN(IF(event_name = 'add_to_cart', event_timestamp, NULL)) AS first_add_to_cart_timestamp,
    MIN(IF(event_name = 'begin_checkout', event_timestamp, NULL)) AS first_begin_checkout_timestamp,
    MIN(IF(event_name = 'purchase', event_timestamp, NULL)) AS first_purchase_timestamp,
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
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
  GROUP BY user_pseudo_id, ga_session_id
)
SELECT
  user_pseudo_id,
  ga_session_id,
  TO_JSON_STRING(STRUCT(
    user_pseudo_id AS user_pseudo_id,
    ga_session_id AS ga_session_id
  )) AS session_key,
  session_date,
  first_event_timestamp,
  last_event_timestamp,
  event_count,
  view_item_event_count,
  add_to_cart_event_count,
  begin_checkout_event_count,
  purchase_event_count,
  first_view_item_timestamp,
  first_add_to_cart_timestamp,
  first_begin_checkout_timestamp,
  first_purchase_timestamp,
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
