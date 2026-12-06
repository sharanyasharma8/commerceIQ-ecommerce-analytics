-- Failure condition: any transaction_id appears on multiple purchase events.
SELECT
  transaction_id,
  COUNT(*) AS purchase_event_count,
  COUNT(DISTINCT user_pseudo_id) AS distinct_pseudonymous_users,
  MIN(event_timestamp) AS first_purchase_event,
  MAX(event_timestamp) AS last_purchase_event,
  'FAIL' AS status
FROM `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
WHERE event_name = 'purchase'
  AND transaction_id IS NOT NULL
GROUP BY transaction_id
HAVING COUNT(*) > 1
ORDER BY purchase_event_count DESC, transaction_id;
