-- Quantify purchase events versus distinct transaction IDs and canonical model rows.
-- Missing/duplicate IDs are warnings; source-to-model count mismatch is a failure.
WITH source_purchases AS (
  SELECT
    COUNT(*) AS purchase_event_rows,
    COUNTIF(transaction_id IS NULL) AS purchase_events_missing_transaction_id,
    COUNTIF(transaction_id IS NOT NULL) AS purchase_events_with_transaction_id,
    COUNT(DISTINCT transaction_id) AS distinct_source_transaction_ids
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE event_name = 'purchase'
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
model_counts AS (
  SELECT COUNT(*) AS canonical_transaction_rows
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions\`
)
SELECT
  source_purchases.*,
  duplicate_ids.duplicated_transaction_ids,
  model_counts.canonical_transaction_rows,
  IF(source_purchases.distinct_source_transaction_ids = model_counts.canonical_transaction_rows,
     'PASS', 'FAIL') AS transaction_model_status,
  IF(source_purchases.purchase_events_missing_transaction_id = 0
     AND duplicate_ids.duplicated_transaction_ids = 0,
     'PASS', 'WARN') AS identifier_quality_status
FROM source_purchases CROSS JOIN duplicate_ids CROSS JOIN model_counts;
