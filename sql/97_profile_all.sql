-- CommerceIQ source profiling entry point
-- Project: commerceiq-ecommerce-analytics
-- Source: bigquery-public-data.ga4_obfuscated_sample_ecommerce
--
-- Runs five existing profiling queries plus the funnel-segment source profiler.
-- Each SELECT returns its own result set. Review all seven result sets.
-- The 2020-11-01 through 2021-01-31 source window and metadata-only
-- schema inventory safeguards are preserved from the modular queries.

-- ============================================================================
-- sql/00_profiling/00_schema_inventory.sql
-- ============================================================================
-- Live root and nested-field inventory across the daily source tables.
-- Metadata-only query; it does not scan event payload values.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
),
field_inventory AS (
  SELECT
    field_path,
    data_type,
    COUNT(DISTINCT table_name) AS tables_with_field,
    MIN(table_name) AS first_table_name,
    MAX(table_name) AS last_table_name
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  GROUP BY field_path, data_type
)
SELECT
  inventory.field_path,
  inventory.data_type,
  inventory.tables_with_field,
  tables.daily_table_count,
  SAFE_DIVIDE(inventory.tables_with_field, tables.daily_table_count) AS table_coverage_rate,
  inventory.first_table_name,
  inventory.last_table_name
FROM field_inventory AS inventory
CROSS JOIN daily_tables AS tables
WHERE
  inventory.field_path IN (
    'event_date', 'event_name', 'event_timestamp', 'user_pseudo_id', 'user_id',
    'event_params', 'items', 'ecommerce.transaction_id',
    'ecommerce.purchase_revenue_in_usd', 'ecommerce.purchase_revenue',
    'ecommerce.refund_value_in_usd', 'ecommerce.refund_value',
    'device.category', 'device.operating_system', 'device.web_info.browser',
    'traffic_source.source', 'traffic_source.medium', 'traffic_source.name'
  )
  OR STARTS_WITH(inventory.field_path, 'event_params.')
  OR STARTS_WITH(inventory.field_path, 'items.')
ORDER BY inventory.field_path, inventory.data_type;

-- ============================================================================
-- sql/00_profiling/01_event_inventory.sql
-- ============================================================================
-- Event names, counts, user coverage, and observed date bounds.
-- Suffix predicate limits the scan to the documented three-month source window.
SELECT
  event_name,
  COUNT(*) AS event_count,
  COUNT(DISTINCT user_pseudo_id) AS pseudonymous_users,
  COUNT(DISTINCT event_date) AS active_dates,
  MIN(SAFE.PARSE_DATE('%Y%m%d', event_date)) AS first_event_date,
  MAX(SAFE.PARSE_DATE('%Y%m%d', event_date)) AS last_event_date
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
GROUP BY event_name
ORDER BY event_count DESC;

-- ============================================================================
-- sql/00_profiling/02_identifier_coverage.sql
-- ============================================================================
-- Actual identifier, device, acquisition, and event-level financial coverage.
WITH profiled AS (
  SELECT
    event_name,
    user_pseudo_id,
    user_id,
    (SELECT MAX(p.value.int_value) FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    ecommerce.transaction_id AS transaction_id,
    ecommerce.purchase_revenue_in_usd AS purchase_revenue_usd,
    ecommerce.purchase_revenue AS purchase_revenue_local,
    device.category AS device_category,
    device.operating_system AS operating_system,
    device.web_info.browser AS browser,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    traffic_source.name AS first_user_campaign,
    (SELECT MAX(p.value.string_value) FROM UNNEST(event_params) AS p WHERE p.key = 'page_location') AS page_location
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)
SELECT
  COUNT(*) AS event_rows,
  COUNTIF(user_pseudo_id IS NOT NULL AND user_pseudo_id != '') AS rows_with_pseudonymous_user,
  COUNTIF(user_id IS NOT NULL AND user_id != '') AS rows_with_user_id,
  COUNTIF(ga_session_id IS NOT NULL AND user_pseudo_id IS NOT NULL AND user_pseudo_id != '') AS rows_with_complete_session_key,
  COUNTIF(event_name = 'purchase') AS purchase_events,
  COUNTIF(event_name = 'purchase' AND NULLIF(TRIM(transaction_id), '') IS NOT NULL) AS purchases_with_transaction_id,
  COUNTIF(event_name = 'purchase' AND purchase_revenue_usd IS NOT NULL) AS purchases_with_usd_revenue,
  COUNTIF(event_name = 'purchase' AND purchase_revenue_local IS NOT NULL) AS purchases_with_local_revenue,
  COUNTIF(device_category IS NOT NULL) AS rows_with_device_category,
  COUNTIF(operating_system IS NOT NULL) AS rows_with_operating_system,
  COUNTIF(browser IS NOT NULL) AS rows_with_browser,
  COUNTIF(first_user_source IS NOT NULL) AS rows_with_first_user_source,
  COUNTIF(first_user_medium IS NOT NULL) AS rows_with_first_user_medium,
  COUNTIF(first_user_campaign IS NOT NULL) AS rows_with_first_user_campaign,
  COUNTIF(page_location IS NOT NULL) AS rows_with_page_location_parameter
FROM profiled;

-- ============================================================================
-- sql/00_profiling/03_nested_parameter_item_coverage.sql
-- ============================================================================
-- Event-parameter key and all item fields used by the SQL models, bounded to the sample window.
-- Parameter counts describe parameter entries, not event counts; item counts describe item rows.
WITH source_events AS (
  SELECT *
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
parameter_inventory AS (
  SELECT
    'event_parameter' AS record_type,
    parameter.key AS field_name,
    COUNT(*) AS record_count,
    COUNTIF(parameter.value.string_value IS NOT NULL) AS string_value_count,
    COUNTIF(parameter.value.int_value IS NOT NULL) AS int_value_count,
    COUNTIF(parameter.value.double_value IS NOT NULL) AS double_value_count,
    COUNTIF(parameter.value.float_value IS NOT NULL) AS float_value_count,
    0 AS non_null_item_value_count
  FROM source_events
  CROSS JOIN UNNEST(event_params) AS parameter
  GROUP BY field_name
),
item_rows AS (
  SELECT item.*
  FROM source_events
  CROSS JOIN UNNEST(items) AS item
),
item_inventory AS (
  SELECT 'item_field' AS record_type, 'item_id' AS field_name, COUNT(*) AS record_count,
         COUNTIF(NULLIF(TRIM(item_id), '') IS NOT NULL) AS string_value_count,
         0 AS int_value_count, 0 AS double_value_count, 0 AS float_value_count,
         COUNTIF(NULLIF(TRIM(item_id), '') IS NOT NULL) AS non_null_item_value_count
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_name', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_name), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_name), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_brand', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_brand), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_brand), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_category', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_category), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_category), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_variant', COUNT(*),
         COUNTIF(NULLIF(TRIM(item_variant), '') IS NOT NULL), 0, 0, 0,
         COUNTIF(NULLIF(TRIM(item_variant), '') IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'price', COUNT(*), 0, 0, 0, 0,
         COUNTIF(price IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'price_in_usd', COUNT(*), 0, 0, 0, 0,
         COUNTIF(price_in_usd IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'quantity', COUNT(*), 0, 0, 0, 0,
         COUNTIF(quantity IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'item_field', 'item_revenue_in_usd', COUNT(*), 0, 0, 0, 0,
         COUNTIF(item_revenue_in_usd IS NOT NULL)
  FROM item_rows
)
SELECT
  record_type, field_name, record_count, string_value_count, int_value_count,
  double_value_count, float_value_count, non_null_item_value_count
FROM parameter_inventory
UNION ALL
SELECT
  record_type, field_name, record_count, string_value_count, int_value_count,
  double_value_count, float_value_count, non_null_item_value_count
FROM item_inventory
ORDER BY record_type, field_name;

-- ============================================================================
-- sql/00_profiling/04_source_duplicate_rows.sql
-- ============================================================================
-- Find exact duplicate source records within the sample window.
-- Exact duplicate rows are indistinguishable because this export sample does not
-- expose a universal source event primary key.
WITH source_rows AS (
  SELECT
    _TABLE_SUFFIX AS source_table_suffix,
    TO_JSON_STRING(event_row) AS source_record_json
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event_row
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
duplicate_groups AS (
  SELECT
    source_table_suffix,
    source_record_json,
    COUNT(*) AS duplicate_rows
  FROM source_rows
  GROUP BY source_table_suffix, source_record_json
  HAVING COUNT(*) > 1
)
SELECT
  source_table_suffix,
  COUNT(*) AS duplicate_groups,
  SUM(duplicate_rows - 1) AS excess_source_rows
FROM duplicate_groups
GROUP BY source_table_suffix
ORDER BY source_table_suffix;

-- sql/00_profiling/05_funnel_segment_source_coverage.sql
-- Profile category, device, and traffic-source field availability and value coverage.
-- Result set 1 is metadata-only. Result set 2 scans only the fixed sample window.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES`
  WHERE REGEXP_EXTRACT(table_name, r'^events_([0-9]{8})
),
field_inventory AS (
  SELECT
    field_path,
    data_type,
    COUNT(DISTINCT table_name) AS tables_with_field
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  GROUP BY field_path, data_type
)
SELECT
  field_inventory.field_path,
  field_inventory.data_type,
  field_inventory.tables_with_field,
  daily_tables.daily_table_count,
  SAFE_DIVIDE(field_inventory.tables_with_field, daily_tables.daily_table_count) AS table_coverage_rate,
  CASE
    WHEN STARTS_WITH(field_inventory.field_path, 'items.item_category') THEN 'ITEM_CATEGORY'
    WHEN STARTS_WITH(field_inventory.field_path, 'device.') THEN 'DEVICE'
    WHEN STARTS_WITH(field_inventory.field_path, 'traffic_source.') THEN 'FIRST_USER_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'collected_traffic_source.') THEN 'EVENT_LEVEL_COLLECTED_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'session_traffic_source_last_click.') THEN 'SESSION_LAST_CLICK_ACQUISITION'
    ELSE 'OTHER'
  END AS field_scope
FROM field_inventory
CROSS JOIN daily_tables
WHERE
  STARTS_WITH(field_inventory.field_path, 'items.item_category')
  OR field_inventory.field_path IN (
    'device.category',
    'device.operating_system',
    'device.web_info.browser',
    'traffic_source.source',
    'traffic_source.medium',
    'traffic_source.name',
    'collected_traffic_source.manual_source',
    'collected_traffic_source.manual_medium',
    'session_traffic_source_last_click.cross_channel_campaign.source',
    'session_traffic_source_last_click.cross_channel_campaign.medium',
    'session_traffic_source_last_click.manual_campaign.source',
    'session_traffic_source_last_click.manual_campaign.medium'
  )
ORDER BY field_scope, field_inventory.field_path;

WITH event_rows AS (
  SELECT
    device.category AS device_category,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'source') AS event_parameter_source,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'medium') AS event_parameter_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
              '$.collected_traffic_source.manual_source')), '') AS collected_event_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.collected_traffic_source.manual_medium') AS collected_event_medium,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.source') AS session_last_click_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.medium') AS session_last_click_medium
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS src
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
item_rows AS (
  SELECT
    item.item_category,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category2')), '') AS item_category2,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category3')), '') AS item_category3,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category4')), '') AS item_category4,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category5')), '') AS item_category5
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event
  CROSS JOIN UNNEST(src.items) AS item
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
coverage AS (
  SELECT 'device.category' AS field_name, COUNT(*) AS total_rows,
         COUNTIF(device_category IS NOT NULL) AS non_null_rows
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.source (first-user)', COUNT(*), COUNTIF(first_user_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.medium (first-user)', COUNT(*), COUNTIF(first_user_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.source (event-level value)', COUNT(*), COUNTIF(event_parameter_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.medium (event-level value)', COUNT(*), COUNTIF(event_parameter_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_source (event-level)', COUNT(*), COUNTIF(collected_event_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_medium (event-level)', COUNT(*), COUNTIF(collected_event_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.source', COUNT(*),
         COUNTIF(session_last_click_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.medium', COUNT(*),
         COUNTIF(session_last_click_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.manual_campaign.source', COUNT(*),
         COUNTIF(session_manual_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.manual_campaign.medium', COUNT(*),
         COUNTIF(session_manual_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'items.item_category (primary category)', COUNT(*), COUNTIF(item_category IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category2', COUNT(*), COUNTIF(item_category2 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category3', COUNT(*), COUNTIF(item_category3 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category4', COUNT(*), COUNTIF(item_category4 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category5', COUNT(*), COUNTIF(item_category5 IS NOT NULL)
  FROM item_rows
)
SELECT
  field_name,
  total_rows,
  non_null_rows,
  total_rows - non_null_rows AS null_rows,
  SAFE_DIVIDE(non_null_rows, total_rows) AS non_null_coverage_rate
FROM coverage
ORDER BY field_name;
) BETWEEN '20201101' AND '20210131'
),
field_inventory AS (
  SELECT
    field_path,
    data_type,
    COUNT(DISTINCT table_name) AS tables_with_field
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
  WHERE REGEXP_EXTRACT(table_name, r'^events_([0-9]{8})
  GROUP BY field_path, data_type
)
SELECT
  field_inventory.field_path,
  field_inventory.data_type,
  field_inventory.tables_with_field,
  daily_tables.daily_table_count,
  SAFE_DIVIDE(field_inventory.tables_with_field, daily_tables.daily_table_count) AS table_coverage_rate,
  CASE
    WHEN STARTS_WITH(field_inventory.field_path, 'items.item_category') THEN 'ITEM_CATEGORY'
    WHEN STARTS_WITH(field_inventory.field_path, 'device.') THEN 'DEVICE'
    WHEN STARTS_WITH(field_inventory.field_path, 'traffic_source.') THEN 'FIRST_USER_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'collected_traffic_source.') THEN 'EVENT_LEVEL_COLLECTED_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'session_traffic_source_last_click.') THEN 'SESSION_LAST_CLICK_ACQUISITION'
    ELSE 'OTHER'
  END AS field_scope
FROM field_inventory
CROSS JOIN daily_tables
WHERE
  STARTS_WITH(field_inventory.field_path, 'items.item_category')
  OR field_inventory.field_path IN (
    'device.category',
    'device.operating_system',
    'device.web_info.browser',
    'traffic_source.source',
    'traffic_source.medium',
    'traffic_source.name',
    'collected_traffic_source.manual_source',
    'collected_traffic_source.manual_medium',
    'session_traffic_source_last_click.cross_channel_campaign.source',
    'session_traffic_source_last_click.cross_channel_campaign.medium',
    'session_traffic_source_last_click.manual_campaign.medium'
  )
ORDER BY field_scope, field_inventory.field_path;

WITH event_rows AS (
  SELECT
    device.category AS device_category,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'source') AS event_parameter_source,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'medium') AS event_parameter_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
              '$.collected_traffic_source.manual_source')), '') AS collected_event_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.collected_traffic_source.manual_medium') AS collected_event_medium,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.source') AS session_last_click_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.medium') AS session_last_click_medium
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS src
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
item_rows AS (
  SELECT
    item.item_category,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category2')), '') AS item_category2,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category3')), '') AS item_category3,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category4')), '') AS item_category4,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category5')), '') AS item_category5
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event
  CROSS JOIN UNNEST(src.items) AS item
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
coverage AS (
  SELECT 'device.category' AS field_name, COUNT(*) AS total_rows,
         COUNTIF(device_category IS NOT NULL) AS non_null_rows
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.source (first-user)', COUNT(*), COUNTIF(first_user_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.medium (first-user)', COUNT(*), COUNTIF(first_user_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.source (event-level value)', COUNT(*), COUNTIF(event_parameter_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.medium (event-level value)', COUNT(*), COUNTIF(event_parameter_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_source (event-level)', COUNT(*), COUNTIF(collected_event_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_medium (event-level)', COUNT(*), COUNTIF(collected_event_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.source', COUNT(*),
         COUNTIF(session_last_click_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.medium', COUNT(*),
         COUNTIF(session_last_click_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'items.item_category (primary category)', COUNT(*), COUNTIF(item_category IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category2', COUNT(*), COUNTIF(item_category2 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category3', COUNT(*), COUNTIF(item_category3 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category4', COUNT(*), COUNTIF(item_category4 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category5', COUNT(*), COUNTIF(item_category5 IS NOT NULL)
  FROM item_rows
)
SELECT
  field_name,
  total_rows,
  non_null_rows,
  total_rows - non_null_rows AS null_rows,
  SAFE_DIVIDE(non_null_rows, total_rows) AS non_null_coverage_rate
FROM coverage
ORDER BY field_name;
) BETWEEN '20201101' AND '20210131'
  GROUP BY field_path, data_type
)
SELECT
  field_inventory.field_path,
  field_inventory.data_type,
  field_inventory.tables_with_field,
  daily_tables.daily_table_count,
  SAFE_DIVIDE(field_inventory.tables_with_field, daily_tables.daily_table_count) AS table_coverage_rate,
  CASE
    WHEN STARTS_WITH(field_inventory.field_path, 'items.item_category') THEN 'ITEM_CATEGORY'
    WHEN STARTS_WITH(field_inventory.field_path, 'device.') THEN 'DEVICE'
    WHEN STARTS_WITH(field_inventory.field_path, 'traffic_source.') THEN 'FIRST_USER_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'collected_traffic_source.') THEN 'EVENT_LEVEL_COLLECTED_ACQUISITION'
    WHEN STARTS_WITH(field_inventory.field_path, 'session_traffic_source_last_click.') THEN 'SESSION_LAST_CLICK_ACQUISITION'
    ELSE 'OTHER'
  END AS field_scope
FROM field_inventory
CROSS JOIN daily_tables
WHERE
  STARTS_WITH(field_inventory.field_path, 'items.item_category')
  OR field_inventory.field_path IN (
    'device.category',
    'device.operating_system',
    'device.web_info.browser',
    'traffic_source.source',
    'traffic_source.medium',
    'traffic_source.name',
    'collected_traffic_source.manual_source',
    'collected_traffic_source.manual_medium',
    'session_traffic_source_last_click.cross_channel_campaign.source',
    'session_traffic_source_last_click.cross_channel_campaign.medium',
    'session_traffic_source_last_click.manual_campaign.medium'
  )
ORDER BY field_scope, field_inventory.field_path;

WITH event_rows AS (
  SELECT
    device.category AS device_category,
    traffic_source.source AS first_user_source,
    traffic_source.medium AS first_user_medium,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'source') AS event_parameter_source,
    (SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
     FROM UNNEST(event_params) AS parameter
     WHERE parameter.key = 'medium') AS event_parameter_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
              '$.collected_traffic_source.manual_source')), '') AS collected_event_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.collected_traffic_source.manual_medium') AS collected_event_medium,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.source') AS session_last_click_source,
    JSON_VALUE(TO_JSON_STRING(event),
              '$.session_traffic_source_last_click.cross_channel_campaign.medium') AS session_last_click_medium
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS src
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
item_rows AS (
  SELECT
    item.item_category,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category2')), '') AS item_category2,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category3')), '') AS item_category3,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category4')), '') AS item_category4,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category5')), '') AS item_category5
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event
  CROSS JOIN UNNEST(src.items) AS item
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
coverage AS (
  SELECT 'device.category' AS field_name, COUNT(*) AS total_rows,
         COUNTIF(device_category IS NOT NULL) AS non_null_rows
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.source (first-user)', COUNT(*), COUNTIF(first_user_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.medium (first-user)', COUNT(*), COUNTIF(first_user_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.source (event-level value)', COUNT(*), COUNTIF(event_parameter_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.medium (event-level value)', COUNT(*), COUNTIF(event_parameter_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_source (event-level)', COUNT(*), COUNTIF(collected_event_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'collected_traffic_source.manual_medium (event-level)', COUNT(*), COUNTIF(collected_event_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.source', COUNT(*),
         COUNTIF(session_last_click_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'session_traffic_source_last_click.cross_channel_campaign.medium', COUNT(*),
         COUNTIF(session_last_click_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'items.item_category (primary category)', COUNT(*), COUNTIF(item_category IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category2', COUNT(*), COUNTIF(item_category2 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category3', COUNT(*), COUNTIF(item_category3 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category4', COUNT(*), COUNTIF(item_category4 IS NOT NULL)
  FROM item_rows
  UNION ALL
  SELECT 'items.item_category5', COUNT(*), COUNTIF(item_category5 IS NOT NULL)
  FROM item_rows
)
SELECT
  field_name,
  total_rows,
  non_null_rows,
  total_rows - non_null_rows AS null_rows,
  SAFE_DIVIDE(non_null_rows, total_rows) AS non_null_coverage_rate
FROM coverage
ORDER BY field_name;
