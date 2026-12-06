-- Compare distinct complete source session pairs with the session model.
-- FAIL if a pair is lost or duplicated; missing keys are reported as WARN.
WITH source_sessions AS (
  SELECT DISTINCT user_pseudo_id, ga_session_id
  FROM \`YOUR_GCP_PROJECT.commerceiq_staging.stg_events\`
  WHERE user_pseudo_id IS NOT NULL
    AND ga_session_id IS NOT NULL
),
source_counts AS (
  SELECT COUNT(*) AS identified_source_sessions FROM source_sessions
),
model_counts AS (
  SELECT
    COUNT(*) AS modeled_sessions,
    COUNT(DISTINCT session_key) AS distinct_modeled_session_keys
  FROM \`YOUR_GCP_PROJECT.commerceiq_intermediate.int_sessions\`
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
  missing_counts.events_missing_user_pseudo_id,
  missing_counts.events_missing_ga_session_id,
  missing_counts.events_missing_complete_session_key,
  IF(source_counts.identified_source_sessions = model_counts.modeled_sessions
     AND model_counts.modeled_sessions = model_counts.distinct_modeled_session_keys,
     'PASS', 'FAIL') AS session_model_status,
  IF(missing_counts.events_missing_complete_session_key = 0, 'PASS', 'WARN') AS source_key_coverage_status
FROM source_counts CROSS JOIN model_counts CROSS JOIN missing_counts;
