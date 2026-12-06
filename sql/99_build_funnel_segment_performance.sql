-- Focused additive funnel-segmentation build for the existing materialized warehouse.
-- Project: commerceiq-ecommerce-analytics
-- Source: existing commerceiq_staging and commerceiq_intermediate tables.
-- Run in BigQuery Studio using GoogleSQL and the existing US dataset location.
-- This script creates only the new session-category bridge and new funnel segment mart.
-- It does not rebuild the 13 existing warehouse tables.

-- -----------------------------------------------------------------------------
-- sql/20_intermediate/int_session_funnel_segments.sql
-- -----------------------------------------------------------------------------
-- Grain: one identified session per primary product category observed on funnel-stage events.
-- Sessions without a category on any funnel event retain one NULL-category row.
-- Session attributes come from int_sessions, including first-user acquisition dimensions.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
OPTIONS(description = 'One row per identified session and primary item category observed on view, cart, checkout, or purchase events; NULL categories and no-stage sessions are retained.') AS
WITH funnel_event_categories AS (
  SELECT DISTINCT
    event.event_id,
    event.user_pseudo_id,
    event.ga_session_id,
    event.event_name,
    item.item_category AS product_category
  FROM `commerceiq-ecommerce-analytics.commerceiq_staging.stg_events` AS event
  LEFT JOIN `commerceiq-ecommerce-analytics.commerceiq_staging.stg_item_events` AS item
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
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_sessions` AS sessions
LEFT JOIN session_category_flags AS flags
  ON flags.user_pseudo_id = sessions.user_pseudo_id
 AND flags.ga_session_id = sessions.ga_session_id;

-- -----------------------------------------------------------------------------
-- sql/30_marts/mart_funnel_segment_performance.sql
-- -----------------------------------------------------------------------------
-- Grain: one row per event_date, primary product category, device category,
-- and first-user source/medium. Counts are distinct session-category reach.
-- A session can be represented in more than one category; category totals are not additive.
CREATE OR REPLACE TABLE `commerceiq-ecommerce-analytics.commerceiq_marts.mart_funnel_segment_performance`
OPTIONS(description = 'Funnel stage reach by session date, primary item category, device category, and first-user source and medium; category rows are not additive across categories.') AS
SELECT
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium,
  COUNT(*) AS sessions,
  COUNTIF(has_view_item) AS product_view_sessions,
  COUNTIF(has_add_to_cart) AS add_to_cart_sessions,
  COUNTIF(has_begin_checkout) AS checkout_sessions,
  COUNTIF(has_purchase) AS purchase_sessions,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_add_to_cart) AS NUMERIC),
    CAST(COUNTIF(has_view_item) AS NUMERIC)
  ) AS view_to_cart_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_begin_checkout) AS NUMERIC),
    CAST(COUNTIF(has_add_to_cart) AS NUMERIC)
  ) AS cart_to_checkout_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_purchase) AS NUMERIC),
    CAST(COUNTIF(has_begin_checkout) AS NUMERIC)
  ) AS checkout_to_purchase_rate,
  SAFE_DIVIDE(
    CAST(COUNTIF(has_purchase) AS NUMERIC),
    CAST(COUNT(*) AS NUMERIC)
  ) AS session_purchase_conversion_rate
FROM `commerceiq-ecommerce-analytics.commerceiq_intermediate.int_session_funnel_segments`
GROUP BY
  event_date,
  product_category,
  device_category,
  first_user_source,
  first_user_medium;
