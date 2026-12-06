-- Quantify purchase events versus distinct transaction IDs and reconcile exact ID sets.
-- Missing/duplicate IDs are warnings; any set mismatch or duplicate model key fails.
WITH source_purchases AS (
  SELECT
    COUNT(*) AS purchase_event_rows,
    COUNTIF(transaction_id IS NULL) AS purchase_events_missing_transaction_id,
    COUNTIF(transaction_id IS NOT NULL) AS purchase_events_with_transaction_id,
    COUNT(DISTINCT transaction_id) AS distinct_source_transaction_ids
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE event_name = 'purchase'
),
source_ids AS (
  SELECT DISTINCT transaction_id
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE event_name = 'purchase' AND transaction_id IS NOT NULL
),
model_ids AS (
  SELECT transaction_id
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
),
source_only AS (
  SELECT transaction_id FROM source_ids
  EXCEPT DISTINCT
  SELECT transaction_id FROM model_ids
),
model_only AS (
  SELECT transaction_id FROM model_ids
  EXCEPT DISTINCT
  SELECT transaction_id FROM source_ids
),
duplicate_ids AS (
  SELECT COUNT(*) AS duplicated_transaction_ids
  FROM (
    SELECT transaction_id
    FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
    WHERE event_name = 'purchase' AND transaction_id IS NOT NULL
    GROUP BY transaction_id
    HAVING COUNT(*) > 1
  )
),
model_duplicates AS (
  SELECT COUNT(*) AS duplicate_model_transaction_ids
  FROM (
    SELECT transaction_id
    FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
    GROUP BY transaction_id
    HAVING COUNT(*) > 1
  )
),
model_counts AS (
  SELECT COUNT(*) AS canonical_transaction_rows
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
)
SELECT
  source_purchases.*,
  duplicate_ids.duplicated_transaction_ids,
  model_counts.canonical_transaction_rows,
  model_duplicates.duplicate_model_transaction_ids,
  (SELECT COUNT(*) FROM source_only) AS source_ids_missing_from_model,
  (SELECT COUNT(*) FROM model_only) AS unexpected_model_ids,
  IF(
    (SELECT COUNT(*) FROM source_only) = 0
    AND (SELECT COUNT(*) FROM model_only) = 0
    AND model_duplicates.duplicate_model_transaction_ids = 0
    AND source_purchases.distinct_source_transaction_ids = model_counts.canonical_transaction_rows,
    'PASS', 'FAIL'
  ) AS transaction_model_status,
  IF(
    source_purchases.purchase_events_missing_transaction_id = 0
    AND duplicate_ids.duplicated_transaction_ids = 0,
    'PASS', 'WARN'
  ) AS identifier_quality_status
FROM source_purchases
CROSS JOIN duplicate_ids
CROSS JOIN model_duplicates
CROSS JOIN model_counts;
