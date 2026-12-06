-- Compare source and modeled session-key pairs exactly in both directions.
-- Count equality alone is insufficient because two different sets can have the same size.
-- Missing source key components are reported separately as WARN.
WITH source_sessions AS (
  SELECT DISTINCT user_pseudo_id, ga_session_id
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
),
model_sessions AS (
  SELECT user_pseudo_id, ga_session_id
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
),
source_only AS (
  SELECT user_pseudo_id, ga_session_id FROM source_sessions
  EXCEPT DISTINCT
  SELECT user_pseudo_id, ga_session_id FROM model_sessions
),
model_only AS (
  SELECT user_pseudo_id, ga_session_id FROM model_sessions
  EXCEPT DISTINCT
  SELECT user_pseudo_id, ga_session_id FROM source_sessions
),
model_duplicates AS (
  SELECT COUNT(*) AS duplicate_model_session_keys
  FROM (
    SELECT user_pseudo_id, ga_session_id
    FROM model_sessions
    GROUP BY user_pseudo_id, ga_session_id
    HAVING COUNT(*) > 1
  )
),
source_counts AS (
  SELECT COUNT(*) AS identified_source_sessions FROM source_sessions
),
model_counts AS (
  SELECT
    COUNT(*) AS modeled_sessions,
    COUNT(DISTINCT TO_JSON_STRING(STRUCT(
      user_pseudo_id AS user_pseudo_id,
      ga_session_id AS ga_session_id
    ))) AS distinct_modeled_session_keys
  FROM model_sessions
),
difference_counts AS (
  SELECT
    (SELECT COUNT(*) FROM source_only) AS source_pairs_missing_from_model,
    (SELECT COUNT(*) FROM model_only) AS unexpected_model_pairs
),
missing_counts AS (
  SELECT
    COUNTIF(user_pseudo_id IS NULL) AS events_missing_user_pseudo_id,
    COUNTIF(ga_session_id IS NULL) AS events_missing_ga_session_id,
    COUNTIF(user_pseudo_id IS NULL OR ga_session_id IS NULL) AS events_missing_complete_session_key
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
)
SELECT
  source_counts.identified_source_sessions,
  model_counts.modeled_sessions,
  model_counts.distinct_modeled_session_keys,
  difference_counts.source_pairs_missing_from_model,
  difference_counts.unexpected_model_pairs,
  model_duplicates.duplicate_model_session_keys,
  missing_counts.events_missing_user_pseudo_id,
  missing_counts.events_missing_ga_session_id,
  missing_counts.events_missing_complete_session_key,
  IF(
    difference_counts.source_pairs_missing_from_model = 0
    AND difference_counts.unexpected_model_pairs = 0
    AND model_duplicates.duplicate_model_session_keys = 0
    AND source_counts.identified_source_sessions = model_counts.modeled_sessions
    AND model_counts.modeled_sessions = model_counts.distinct_modeled_session_keys,
    'PASS', 'FAIL'
  ) AS session_model_status,
  IF(missing_counts.events_missing_complete_session_key = 0, 'PASS', 'WARN')
    AS source_key_coverage_status
FROM source_counts
CROSS JOIN model_counts
CROSS JOIN difference_counts
CROSS JOIN model_duplicates
CROSS JOIN missing_counts;
