-- Report event-level parameter keys appearing multiple times in one source event.
-- Staging uses MAX of typed values; duplicate keys with conflicting payloads are ambiguous.
WITH parameter_rows AS (
  SELECT
    _TABLE_SUFFIX AS source_table_suffix,
    TO_HEX(SHA256(TO_JSON_STRING(event_row))) AS event_fingerprint,
    parameter.key AS parameter_key,
    TO_JSON_STRING(parameter.value) AS parameter_value
  FROM \`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*\` AS event_row
  CROSS JOIN UNNEST(event_params) AS parameter
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),
duplicates AS (
  SELECT
    source_table_suffix,
    event_fingerprint,
    parameter_key,
    COUNT(*) AS parameter_occurrences,
    COUNT(DISTINCT parameter_value) AS distinct_parameter_values
  FROM parameter_rows
  GROUP BY source_table_suffix, event_fingerprint, parameter_key
  HAVING COUNT(*) > 1
)
SELECT
  *,
  'WARN' AS status
FROM duplicates
ORDER BY parameter_occurrences DESC, source_table_suffix, parameter_key;
