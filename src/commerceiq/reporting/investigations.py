"""Build evidence tables and reports from the canonical curated SQL marts."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

import pandas as pd

from commerceiq.analysis.customer import (
    cohort_retention_summary,
    customer_metrics,
    customer_segment_comparison,
    repeat_purchase_summary,
)
from commerceiq.analysis.product import (
    category_price_band_comparison,
    category_purchase_summary,
    device_funnel_comparison,
    device_performance_summary,
    product_engagement_vs_conversion,
    product_rate_outliers,
)
from commerceiq.contracts import MetricContract


def _markdown_table(frame: pd.DataFrame) -> str:
    return frame.to_markdown(index=False, floatfmt=".3f") if not frame.empty else "No rows available."


def _normalise(
    frames: Mapping[str, pd.DataFrame], contract: MetricContract | None
) -> dict[str, pd.DataFrame]:
    if contract is None:
        return dict(frames)
    rename = {
        source: logical
        for logical, source in contract.columns.items()
        if source != logical
    }
    return {name: frame.rename(columns=rename) for name, frame in frames.items()}


def build_product_investigation(
    products: pd.DataFrame, data_label: str = "Curated SQL output"
) -> str:
    analysis = product_engagement_vs_conversion(products)
    category = category_price_band_comparison(products)
    outliers = product_rate_outliers(products)
    shortlist = analysis["high_engagement_lower_buyer_count"]
    correlation = analysis["spearman_r"]
    p_value = analysis["spearman_p"]
    association = (
        f"Spearman rho between product-view and add-to-cart item rows is "
        f"{correlation:.3f} (p = {p_value:.4g}; n = {analysis['n_products']})."
        if correlation is not None
        else "A rank association could not be estimated (fewer than three non-constant product rows)."
    )
    purchase_cols = [
        column for column in
        ["product_id", "product_name", "category", "product_view_item_rows",
         "add_to_cart_item_rows", "purchase_item_rows", "product_view_users",
         "buyer_users", "units_sold", "item_revenue_usd"]
        if column in analysis["products"].columns
    ]
    top_products = analysis["products"][purchase_cols].head(10)
    shortlist_table = shortlist[purchase_cols]
    category_table = category
    price_note = (
        "The supplied mart includes a price-band field; the table is split by category and price band."
        if analysis["price_band_available"]
        else "The v1.0 product mart does not contain price or price-band fields. A price-band pattern cannot be tested from this contract."
    )
    rate_note = (
        "The supplied extract contains an add-to-cart-rate column."
        if analysis["conversion_rate_available"]
        else "The v1.0 product mart does not publish a product-level add-to-cart conversion rate. No rate or denominator is reconstructed."
    )
    return f"""# Investigation A: Product engagement versus purchasing activity

**Data provenance:** {data_label}

## Business question

Which products and categories attract product-view engagement but show comparatively weaker downstream cart and purchasing activity?

## Initial observation

{association}

The descriptive high-engagement / lower-buyer-count screen identifies **{len(shortlist)} of {analysis['n_products']} products** at or above the median product-view item-row count and at or below the median buyer-user count.

## Hypothesis

High product-view engagement does not necessarily translate into proportionate add-to-cart or purchasing activity. Products with higher exposure but lower buyer counts warrant diagnostic review; this is not a causal conversion claim.

## Data used

curated mart_product_performance at one row per non-null product_id: item-row counts for view_item, add_to_cart and canonical purchase items; product-view and buyer user counts; units and item revenue where populated.

## Analytical method

- Compare the rank association between the two SQL-provided item-row counts.
- Rank products by source item-row counts and inspect buyer-user and purchase-item-row counts alongside engagement.
- Screen for high-engagement products with lower buyer-user counts using the explicit median-based shortlist.
- Compare medians of the published count and value fields by category. Price-band comparisons are made only if an actual source field exists.

## Numerical results

{association}

Product mart source rows: **{len(products)}** (one row per product ID; {analysis['n_products']} products included). The product mart is a full-window snapshot and does not expose an event-date column, so row-level date bounds cannot be derived from this table.\n\nHigh-engagement/lower-buyer shortlist: **{len(shortlist)}**. Robust count outliers: **{len(outliers)}**.

### Highest-engagement products and observed purchasing fields

{_markdown_table(top_products)}

### High-engagement / lower-buyer diagnostic shortlist

{_markdown_table(shortlist_table) if not shortlist.empty else "No products met the descriptive median-screen criteria."}

### Category and available price-band summary

{_markdown_table(category_table)}

## Data-quality and contract caveats

- {rate_note}
- {price_note}
- Product-view, add-to-cart and purchase columns are item-row counts, not event totals; user columns are distinct user counts. These are different grains and must not be divided to manufacture a rate.
- The source mart excludes rows without a product identifier. Its values are aggregated over the full source observation window, not a seven-day slice.
- The mart has no stock/availability, product price, traffic-source or visitor-intent dimensions.
- A rank correlation describes count co-movement across products and can be dominated by product popularity; it is not evidence of causal effect.

## Business interpretation

Use the source counts to find product/category groups where engagement is comparatively strong but observed buyer and purchase counts are weaker. The current contract cannot establish a product-level conversion probability or a price-band explanation.

## Recommendation

Prioritise the high-engagement/lower-buyer shortlist for checks of availability, product content, price and traffic composition. Do not claim conversion underperformance until a denominator-aligned product KPI and the missing price/stock attributes are available in the shared SQL contract.
"""


def build_device_investigation(
    funnel: pd.DataFrame,
    device_performance: pd.DataFrame | None = None,
    data_label: str = "Curated SQL output",
) -> str:
    comparison = device_funnel_comparison(funnel)
    device_detail = (
        device_performance_summary(device_performance)
        if device_performance is not None and not device_performance.empty
        else None
    )
    rates = [
        "view_to_cart_rate",
        "cart_to_checkout_rate",
        "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    ]
    present = [column for column in rates if column in comparison.columns]
    stage_extremes: list[str] = []
    display_comparison = comparison.copy()
    display_comparison["device_category"] = display_comparison["device_category"].where(
        display_comparison["device_category"].notna(), "Unspecified / NULL"
    )
    if len(display_comparison) >= 2 and present:
        for column in present:
            valid = display_comparison.loc[display_comparison[column].notna()]
            if len(valid) < 2:
                continue
            high = valid.loc[valid[column].idxmax()]
            low = valid.loc[valid[column].idxmin()]
            gap_pp = (float(high[column]) - float(low[column])) * 100
            stage_extremes.append(
                f"- **{column}:** {high['device_category']} highest at {high[column]:.1%}; "
                f"{low['device_category']} lowest at {low[column]:.1%} "
                f"(descriptive median gap {gap_pp:.2f} percentage points)"
            )
    initial = (
        "\n".join(stage_extremes)
        if stage_extremes
        else "Insufficient non-null device groups to compare at least two categories."
    )
    if device_detail is not None:
        device_detail = device_detail.copy()
        device_detail["device_category"] = device_detail["device_category"].where(
            device_detail["device_category"].notna(), "Unspecified / NULL"
        )
    performance_table = (
        _markdown_table(device_detail)
        if device_detail is not None
        else "The mart_device_performance output was not supplied."
    )
    device_row_count = (
        str(len(device_performance)) if device_performance is not None else "not supplied"
    )
    dates = pd.to_datetime(funnel["event_date"], errors="coerce")
    date_window = (
        f"{dates.min().date().isoformat()} to {dates.max().date().isoformat()}"
        if dates.notna().any()
        else "not available"
    )

    return f"""# Investigation B: Device-level shopping funnel differences

**Data provenance:** {data_label}

## Business question

How does session progression from product view to cart, checkout and purchase differ across device categories?

## Initial observation

{initial}

## Hypothesis

One or more device categories may have weaker progression at a particular transition. That pattern may indicate journey friction, but aggregate device differences can also reflect visitor mix and event coverage.

## Data used

- curated mart_funnel_performance, one row per event date/device/operating-system/browser, with source session counts and four SQL-defined transition rates.
- curated mart_device_performance, one row per device/operating-system/browser, with sessions, active users, purchase sessions, transactions, purchasers, gross revenue, AOV and purchase-conversion rate.

Funnel mart source rows: **{len(funnel)}**. Funnel date coverage in the supplied extract: **{date_window}**.\n\nDevice mart source rows: **{device_row_count}** (full-window device/OS/browser snapshot).

## Analytical method

- Preserve view-to-cart, cart-to-checkout, checkout-to-purchase and session purchase-conversion rates as supplied by SQL.
- Compare the median source-row rate by device; show source row counts and the sum of disjoint source-row session counts as sample context.
- Display the device performance mart at its published dimension grain. Do not rebuild any SQL-owned ratio by averaging or dividing values in Python.
- Report observed percentage-point gaps descriptively. No statistical significance is claimed from aggregate mart rows.

## Numerical results

### Median SQL stage rates and sample context by device

{_markdown_table(display_comparison)}

### Device performance mart

{performance_table}

## Data-quality and coverage caveats

- Funnel counts are session-based. A session can reach several stages, so stage counts are not mutually exclusive.
- Sessions missing either user_pseudo_id or ga_session_id are excluded from identified-session funnel counts.
- Purchases without a fully identified session can remain in transaction and daily marts but cannot be assigned to a device session.
- The marts do not expose the missing-identifier coverage denominator. Run curated's identifier profiling query to quantify that loss before interpreting device gaps as population-wide.
- Source-row medians are descriptive across date/OS/browser rows. The summed session counts provide scale context, not a significance test or adjusted device effect.
- Traffic source, geography, new/returning status, consent and measurement loss may confound device comparisons.

## Business interpretation

The table identifies where source-defined funnel transitions and device outcomes differ. It does not isolate the causal effect of device type or distinguish UX friction from differences in who uses each device.

## Recommendation

Inspect the largest like-for-like device-stage gaps after checking source row counts, date coverage and identifier coverage. Validate the event sequence and the affected device journey before proposing a controlled UX change.
"""


def _cohort_age_comparison(cohorts: pd.DataFrame) -> pd.DataFrame:
    """Compare source retention values only at the same observed cohort age."""
    rates = cohorts.dropna(subset=["retention_rate"]).copy()
    if rates.empty:
        return pd.DataFrame(
            columns=["months_since_first_purchase", "cohorts_observed",
                     "highest_retention_cohort", "highest_retention_rate",
                     "lowest_retention_cohort", "lowest_retention_rate"]
        )
    rows = []
    for age, group in rates.groupby("months_since_first_purchase", sort=True):
        high = group.loc[group["retention_rate"].idxmax()]
        low = group.loc[group["retention_rate"].idxmin()]
        rows.append(
            {
                "months_since_first_purchase": int(age),
                "cohorts_observed": int(group["cohort_month"].nunique()),
                "highest_retention_cohort": str(high["cohort_month"]),
                "highest_retention_rate": float(high["retention_rate"]),
                "lowest_retention_cohort": str(low["cohort_month"]),
                "lowest_retention_rate": float(low["retention_rate"]),
            }
        )
    return pd.DataFrame(rows)


def build_customer_investigation(
    customers: pd.DataFrame,
    cohorts: pd.DataFrame,
    data_label: str = "Curated SQL output",
    product_performance: pd.DataFrame | None = None,
) -> str:
    customer_metrics(customers)
    repeat = repeat_purchase_summary(customers)
    segments = customer_segment_comparison(customers)
    retention = cohort_retention_summary(cohorts)
    age_comparison = _cohort_age_comparison(retention)
    category_sales = (
        category_purchase_summary(product_performance)
        if product_performance is not None
        else pd.DataFrame()
    )
    category_sales_table = (
        _markdown_table(category_sales)
        if product_performance is not None
        else "The product-performance mart was not supplied."
    )
    repeat_rows = int((pd.to_numeric(customers["frequency_transactions"]) > 1).sum())
    repeat_share = repeat_rows / len(customers) if len(customers) else float("nan")
    snapshot_dates = (
        pd.to_datetime(customers["snapshot_date"], errors="coerce").dropna()
        if "snapshot_date" in customers.columns else pd.Series(dtype="datetime64[ns]")
    )
    if len(snapshot_dates.unique()) > 1:
        raise ValueError("mart_customer_rfm contains multiple snapshot dates")
    snapshot = snapshot_dates.max().date().isoformat() if not snapshot_dates.empty else "not available"
    return f"""# Investigation C: Observed customer retention and repeat purchasing

**Data provenance:** {data_label}

## Business question

Which cohorts show stronger purchase retention at comparable ages, and what do observed RFM values indicate about repeat purchasing, recency and monetary value?

## Initial observation

The customer RFM mart contains **{len(customers)} rows/customers**. **{repeat_rows} ({repeat_share:.1%})** have more than one observed canonical transaction in the source window. The most recent RFM snapshot date supplied is **{snapshot}**. The cohort mart contains **{len(cohorts)} rows**; cohort-month coverage is **{pd.to_datetime(cohorts['cohort_month']).min().date()} to {pd.to_datetime(cohorts['cohort_month']).max().date()}**, and activity-month coverage is **{pd.to_datetime(cohorts['activity_month']).min().date()} to {pd.to_datetime(cohorts['activity_month']).max().date()}**.

## Hypothesis

Observed repeat purchasing and retention vary across cohorts and RFM profiles. Comparing cohorts at the same number of months since first purchase avoids treating newer, less mature cohorts as directly comparable to older cohorts.

## Data used

- curated mart_customer_cohorts: cohort/activity months, cohort age, cohort size, retained customers and SQL-defined purchase-retention rate.
- curated mart_customer_rfm: customer key/type, snapshot date, purchase recency, transaction frequency, observed monetary value and AOV.
- curated mart_product_performance: product category, units sold and item-level revenue, summarized across the source-window product snapshot.

## Analytical method

- Preserve the SQL retention rate and compare only cohorts at the same months_since_first_purchase.
- Summarise repeat customers with the descriptive rule frequency_transactions > 1.
- Compare transparent descriptive frequency (single 1, repeat 2-3, frequent 4+) and recency (recent 0-30, cooling 31-60, lapsed >60 day) bands.
- Report monetary values only for the observed source window; do not extrapolate lifetime value.
- Sum source item units and item-level revenue by product category without treating them as transaction-level revenue.

## Numerical results

### Cohort retention values as supplied by SQL

{_markdown_table(retention)}

### Cohort comparison at equal observed age

{_markdown_table(age_comparison)}

### Repeat-purchase groups

{_markdown_table(repeat)}

### Descriptive RFM groups

{_markdown_table(segments)}

### Product-category units and item revenue

{category_sales_table}

## Data-quality and maturity caveats

- The cohort mart contains a row only when at least one customer in that cohort purchased in that activity month. An absent later row represents no observed retained purchase, but the current output is not a complete zero-filled cohort matrix.
- Cohorts are right-censored at the end of the observation window. Compare only equal cohort ages shown in the age comparison.
- Customer identity uses user_id when present and otherwise user_pseudo_id; this is not guaranteed cross-device identity stitching.
- Recency, frequency, monetary value and AOV are bounded by the historical source window. They are not lifetime or predictive measures.
- Monetary value can be NULL where the canonical transaction revenue is unavailable; medians use observed non-null values.
- Product-category revenue is the sum of item-level revenue from the product mart. It is not the canonical transaction gross-revenue measure and may differ from order totals.
- Product-category sales are full source-window aggregates because the product mart has no event-date column.

## Business interpretation

The same-age retention table highlights which cohorts have comparatively stronger observed repeat purchasing. The RFM group summaries show how observed purchase frequency, recency and monetary value vary together, without implying those labels are SQL-defined or causal segments.

## Recommendation

Review retention differences between cohorts at equal ages and assess whether the weaker observed groups are also represented in longer-recency RFM bands. Treat these as lifecycle investigation candidates; evaluate any intervention with a separate, pre-registered experiment.
"""


def write_investigation_reports(
    frames: Mapping[str, pd.DataFrame],
    output_dir: str | Path,
    data_label: str = "Curated SQL output",
    contract: MetricContract | None = None,
) -> list[Path]:
    """Build all three investigations from non-empty curated SQL mart frames."""
    required = {
        "product_performance", "funnel_performance", "device_performance",
        "customer_rfm", "customer_cohorts",
    }
    missing = required - set(frames)
    if missing:
        raise ValueError(f"Missing investigation inputs: {sorted(missing)}")
    empty = sorted(name for name in required if frames[name].empty)
    if empty:
        raise ValueError(
            f"Investigation inputs returned no rows: {empty}. "
            "Check source date coverage and whether the curated marts have been materialised."
        )
    normalised = _normalise(frames, contract)
    outputs = {
        "01_product_engagement_vs_conversion.md": build_product_investigation(
            normalised["product_performance"], data_label
        ),
        "02_device_funnel_differences.md": build_device_investigation(
            normalised["funnel_performance"], normalised["device_performance"], data_label
        ),
        "03_customer_retention_and_repeat_purchase.md": build_customer_investigation(
            normalised["customer_rfm"], normalised["customer_cohorts"], data_label,
            product_performance=normalised["product_performance"],
        ),
    }
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, report in outputs.items():
        target = root / name
        target.write_text(report, encoding="utf-8")
        paths.append(target)
    return paths
