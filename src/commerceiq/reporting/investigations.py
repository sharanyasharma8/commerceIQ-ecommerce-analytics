"""Build the three requested business investigations from supplied SQL outputs."""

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
    device_funnel_comparison,
    product_engagement_vs_conversion,
    product_rate_outliers,
)
from commerceiq.contracts import MetricContract


def _markdown_table(frame: pd.DataFrame) -> str:
    return frame.to_markdown(index=False, floatfmt=".3f") if not frame.empty else "No rows available."


def build_product_investigation(products: pd.DataFrame, data_label: str = "Curated SQL output") -> str:
    analysis = product_engagement_vs_conversion(products)
    outliers = product_rate_outliers(products)
    ranked = analysis["products"].head(10)
    corr = analysis["spearman_r"]
    p_value = analysis["spearman_p"]
    association = (
        f"Spearman rho = {corr:.3f} (p = {p_value:.4g}; n = {analysis['n_products']})."
        if corr is not None
        else "Association not calculated because fewer than three valid products were available."
    )
    return f"""# Investigation 1 — Product engagement versus add-to-cart conversion

**Data label:** {data_label}

## Business question

Do products with more product-view engagement also exhibit stronger add-to-cart conversion, and which products warrant further review?

## Initial observation

This investigation compares SQL-supplied product engagement and add-to-cart-rate fields. The repository currently has no Account 1 SQL outputs; run this report against the configured curated view to populate a source-backed observation.

## Hypothesis

Higher product-view engagement is positively associated with a higher product-level add-to-cart rate. This is a descriptive association, not a causal claim.

## Data used

The configured `product_performance` SQL output: product identifier/name where available, product-view users, and SQL-defined add-to-cart rate. **Data provenance:** {data_label}.

## Analytical method

- Rank products using the source-provided add-to-cart rate.
- Calculate Spearman rank correlation between product-view users and the supplied rate.
- Screen extreme product rates using the median absolute deviation (MAD); the outlier screen does not change the source KPI.

## Numerical results

{association}

Valid products: {analysis['n_products']}. MAD-screened product outliers: {len(outliers)}.

### Highest source add-to-cart rates

{_markdown_table(ranked)}

### MAD-screened outliers

{_markdown_table(outliers if not outliers.empty else pd.DataFrame(columns=products.columns))}

## Data-quality caveats

- Product-level rates may have different underlying denominators; compare exposure and user counts before prioritising.
- Small denominators can produce volatile rates. The source output should include denominators for review.
- A cross-product correlation can be influenced by category, price, inventory, traffic mix and product availability.
- No causal conclusion is available from observational product aggregates.

## Business interpretation

Interpret high engagement with weak conversion as a diagnostic lead, not proof of a product-page problem. Check price, stock, shipping, variant availability and traffic intent before making changes.

## Practical recommendation

Prioritise a small review set combining high exposure with below-median SQL add-to-cart rates. Inspect product-page and stock context, then design a separately randomised placement or page experiment if a causal test is required.
"""


def build_device_investigation(device_funnel: pd.DataFrame, data_label: str = "Curated SQL output") -> str:
    comparison = device_funnel_comparison(device_funnel)
    long_table = device_funnel[["device_category", "stage", "users", "stage_conversion_rate"]].copy()
    device_average = long_table.groupby("device_category")["stage_conversion_rate"].mean().sort_values(ascending=False)
    if len(device_average) >= 2:
        high, low = device_average.index[0], device_average.index[-1]
        initial = (
            f"Across the supplied stage rows, {high} has the highest unweighted mean stage rate "
            f"({device_average.iloc[0]:.1%}) and {low} the lowest ({device_average.iloc[-1]:.1%}). "
            "This cross-stage mean is descriptive only."
        )
    else:
        initial = "Insufficient device categories for a comparative observation."
    return f"""# Investigation 2 — Device-level shopping funnel differences

**Data label:** {data_label}

## Business question

At which supplied shopping-funnel stages do device experiences differ, and where should the journey be investigated?

## Initial observation

{initial}

## Hypothesis

One or more devices may exhibit lower conversion at specific funnel stages, indicating potential friction that merits a deeper UX review.

## Data used

The configured `device_funnel` SQL output: device category, funnel stage, stage user count and SQL-defined stage conversion rate. **Data provenance:** {data_label}.

## Analytical method

- Preserve the SQL-defined stage rates and user counts.
- Pivot source stage rates by device to expose stage-specific gaps.
- Report simple within-input device averages only as descriptive summaries; do not interpret them as adjusted effects.

## Numerical results

### Stage-rate comparison by device

{_markdown_table(comparison)}

### Source rows and denominators

{_markdown_table(long_table)}

## Data-quality caveats

- Stage rates may use stage-specific denominators; do not assume every stage shares the same eligible population.
- Device mix, traffic source, geography, returning status and consent/measurement loss may confound comparisons.
- Confirm that stage definitions and date windows match across devices before interpreting gaps.
- No significance test or causal effect is claimed for these aggregate comparisons.

## Business interpretation

Use the stage matrix to locate where the device journeys diverge. A weaker later-stage rate can reflect checkout friction, but it can also reflect differences in user intent or denominator eligibility.

## Practical recommendation

Investigate the largest like-for-like stage gaps first. Validate instrumentation and denominator rules, then inspect the relevant journey on the affected device before proposing a controlled UX change.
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

What do the observed cohort-retention curves and customer purchase histories indicate about repeat purchasing and customer activity?

## Initial observation

This investigation reports the supplied retention rates, purchase-frequency fields and recency/value summaries. No business observation can be asserted until the curated SQL outputs are supplied.

## Hypothesis

Retention and repeat purchase behaviour differ across cohorts and customer segments; the differences may help distinguish sustained engagement from one-time purchasing.

## Data used

The configured `cohort_retention` SQL output and `customer_summary` SQL output. Customer value is interpreted only over the observed analytical period. **Data provenance:** {data_label}.

## Analytical method

- Compare SQL-provided cohort retention rates by cohort and period.
- Summarise the SQL repeat-customer flag and purchase frequency.
- Compare segment medians for purchase frequency, recency and observed-period monetary value.
- Do not extrapolate historical observations into lifetime value.

## Numerical results

### Cohort retention rows

{_markdown_table(retention)}

### Repeat-purchase groups

{_markdown_table(repeat)}

### Customer segment comparison

{_markdown_table(segments)}

## Data-quality caveats

- Later cohort periods may be right-censored because newer cohorts have had less time to mature.
- Purchase frequency and recency are bounded by the observed source window and should not be called lifetime behaviour.
- Observed-period monetary value is not customer lifetime value or predicted future spend.
- Cohort and customer definitions, refund handling, identity stitching and observation windows remain those published by SQL.

## Business interpretation

Compare mature cohorts at equivalent periods. Identify segments with weaker observed retention or longer purchase recency, but avoid assuming that segment labels explain the behaviour.

## Practical recommendation

Use the cohort output to select comparable mature cohorts for follow-up. Review repeat-purchase and recency distributions by segment, then test targeted lifecycle interventions with a separate experiment and predefined guardrails.
"""


def write_investigation_reports(
    frames: Mapping[str, pd.DataFrame],
    output_dir: str | Path,
    data_label: str = "Curated SQL output",
    contract: MetricContract | None = None,
) -> list[Path]:
    """Build all three investigations from real supplied SQL frames."""
    required = {"product_performance", "device_funnel", "customer_summary", "cohort_retention"}
    missing = required - set(frames)
    if missing:
        raise ValueError(f"Missing investigation inputs: {sorted(missing)}")
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    # Normalise configured SQL column aliases to the package logical names.
    if contract is not None:
        logical_keys = [
            "product_id", "product_name", "category", "price_band", "product_view_users",
            "add_to_cart_users", "add_to_cart_rate", "device_category", "stage", "users",
            "stage_conversion_rate", "customer_id", "is_repeat_customer", "purchase_frequency",
            "purchase_recency_days", "observed_period_monetary_value", "customer_segment",
            "cohort_month", "period_number", "retained_customers", "cohort_size", "retention_rate",
        ]
        rename = {contract.column(key): key for key in logical_keys if key in contract.columns}
        frames = {name: frame.rename(columns=rename) for name, frame in frames.items()}
    outputs = {
        "01_product_engagement_vs_conversion.md": build_product_investigation(
            frames["product_performance"], data_label
        ),
        "02_device_funnel_differences.md": build_device_investigation(frames["device_funnel"], data_label),
        "03_customer_retention_and_repeat_purchase.md": build_customer_investigation(
            frames["customer_summary"], frames["cohort_retention"], data_label
        ),
    }
    paths = []
    for name, content in outputs.items():
        target = root / name
        target.write_text(content, encoding="utf-8")
        paths.append(target)
    return paths
