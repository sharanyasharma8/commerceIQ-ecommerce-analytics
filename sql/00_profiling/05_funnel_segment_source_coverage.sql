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
