-- Grain: one row per non-empty ecommerce.transaction_id.
-- Repeated purchase events sharing an ID are diagnosed; the earliest received event is canonical.
-- event_timestamp is a GA4 received timestamp. Ties are deterministically broken by event_id,
-- not treated as evidence of true device-side ordering.
CREATE OR REPLACE TABLE \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
OPTIONS(description = 'One canonical purchase row per non-empty transaction identifier.') AS
WITH purchase_events AS (
  SELECT *
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE event_name = 'purchase'
    AND transaction_id IS NOT NULL
),
ranked AS (
  SELECT
    *,
    COUNT(*) OVER (PARTITION BY transaction_id) AS purchase_event_count,
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id
      ORDER BY event_timestamp ASC, event_id ASC
    ) AS canonical_rank
  FROM purchase_events
)
SELECT
  transaction_id,
  event_id AS canonical_purchase_event_id,
  purchase_event_count,
  purchase_event_count > 1 AS duplicate_transaction_id,
  event_date AS purchase_date,
  event_timestamp AS purchase_timestamp,
  user_pseudo_id,
  user_id,
  CASE
    WHEN user_id IS NOT NULL THEN CONCAT('user_id:', user_id)
    WHEN user_pseudo_id IS NOT NULL THEN CONCAT('user_pseudo_id:', user_pseudo_id)
    ELSE NULL
  END AS customer_id,
  CASE
    WHEN user_id IS NOT NULL THEN 'user_id'
    WHEN user_pseudo_id IS NOT NULL THEN 'user_pseudo_id'
    ELSE NULL
  END AS customer_key_type,
  ga_session_id,
  IF(
    user_pseudo_id IS NULL OR ga_session_id IS NULL,
    NULL,
    TO_JSON_STRING(STRUCT(
      user_pseudo_id AS user_pseudo_id,
      ga_session_id AS ga_session_id
    ))
  ) AS session_key,
  currency,
  purchase_revenue_usd AS transaction_revenue_usd,
  purchase_revenue_local AS transaction_revenue_local,
  device_category,
  operating_system,
  browser,
  first_user_source,
  first_user_medium,
  first_user_campaign
FROM ranked
WHERE canonical_rank = 1;
