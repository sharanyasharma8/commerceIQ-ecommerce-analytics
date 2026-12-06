-- Find exact duplicate source records; the result is not a count of repeated events
-- with different values. Exact duplicates are indistinguishable without a source ID.
WITH source_rows AS (
  SELECT _TABLE_SUFFIX AS source_table_suffix, TO_JSON_STRING(event_row) AS source_record_json
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*` AS event_row
)
SELECT
  source_table_suffix,
  COUNT(*) AS duplicate_groups,
  SUM(duplicate_rows - 1) AS excess_source_rows
FROM (
  SELECT source_table_suffix, source_record_json, COUNT(*) AS duplicate_rows
  FROM source_rows
  GROUP BY source_table_suffix, source_record_json
  HAVING COUNT(*) > 1
)
GROUP BY source_table_suffix
ORDER BY source_table_suffix;
