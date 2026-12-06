-- Independently compare raw-source canonical transaction revenue, int_transactions,
-- and daily mart revenue. The source-side event surrogate and tie-break rule mirror
-- staging so duplicate timestamps produce the same canonical event selection.
WITH source_rows AS (
  SELECT _TABLE_SUFFIX AS source_table_suffix, t AS source_record,
         TO_JSON_STRING(t) AS source_record_json
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS t
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
source_ranked AS (
  SELECT
    *,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY source_table_suffix, source_record_json
      ORDER BY source_record.event_timestamp, source_record.event_name
    ) AS duplicate_ordinal
  FROM source_rows
),
source_purchase_events AS (
  SELECT
    TO_HEX(SHA256(CONCAT(event_fingerprint, '|', CAST(duplicate_ordinal AS STRING)))) AS event_id,
    source_record.event_timestamp AS event_timestamp,
    NULLIF(TRIM(source_record.ecommerce.transaction_id), '') AS transaction_id,
    SAFE_CAST(source_record.ecommerce.purchase_revenue_in_usd AS NUMERIC) AS revenue_usd
  FROM source_ranked
  WHERE source_record.event_name = 'purchase'
    AND NULLIF(TRIM(source_record.ecommerce.transaction_id), '') IS NOT NULL
),
source_canonical AS (
  SELECT
    transaction_id,
    ARRAY_AGG(STRUCT(event_timestamp, event_id, revenue_usd)
              ORDER BY event_timestamp ASC, event_id ASC LIMIT 1)[OFFSET(0)] AS canonical
  FROM source_purchase_events
  GROUP BY transaction_id
),
source_total AS (
  SELECT SUM(canonical.revenue_usd) AS revenue_usd FROM source_canonical
),
model_total AS (
  SELECT SUM(transaction_revenue_usd) AS revenue_usd
  FROM `YOUR_GCP_PROJECT.commerceiq_intermediate.int_transactions`
),
mart_total AS (
  SELECT SUM(gross_revenue_usd) AS revenue_usd
  FROM `YOUR_GCP_PROJECT.commerceiq_marts.mart_daily_kpis`
)
SELECT
  source_total.revenue_usd AS source_revenue_usd,
  model_total.revenue_usd AS transaction_model_revenue_usd,
  mart_total.revenue_usd AS daily_mart_revenue_usd,
  ABS(COALESCE(source_total.revenue_usd, 0) - COALESCE(model_total.revenue_usd, 0)) AS source_model_difference_usd,
  ABS(COALESCE(model_total.revenue_usd, 0) - COALESCE(mart_total.revenue_usd, 0)) AS model_mart_difference_usd,
  IF(
    ABS(COALESCE(source_total.revenue_usd, 0) - COALESCE(model_total.revenue_usd, 0)) <= 0.01
    AND ABS(COALESCE(model_total.revenue_usd, 0) - COALESCE(mart_total.revenue_usd, 0)) <= 0.01,
    'PASS', 'FAIL'
  ) AS status
FROM source_total CROSS JOIN model_total CROSS JOIN mart_total;
