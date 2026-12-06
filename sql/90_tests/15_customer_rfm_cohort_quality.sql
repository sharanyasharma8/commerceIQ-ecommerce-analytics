-- Validate RFM uniqueness, source-window snapshot consistency, and customer measures.
-- Validate cohort month offsets, denominator consistency, and month-zero retention.
WITH rfm AS (
  SELECT
    COUNT(*) AS rfm_rows,
    COUNT(DISTINCT customer_id) AS distinct_customer_ids,
    COUNTIF(customer_id IS NULL) AS null_customer_ids,
    COUNTIF(snapshot_date IS NULL) AS null_snapshot_dates,
    COUNTIF(first_purchase_date IS NULL OR last_purchase_date IS NULL) AS null_purchase_dates,
    COUNTIF(first_purchase_date > last_purchase_date) AS invalid_purchase_date_order_rows,
    COUNTIF(recency_days < 0) AS negative_recency_rows,
    COUNTIF(frequency_transactions < 1) AS invalid_frequency_rows,
    COUNTIF(snapshot_date < last_purchase_date) AS snapshot_before_last_purchase_rows,
    COUNTIF(monetary_value_usd < 0 OR average_order_value_usd < 0) AS negative_rfm_financial_rows,
    COUNT(DISTINCT snapshot_date) AS distinct_snapshot_dates
  FROM \`YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_rfm\`
),
cohort AS (
  SELECT
    COUNT(*) AS cohort_rows,
    COUNTIF(months_since_first_purchase < 0) AS negative_month_offsets,
    COUNTIF(
      months_since_first_purchase != DATE_DIFF(activity_month, cohort_month, MONTH)
    ) AS inconsistent_month_offsets,
    COUNTIF(retained_customers > cohort_customers) AS retained_above_cohort_rows,
    COUNTIF(months_since_first_purchase = 0 AND retained_customers != cohort_customers) AS invalid_month_zero_rows,
    COUNTIF(
      retention_rate IS NULL
      OR retention_rate < 0
      OR retention_rate > 1
      OR ABS(retention_rate - SAFE_DIVIDE(
        CAST(retained_customers AS NUMERIC),
        CAST(cohort_customers AS NUMERIC)
      )) > 0.000001
    ) AS invalid_retention_rates
  FROM \`YOUR_GCP_PROJECT.commerceiq_marts.mart_customer_cohorts\`
)
SELECT
  rfm.*,
  cohort.*,
  IF(
    rfm.rfm_rows = rfm.distinct_customer_ids
    AND rfm.null_customer_ids = 0
    AND rfm.null_snapshot_dates = 0
    AND rfm.null_purchase_dates = 0
    AND rfm.invalid_purchase_date_order_rows = 0
    AND rfm.negative_recency_rows = 0
    AND rfm.invalid_frequency_rows = 0
    AND rfm.snapshot_before_last_purchase_rows = 0
    AND rfm.negative_rfm_financial_rows = 0
    AND rfm.distinct_snapshot_dates <= 1,
    'PASS', 'FAIL'
  ) AS rfm_status,
  IF(
    cohort.negative_month_offsets = 0
    AND cohort.inconsistent_month_offsets = 0
    AND cohort.retained_above_cohort_rows = 0
    AND cohort.invalid_month_zero_rows = 0
    AND cohort.invalid_retention_rates = 0,
    'PASS', 'FAIL'
  ) AS cohort_status
FROM rfm CROSS JOIN cohort;
