-- Profile category, device, and traffic-source field availability and value coverage.
-- Result set 1 is metadata-only and restricted to the documented sample tables.
-- Result set 2 measures values on event/item rows in the fixed sample window.
WITH daily_tables AS (
  SELECT COUNT(DISTINCT table_name) AS daily_table_count
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.TABLES\`
  WHERE REGEXP_EXTRACT(table_name, r'^events_([0-9]{8})$')
    BETWEEN '20201101' AND '20210131'
),
field_inventory AS (
  SELECT
    field_path,
    data_type,
    COUNT(DISTINCT table_name) AS tables_with_field
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS\`
  WHERE REGEXP_EXTRACT(table_name, r'^events_([0-9]{8})$')
    BETWEEN '20201101' AND '20210131'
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
  OR STARTS_WITH(field_inventory.field_path, 'device.')
  OR STARTS_WITH(field_inventory.field_path, 'traffic_source.')
  OR STARTS_WITH(field_inventory.field_path, 'collected_traffic_source.')
  OR STARTS_WITH(field_inventory.field_path, 'session_traffic_source_last_click.')
ORDER BY field_scope, field_inventory.field_path;

WITH event_rows AS (
  SELECT
    src.device.category AS device_category,
    src.device.operating_system AS operating_system,
    src.device.web_info.browser AS browser,
    src.traffic_source.source AS first_user_source,
    src.traffic_source.medium AS first_user_medium,
    (
      SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
      FROM UNNEST(src.event_params) AS parameter
      WHERE parameter.key = 'source'
    ) AS event_parameter_source,
    (
      SELECT MAX(NULLIF(TRIM(parameter.value.string_value), ''))
      FROM UNNEST(src.event_params) AS parameter
      WHERE parameter.key = 'medium'
    ) AS event_parameter_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.collected_traffic_source.manual_source')), '') AS collected_event_source,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.collected_traffic_source.manual_medium')), '') AS collected_event_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.session_traffic_source_last_click.cross_channel_campaign.source')), '') AS session_last_click_source,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.session_traffic_source_last_click.cross_channel_campaign.medium')), '') AS session_last_click_medium,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.session_traffic_source_last_click.manual_campaign.source')), '') AS session_manual_source,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(src),
      '$.session_traffic_source_last_click.manual_campaign.medium')), '') AS session_manual_medium
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*\` AS src
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
item_rows AS (
  SELECT
    item.item_category,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category2')), '') AS item_category2,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category3')), '') AS item_category3,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category4')), '') AS item_category4,
    NULLIF(TRIM(JSON_VALUE(TO_JSON_STRING(item), '$.item_category5')), '') AS item_category5
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*\` AS src
  CROSS JOIN UNNEST(src.items) AS item
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
coverage AS (
  SELECT 'device.category' AS field_name, COUNT(*) AS total_rows,
         COUNTIF(device_category IS NOT NULL) AS non_null_rows
  FROM event_rows
  UNION ALL
  SELECT 'device.operating_system', COUNT(*), COUNTIF(operating_system IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'device.web_info.browser', COUNT(*), COUNTIF(browser IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.source (first-user)', COUNT(*), COUNTIF(first_user_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'traffic_source.medium (first-user)', COUNT(*), COUNTIF(first_user_medium IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.source (event-level candidate)', COUNT(*), COUNTIF(event_parameter_source IS NOT NULL)
  FROM event_rows
  UNION ALL
  SELECT 'event_params.medium (event-level candidate)', COUNT(*), COUNTIF(event_parameter_medium IS NOT NULL)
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
