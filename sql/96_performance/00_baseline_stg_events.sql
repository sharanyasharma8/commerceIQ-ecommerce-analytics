-- Baseline implementation retained for a reproducible comparison with stg_events.sql.
-- Uses the same configured raw-source view, source window and output columns.
-- This intentionally keeps the original full-row duplicate partition and
-- separate nested event-parameter scans. It writes to a separate table so
-- the baseline and optimized outputs can coexist for parity and benchmarks.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_staging.stg_events_baseline`
OPTIONS(description = 'Unoptimized baseline copy of event staging for query-performance comparison.') AS
WITH source_rows AS (
  SELECT source_table_suffix, source_record
  FROM `YOUR_GCP_PROJECT.commerceiq_raw.ga4_events_source`
  WHERE source_table_suffix BETWEEN '20201101' AND '20210131'
),
serialized AS (
  SELECT source_table_suffix, source_record, TO_JSON_STRING(source_record) AS source_record_json
  FROM source_rows
),
ranked AS (
  SELECT
    *,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint,
    ROW_NUMBER() OVER (
      PARTITION BY source_table_suffix, source_record_json
      ORDER BY source_record.event_timestamp, source_record.event_name
    ) AS duplicate_ordinal
  FROM serialized
)
SELECT
  TO_HEX(SHA256(CONCAT(event_fingerprint, '|', CAST(duplicate_ordinal AS STRING)))) AS event_id,
  event_fingerprint,
  duplicate_ordinal,
  source_table_suffix,
  SAFE.PARSE_DATE('%Y%m%d', source_record.event_date) AS event_date,
  source_record.event_timestamp AS event_timestamp_micros,
  TIMESTAMP_MICROS(source_record.event_timestamp) AS event_timestamp,
  source_record.event_name,
  NULLIF(TRIM(source_record.user_pseudo_id), '') AS user_pseudo_id,
  NULLIF(TRIM(source_record.user_id), '') AS user_id,
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'ga_session_number') AS ga_session_number,
  (SELECT MAX(p.value.int_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'engagement_time_msec') AS engagement_time_msec,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_location') AS page_location,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_title') AS page_title,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'page_referrer') AS page_referrer,
  (SELECT MAX(p.value.string_value) FROM UNNEST(source_record.event_params) AS p WHERE p.key = 'currency') AS currency,
  NULLIF(TRIM(source_record.ecommerce.transaction_id), '') AS transaction_id,
  SAFE_CAST(source_record.ecommerce.total_item_quantity AS INT64) AS total_item_quantity,
  SAFE_CAST(source_record.ecommerce.purchase_revenue_in_usd AS NUMERIC) AS purchase_revenue_usd,
  SAFE_CAST(source_record.ecommerce.purchase_revenue AS NUMERIC) AS purchase_revenue_local,
  SAFE_CAST(source_record.ecommerce.refund_value_in_usd AS NUMERIC) AS refund_value_usd,
  SAFE_CAST(source_record.ecommerce.refund_value AS NUMERIC) AS refund_value_local,
  source_record.device.category AS device_category,
  source_record.device.operating_system AS operating_system,
  source_record.device.web_info.browser AS browser,
  source_record.traffic_source.source AS first_user_source,
  source_record.traffic_source.medium AS first_user_medium,
  source_record.traffic_source.name AS first_user_campaign,
  source_record.items AS source_items,
  ARRAY_LENGTH(source_record.items) AS item_count
FROM ranked;
