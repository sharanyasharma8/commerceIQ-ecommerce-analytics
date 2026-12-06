-- Grain: one identified session per primary product category observed on funnel-stage events.
-- Sessions without a category on any funnel event retain one NULL-category row.
-- Session attributes come from int_sessions, including first-user acquisition dimensions.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_intermediate.int_session_funnel_segments`
OPTIONS(description = 'One row per identified session and primary item category observed on view, cart, checkout, or purchase events; NULL categories and no-stage sessions are retained.') AS
WITH funnel_event_categories AS (
  SELECT DISTINCT
    event.event_id,
    event.user_pseudo_id,
    event.ga_session_id,
    event.event_name,
    item.item_category AS product_category
  FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events` AS event
  LEFT JOIN `YOUR_GCP_PROJECT.commerceiq_staging.stg_item_events` AS item
    ON item.event_id = event.event_id
  WHERE event.event_name IN ('view_item', 'add_to_cart', 'begin_checkout', 'purchase')
    AND event.user_pseudo_id IS NOT NULL
    AND event.ga_session_id IS NOT NULL
),
session_category_flags AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    product_category,
    LOGICAL_OR(event_name = 'view_item') AS has_view_item,
    LOGICAL_OR(event_name = 'add_to_cart') AS has_add_to_cart,
    LOGICAL_OR(event_name = 'begin_checkout') AS has_begin_checkout,
    LOGICAL_OR(event_name = 'purchase') AS has_purchase
  FROM funnel_event_categories
  GROUP BY user_pseudo_id, ga_session_id, product_category
)
SELECT
  sessions.session_date AS event_date,
  sessions.user_pseudo_id,
  sessions.ga_session_id,
  sessions.session_key,
  flags.product_category,
  sessions.device_category,
  sessions.first_user_source,
  sessions.first_user_medium,
  COALESCE(flags.has_view_item, FALSE) AS has_view_item,
  COALESCE(flags.has_add_to_cart, FALSE) AS has_add_to_cart,
  COALESCE(flags.has_begin_checkout, FALSE) AS has_begin_checkout,
  COALESCE(flags.has_purchase, FALSE) AS has_purchase
FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions` AS sessions
LEFT JOIN session_category_flags AS flags
  ON flags.user_pseudo_id = sessions.user_pseudo_id
 AND flags.ga_session_id = sessions.ga_session_id;
