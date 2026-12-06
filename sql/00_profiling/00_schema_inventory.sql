-- Inspect the live nested schema before compiling downstream models.
-- This queries metadata; it does not scan event payloads.
SELECT
  table_name,
  field_path,
  data_type
FROM
  \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS\`
WHERE
  REGEXP_CONTAINS(table_name, r'^events_[0-9]{8}$')
  AND (
    field_path IN (
      'event_date', 'event_name', 'event_timestamp', 'user_pseudo_id', 'user_id',
      'event_params', 'items', 'ecommerce.transaction_id',
      'ecommerce.purchase_revenue_in_usd', 'ecommerce.purchase_revenue',
      'device.category', 'device.operating_system', 'device.web_info.browser',
      'traffic_source.source', 'traffic_source.medium', 'traffic_source.name'
    )
    OR STARTS_WITH(field_path, 'event_params.')
    OR STARTS_WITH(field_path, 'items.')
  )
QUALIFY ROW_NUMBER() OVER (PARTITION BY field_path ORDER BY table_name DESC) = 1
ORDER BY field_path;
