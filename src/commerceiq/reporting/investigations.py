"""Build the three investigations from the canonical Account 1 SQL marts."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

import pandas as pd

from commerceiq.analysis.customer import (
    cohort_retention_summary,
    customer_segment_comparison,
    repeat_purchase_summary,
)
from commerceiq.analysis.product import (
    category_price_band_comparison,
    device_funnel_comparison,
    device_performance_summary,
    product_engagement_vs_conversion,
    product_rate_outliers,
)
from commerceiq.contracts import MetricContract


def _markdown_table(frame: pd.DataFrame) -> str:
    return frame.to_markdown(index=False, floatfmt=".3f") if not frame.empty else "No rows available."


def _normalise(frames: Mapping[str, pd.DataFrame], contract: MetricContract | None) -> dict[str, pd.DataFrame]:
    if contract is None:
        return dict(frames)
    # Column names in the JSON are adapter aliases to the authoritative SQL contract.
    rename = {source: logical for logical, source in contract.columns.items() if source != logical}
    return {name: frame.rename(columns=rename) for name, frame in frames.items()}


def build_product_investigation(products: pd.DataFrame, data_label: str = "Curated SQL output") -> str:
    analysis = product_engagement_vs_conversion(products)
    category = category_price_band_comparison(products)
    outliers = product_rate_outliers(products)
    corr = analysis["spearman_r"]
    p_value = analysis["spearman_p"]
    association = (
        f"Spearman rho = {corr:.3f} (p = {p_value:.4g}; n = {analysis['n_products']})."
        if corr is not None
        else "Association not calculated because fewer than three valid products were available."
    )
    rate_note = (
        "A source add-to-cart rate field was present in the supplied extract."
        if analysis["conversion_rate_available"]
        else "The Account 1 v1.0 product mart does not publish a product-level add-to-cart conversion rate. "
             "Python therefore reports SQL-provided item-row event counts and does not invent a denominator or KPI."
    )
    price_note = (
        "A price-band field was supplied, so category and price-band summaries are shown."
        if "price_band" in products.columns
        else "Price band is not a column in the Account 1 v1.0 product mart; price-band comparison is unavailable "
             "until the SQL contract publishes a price-band field."
    )
    return f"""# Investigation 1 — Product engagement versus add-to-cart activity

**Data label:** {data_label}

## Business question

Do products with more item-level product-view engagement also show more add-to-cart activity, and which products warrant review?

## Initial observation

{association}

## Hypothesis

Products with more product-view item events tend to exhibit more add-to-cart item events. This is a descriptive association, not a causal effect or a conversion-rate estimate.

## Data used

Account 1 `mart_product_performance`: product identity/category, product-view and add-to-cart item-event counts, and distinct product-view/buyer user counts where present. **Data provenance:** {data_label}.

## Analytical method

- Compare the Spearman rank association between source `product_view_events` and `add_to_cart_events`.
- Rank products by source add-to-cart event count and flag robust MAD outliers.
- Summarise event counts by category and price band only when a price-band field is actually supplied.

## Numerical results

{association}

Valid products: {analysis['n_products']}. MAD-screened add-to-cart event outliers: {len(outliers)}.

### Highest add-to-cart event counts

{_markdown_table(analysis['products'].head(10))}

### Category / price-band summary

{_markdown_table(category)}

## Contract coverage and data-quality caveats

- {rate_note}
- {price_note}
- Product views and add-to-cart counts are item-row event counts; they are not user-level conversion denominators.
- The source contract retains missing financial values as NULL and defines product rows only for non-null product identifiers.
- Product counts can be confounded by availability, price, category mix, traffic source and visitor intent.

## Business interpretation

The association identifies products with high engagement and high or low absolute cart activity, but it cannot establish a product-level probability of carting. Do not interpret the rank correlation as a conversion lift.

## Practical recommendation

Use high-exposure products with unusually low cart-event volumes as a diagnostic shortlist. Review stock, pricing, variants and traffic mix. For a conversion-rate decision, first request a denominator-aligned product KPI in the shared SQL contract or use a separately specified experiment.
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
        "view_to_cart_rate", "cart_to_checkout_rate", "checkout_to_purchase_rate",
        "session_purchase_conversion_rate",
    ]
    present = [column for column in rates if column in comparison]
    if len(comparison) >= 2 and present:
        stage_extremes = []
        for column in present:
            high_idx = comparison[column].idxmax()
            low_idx = comparison[column].idxmin()
            stage_extremes.append(
                f"{column}: highest {comparison.loc[high_idx, 'device_category']} "
                f"({comparison.loc[high_idx, column]:.1%}); lowest "
                f"{comparison.loc[low_idx, 'device_category']} ({comparison.loc[low_idx, column]:.1%})"
            )
        initial = "\n".join(f"- {line}" for line in stage_extremes)
    else:
        initial = "Insufficient device categories or stage rates for a comparison."
    performance_table = (
        _markdown_table(device_detail)
        if device_detail is not None
        else "The `mart_device_performance` output was not supplied."
    )
    return f"""# Investigation 2 — Device-level shopping funnel differences

**Data label:** {data_label}

## Business question

At which shopping-funnel stages do session-based rates differ by device, and where should the journey be investigated?

## Initial observation

{initial}

## Hypothesis

One or more device categories may have weaker conversion at particular funnel transitions, indicating potential journey friction that merits investigation.

## Data used

Account 1 `mart_funnel_performance` and `mart_device_performance`: event date, device/OS/browser dimensions, funnel session counts and SQL-defined transition rates, plus device sessions, users, transactions, revenue, AOV and purchase conversion. **Data provenance:** {data_label}.

## Analytical method

- Preserve the four SQL-defined rates: view-to-cart, cart-to-checkout, checkout-to-purchase and session purchase conversion.
- Compare the median of source-row SQL-provided funnel rates by device. This is a descriptive median, not a re-aggregated or adjusted rate.
- Display the dedicated device mart at its published device/OS/browser grain; do not sum or average ratios across unlike denominators.
- Keep source session and stage denominators available for a follow-up weighted analysis in the warehouse.

## Numerical results

### Median SQL stage rates across source rows by device

{_markdown_table(comparison)}

### Device performance mart (source grain)

{performance_table}

### Funnel source rows and denominators

{_markdown_table(funnel.head(30))}

## Data-quality caveats

- The rates are session-based, and a session can reach several stages; the stage counts are not mutually exclusive.
- A device row is grouped by date, device category, operating system and browser in the source mart.
- The device mart separately reports session/device transaction attribution; purchases without an identified session cannot be attributed to a device.
- Traffic source, geography, returning status and consent/measurement loss may confound raw device comparisons.
- Medians across source rows are descriptive and must not be read as the full-window conversion rate.

## Business interpretation

Use the matrix to locate the stage transition and device segment with relatively low source rates. Confirm like-for-like date coverage and denominators before interpreting gaps as experience problems.

## Practical recommendation

Investigate the largest device-by-stage gaps first. Validate event instrumentation and source denominators, then inspect the affected journey before proposing a controlled UX change.
"""


def build_customer_investigation(
    customers: pd.DataFrame, cohorts: pd.DataFrame, data_label: str = "Curated SQL output"
) -> str:
    repeat = repeat_purchase_summary(customers)
    segments = customer_segment_comparison(customers)
    retention = cohort_retention_summary(cohorts)
    return f"""# Investigation 3 — Observed customer retention and repeat purchasing

**Data label:** {data_label}

## Business question

What do the purchase-retention cohorts and customer RFM snapshot indicate about observed repeat purchasing, recency and monetary value?

## Initial observation

The analysis uses the SQL-defined purchase-retention curve and RFM values. Recency, frequency and monetary value are bounded by the source observation window and are not lifetime or predictive measures.

## Hypothesis

Observed retention and purchase activity differ across cohort ages and descriptive RFM groups; comparing mature cohorts at equivalent ages may identify areas for lifecycle follow-up.

## Data used

Account 1 `mart_customer_cohorts` and `mart_customer_rfm`. Cohorts provide cohort/activity months, months since first purchase, cohort customers, retained customers and SQL retention rate. RFM provides snapshot date, recency days, transaction frequency and observed monetary value. **Data provenance:** {data_label}.

## Analytical method

- Preserve the SQL retention rate by cohort and months since first purchase.
- Summarise repeat purchases using the descriptive rule `frequency_transactions > 1`.
- Compare transparent frequency and recency bands. Frequency bands are single (1), repeat (2–3), and frequent (4+); recency bands are recent (0–30 days), cooling (31–60 days), and lapsed (>60 days).
- Report median monetary value as observed-period RFM monetary value, not customer lifetime value.

## Numerical results

### Cohort retention rows

{_markdown_table(retention)}

### Repeat-purchase groups

{_markdown_table(repeat)}

### Descriptive RFM segment comparison

{_markdown_table(segments)}

## Data-quality caveats

- The cohort mart includes rows where at least one cohort customer purchased in an activity month; absent later rows represent no observed retained purchase.
- Newer cohorts are right-censored and should be compared at equivalent cohort ages.
- Customers use `user_id` when present, otherwise `user_pseudo_id`; this fallback does not guarantee cross-device identity stitching.
- RFM values are descriptive of the current sample window, not lifetime behaviour or predicted future value.
- Monetary values can remain NULL when all canonical transaction revenue values are missing.

## Business interpretation

Compare mature cohorts at equal ages. The RFM bands help organise follow-up by observed frequency and recency, but they are descriptive groups rather than causal explanations or a source-defined segment KPI.

## Practical recommendation

Prioritise cohorts with weaker retention at comparable ages and customers with long observed recency for a lifecycle review. Any intervention should be evaluated with a separately randomised test and pre-registered purchase/revenue guardrails.
"""


def write_investigation_reports(
    frames: Mapping[str, pd.DataFrame],
    output_dir: str | Path,
    data_label: str = "Curated SQL output",
    contract: MetricContract | None = None,
) -> list[Path]:
    """Build all three investigations from Account 1's curated SQL frames."""
    required = {
        "product_performance", "funnel_performance", "device_performance",
        "customer_rfm", "customer_cohorts",
    }
    missing = required - set(frames)
    if missing:
        raise ValueError(f"Missing investigation inputs: {sorted(missing)}")
    normalised = _normalise(frames, contract)
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    outputs = {
        "01_product_engagement_vs_conversion.md": build_product_investigation(
            normalised["product_performance"], data_label
        ),
        "02_device_funnel_differences.md": build_device_investigation(
            normalised["funnel_performance"], normalised["device_performance"], data_label
        ),
        "03_customer_retention_and_repeat_purchase.md": build_customer_investigation(
            normalised["customer_rfm"], normalised["customer_cohorts"], data_label
        ),
    }
    paths = []
    for name, content in outputs.items():
        target = root / name
        target.write_text(content, encoding="utf-8")
        paths.append(target)
    return paths