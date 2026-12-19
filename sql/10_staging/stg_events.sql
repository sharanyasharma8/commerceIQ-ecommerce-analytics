-- Grain: one row per source GA4 event row, including exact duplicates.
-- event_id is a deterministic analytical surrogate, not a GA4 source primary key.
-- The source view defaults to the public wildcard table and can be switched to the
-- GCS-backed Parquet external table by scripts/land_ga4_source_to_gcs.py.
-- Partitioning supports event-date pruning; clustering supports common event/session filters.
CREATE OR REPLACE TABLE `YOUR_GCP_PROJECT.commerceiq_staging.stg_events`
PARTITION BY event_date
CLUSTER BY event_name, user_pseudo_id, ga_session_id
OPTIONS(description = 'One row per source GA4 event; raw items retained as an array and event revenue retained at event grain.') AS
WITH source_rows AS (
  SELECT source_table_suffix, source_record
  FROM `YOUR_GCP_PROJECT.commerceiq_raw.ga4_events_source`
  WHERE source_table_suffix BETWEEN '20201101' AND '20210131'
),
serialized AS (
  SELECT
    source_table_suffix,
    source_record,
    TO_JSON_STRING(source_record) AS source_record_json
  FROM source_rows
),
hashed AS (
  SELECT
    source_table_suffix,
    source_record,
    TO_HEX(SHA256(CONCAT(source_table_suffix, '|', source_record_json))) AS event_fingerprint
  FROM serialized
),
deduplicated AS (
  -- SHA-256 keeps the shuffle/grouping key compact instead of carrying the full
  -- serialized GA4 row through the duplicate grouping operation.
  SELECT
    source_table_suffix,
    event_fingerprint,
    ANY_VALUE(source_record) AS source_record,
    COUNT(*) AS duplicate_count
  FROM hashed
  GROUP BY source_table_suffix, event_fingerprint
),
expanded AS (
  -- Recreate one row per source duplicate with stable ordinals after grouping.
  SELECT
    source_table_suffix,
    event_fingerprint,
    duplicate_ordinal,
    source_record
  FROM deduplicated
  CROSS JOIN UNNEST(GENERATE_ARRAY(1, duplicate_count)) AS duplicate_ordinal
),
parameterized AS (
  -- Extract all required GA4 event parameters in one correlated array aggregation.
  SELECT
    source_table_suffix,
    event_fingerprint,
    duplicate_ordinal,
    source_record,
    (
      SELECT AS STRUCT
        MAX(IF(p.key = 'ga_session_id', p.value.int_value, NULL)) AS ga_session_id,
        MAX(IF(p.key = 'ga_session_number', p.value.int_value, NULL)) AS ga_session_number,
        MAX(IF(p.key = 'engagement_time_msec', p.value.int_value, NULL)) AS engagement_time_msec,
        MAX(IF(p.key = 'page_location', p.value.string_value, NULL)) AS page_location,
        MAX(IF(p.key = 'page_title', p.value.string_value, NULL)) AS page_title,
        MAX(IF(p.key = 'page_referrer', p.value.string_value, NULL)) AS page_referrer,
        MAX(IF(p.key = 'currency', p.value.string_value, NULL)) AS currency
      FROM UNNEST(source_record.event_params) AS p
    ) AS event_parameters
  FROM expanded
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
  event_parameters.ga_session_id AS ga_session_id,
  event_parameters.ga_session_number AS ga_session_number,
  event_parameters.engagement_time_msec AS engagement_time_msec,
  event_parameters.page_location AS page_location,
  event_parameters.page_title AS page_title,
  event_parameters.page_referrer AS page_referrer,
  event_parameters.currency AS currency,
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
FROM parameterized;
