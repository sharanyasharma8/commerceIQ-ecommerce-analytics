"""Temporal customer-value research on UCI Online Retail II transactions.

The target is future customer revenue over a fixed horizon, not profit or lifetime contribution.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

_COLUMN_ALIASES = {
    "invoice": "invoice_number", "invoiceno": "invoice_number",
    "invoice_number": "invoice_number", "invoicedate": "invoice_date",
    "invoice_date": "invoice_date", "quantity": "quantity", "price": "unit_price",
    "unitprice": "unit_price", "unit_price": "unit_price",
    "customerid": "customer_id", "customer_id": "customer_id",
}


def _normalise_column(value: object) -> str:
    return "".join(c.lower() for c in str(value) if c.isalnum() or c == "_")


def load_online_retail_ii(path: str | Path) -> pd.DataFrame:
    """Load an Excel workbook or CSV into cleaned transaction-line grain."""
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(source)
    if source.suffix.lower() in {".xlsx", ".xls"}:
        sheets = pd.read_excel(source, sheet_name=None)
        raw = pd.concat(sheets.values(), ignore_index=True)
    else:
        raw = pd.read_csv(source)
    rename = {}
    for column in raw.columns:
        canonical = _COLUMN_ALIASES.get(_normalise_column(column))
        if canonical:
            rename[column] = canonical
    raw = raw.rename(columns=rename)
    required = ["invoice_number", "invoice_date", "quantity", "unit_price", "customer_id"]
    missing = set(required) - set(raw.columns)
    if missing:
        raise ValueError(f"Online Retail II data is missing required columns: {sorted(missing)}")
    frame = raw[required].copy()
    frame["invoice_number"] = frame["invoice_number"].astype("string").str.strip()
    frame["customer_id"] = pd.to_numeric(frame["customer_id"], errors="coerce")
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"], errors="coerce", dayfirst=True)
    frame["quantity"] = pd.to_numeric(frame["quantity"], errors="coerce")
    frame["unit_price"] = pd.to_numeric(frame["unit_price"], errors="coerce")
    frame = frame.dropna(subset=required)
    frame = frame.loc[
        ~frame["invoice_number"].str.upper().str.startswith("C")
        & frame["quantity"].gt(0) & frame["unit_price"].gt(0)
    ].copy()
    frame["customer_id"] = frame["customer_id"].astype("int64").astype(str)
    frame["line_revenue"] = frame["quantity"] * frame["unit_price"]
    frame = frame.replace([np.inf, -np.inf], np.nan).dropna(subset=["line_revenue"])
    frame = frame.loc[frame["line_revenue"].ge(0)].sort_values("invoice_date").reset_index(drop=True)
    if frame.empty:
        raise ValueError("No valid, identified purchase lines remain after cleaning")
    return frame


def _customer_features(
    transactions: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp
) -> pd.DataFrame:
    window = transactions.loc[
        transactions["invoice_date"].ge(start) & transactions["invoice_date"].lt(end)
    ]
    if window.empty:
        return pd.DataFrame()
    grouped = window.groupby("customer_id", sort=True).agg(
        frequency_transactions=("invoice_number", "nunique"),
        monetary_value=("line_revenue", "sum"),
        quantity_sum=("quantity", "sum"),
        last_purchase=("invoice_date", "max"),
        first_purchase=("invoice_date", "min"),
        purchase_days=("invoice_date", lambda values: values.dt.normalize().nunique()),
    )
    grouped["recency_days"] = (end - grouped["last_purchase"]).dt.days.clip(lower=0)
    grouped["customer_tenure_days"] = (end - grouped["first_purchase"]).dt.days.clip(lower=0)
    grouped["average_order_value"] = grouped["monetary_value"] / grouped["frequency_transactions"]
    grouped = grouped.drop(columns=["last_purchase", "first_purchase"])
    numeric = grouped.select_dtypes(include=[np.number])
    grouped[numeric.columns] = numeric.replace([np.inf, -np.inf], np.nan).fillna(0)
    return grouped.reset_index()


def _future_revenue(
    transactions: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp, customer_ids: pd.Series
) -> pd.Series:
    future = transactions.loc[
        transactions["invoice_date"].ge(start) & transactions["invoice_date"].lt(end)
    ]
    totals = future.groupby("customer_id")["line_revenue"].sum()
    return customer_ids.map(totals).fillna(0.0).astype(float)


def _rolling_training_examples(
    transactions: pd.DataFrame, evaluation_cutoff: pd.Timestamp,
    horizon_months: int, step_months: int,
) -> tuple[pd.DataFrame, pd.Series]:
    first_date = transactions["invoice_date"].min().normalize()
    first_landmark = first_date + pd.DateOffset(months=horizon_months)
    last_landmark = evaluation_cutoff - pd.DateOffset(months=horizon_months)
    landmarks = pd.date_range(first_landmark, last_landmark, freq=f"{step_months}MS")
    feature_frames = []
    target_frames = []
    for landmark in landmarks:
        features = _customer_features(
            transactions, landmark - pd.DateOffset(months=horizon_months), landmark
        )
        if features.empty:
            continue
        labels = _future_revenue(
            transactions, landmark, landmark + pd.DateOffset(months=horizon_months),
            features["customer_id"],
        )
        feature_frames.append(features)
        target_frames.append(labels.rename("future_revenue"))
    if not feature_frames:
        raise ValueError(
            "Not enough transaction history for rolling observation/target windows. "
            "Use at least two observation horizons before the final holdout."
        )
    training = pd.concat(feature_frames, ignore_index=True)
    targets = pd.concat(target_frames, ignore_index=True).reset_index(drop=True)
    columns = [
        "frequency_transactions", "monetary_value", "quantity_sum", "recency_days",
        "customer_tenure_days", "average_order_value", "purchase_days",
    ]
    return training[columns].replace([np.inf, -np.inf], np.nan).fillna(0), targets


def _regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | None]:
    from scipy.stats import spearmanr
    from sklearn.metrics import mean_absolute_error
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    denominator = float(np.abs(actual).sum())
    correlation = spearmanr(actual, predicted).statistic if len(actual) > 1 else np.nan
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "wape": float(np.abs(actual - predicted).sum() / denominator) if denominator else None,
        "rank_correlation": float(correlation) if np.isfinite(correlation) else None,
    }


def run_customer_value_study(
    transactions: pd.DataFrame, *, horizon_months: int = 6,
    step_months: int = 3, random_state: int = 42,
) -> dict[str, Any]:
    """Train on rolling historical windows and evaluate on the final time holdout."""
    from sklearn.cluster import KMeans
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import adjusted_rand_score, silhouette_score
    from sklearn.preprocessing import RobustScaler

    required = {
        "invoice_number", "invoice_date", "customer_id", "quantity", "line_revenue"
    }
    missing = required - set(transactions.columns)
    if missing:
        raise ValueError(f"Transactions are missing required columns: {sorted(missing)}")
    if horizon_months < 1 or step_months < 1:
        raise ValueError("horizon_months and step_months must be positive integers")
    frame = transactions.copy()
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"], errors="coerce")
    for column in ("quantity", "line_revenue"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=list(required))
    frame = frame.loc[frame["quantity"].gt(0) & frame["line_revenue"].ge(0)].copy()
    if frame.empty:
        raise ValueError("No valid purchase transactions were supplied")

    end = frame["invoice_date"].max().normalize() + pd.Timedelta(days=1)
    cutoff = end - pd.DateOffset(months=horizon_months)
    training_x, training_y = _rolling_training_examples(
        frame, cutoff, horizon_months, step_months
    )
    evaluation_features = _customer_features(
        frame, cutoff - pd.DateOffset(months=horizon_months), cutoff
    )
    if evaluation_features.empty:
        raise ValueError("The final observation window contains no identified customers")
    evaluation_x = evaluation_features[list(training_x.columns)].replace(
        [np.inf, -np.inf], np.nan
    ).fillna(0)
    actual = _future_revenue(frame, cutoff, end, evaluation_features["customer_id"]).to_numpy()

    model = RandomForestRegressor(
        n_estimators=250, min_samples_leaf=5, max_features=0.8,
        random_state=random_state, n_jobs=-1,
    )
    model.fit(training_x, training_y)
    predicted = np.maximum(model.predict(evaluation_x), 0.0)
    historical = evaluation_features["monetary_value"].to_numpy(dtype=float)
    predictions = pd.DataFrame({
        "customer_id": evaluation_features["customer_id"],
        "predicted_future_revenue": predicted,
        "actual_future_revenue": actual,
        "historical_observation_revenue": historical,
    })
    predictions["predicted_decile"] = pd.qcut(
        predictions["predicted_future_revenue"].rank(method="first"),
        10, labels=False, duplicates="drop",
    ) + 1
    deciles = predictions.groupby("predicted_decile", observed=True).agg(
        customers=("customer_id", "size"),
        mean_predicted_future_revenue=("predicted_future_revenue", "mean"),
        mean_actual_future_revenue=("actual_future_revenue", "mean"),
    ).reset_index()

    cluster_columns = [
        "frequency_transactions", "monetary_value", "recency_days",
        "average_order_value", "quantity_sum",
    ]
    cluster_input = np.log1p(evaluation_x[cluster_columns].clip(lower=0))
    scaled = RobustScaler().fit_transform(cluster_input)
    cluster_count = min(4, max(2, len(evaluation_x) // 20))
    cluster_a = KMeans(n_clusters=cluster_count, n_init=10, random_state=random_state).fit_predict(scaled)
    cluster_b = KMeans(n_clusters=cluster_count, n_init=10, random_state=random_state + 1).fit_predict(scaled)
    clustered = evaluation_features[[
        "customer_id", "frequency_transactions", "monetary_value", "recency_days",
        "average_order_value",
    ]].copy()
    clustered["segment"] = cluster_a
    profiles = clustered.groupby("segment", observed=True).agg(
        customers=("customer_id", "size"),
        median_frequency=("frequency_transactions", "median"),
        median_observed_revenue=("monetary_value", "median"),
        median_recency_days=("recency_days", "median"),
    ).reset_index()

    return {
        "study": "UCI Online Retail II future customer revenue",
        "target": f"positive sales revenue in the next {horizon_months} months, before returns",
        "target_is_profit": False,
        "target_is_net_of_returns": False,
        "evaluation_cutoff": cutoff.date().isoformat(),
        "evaluation_end_exclusive": end.date().isoformat(),
        "training_examples": int(len(training_x)),
        "evaluation_customers": int(len(evaluation_x)),
        "model_metrics": _regression_metrics(actual, predicted),
        "historical_revenue_baseline_metrics": _regression_metrics(actual, historical),
        "segment_stability_ari": float(adjusted_rand_score(cluster_a, cluster_b)),
        "segment_silhouette": float(silhouette_score(scaled, cluster_a)) if len(set(cluster_a)) > 1 and len(scaled) > cluster_count else None,
        "predictions": predictions, "decile_summary": deciles, "segment_profiles": profiles,
    }
