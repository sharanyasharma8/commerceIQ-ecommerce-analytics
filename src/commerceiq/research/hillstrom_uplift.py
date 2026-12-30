"""Randomized campaign-response analysis for the Hillstrom email experiment."""
from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

_CONTROL_LABEL = "no e-mail"
_TREATMENT_LABELS = {"mens e-mail": "mens", "womens e-mail": "womens"}


def _normalise_label(value: object) -> str:
    return " ".join(str(value).strip().lower().split())


def _make_pipeline(frame: pd.DataFrame):
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    numeric = list(frame.select_dtypes(include=[np.number, "bool"]).columns)
    categorical = [column for column in frame.columns if column not in numeric]
    transformers = []
    if numeric:
        transformers.append(("numeric", Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ]), numeric))
    if categorical:
        transformers.append(("categorical", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore")),
        ]), categorical))
    return Pipeline([
        ("features", ColumnTransformer(transformers)),
        ("model", LogisticRegression(max_iter=1000)),
    ])


def _qini_area(outcomes: np.ndarray, treatment: np.ndarray, scores: np.ndarray,
               treatment_probability: float) -> float:
    order = np.argsort(-scores, kind="stable")
    pseudo_outcome = outcomes * (
        treatment / treatment_probability - (1 - treatment) / (1 - treatment_probability)
    )
    gains = np.cumsum(pseudo_outcome[order]) / len(outcomes)
    population = np.arange(1, len(outcomes) + 1, dtype=float) / len(outcomes)
    curve = np.r_[0.0, gains]
    fractions = np.r_[0.0, population]
    return float(np.sum((curve[1:] + curve[:-1]) * np.diff(fractions) * 0.5))


def _policy_value(outcomes: np.ndarray, treatment: np.ndarray, scores: np.ndarray,
                  treatment_probability: float, top_fraction: float) -> dict[str, float]:
    selected = scores >= np.quantile(scores, 1 - top_fraction)
    treated = treatment.astype(bool)
    value = np.mean(
        selected * treated * outcomes / treatment_probability
        + (~selected) * (~treated) * outcomes / (1 - treatment_probability)
    )
    treat_all = np.mean(treated * outcomes / treatment_probability)
    control_all = np.mean((~treated) * outcomes / (1 - treatment_probability))
    return {
        "top_fraction": float(top_fraction),
        "policy_conversion_value": float(value),
        "treat_all_conversion_value": float(treat_all),
        "control_all_conversion_value": float(control_all),
    }


def _fit_comparison(train_x: pd.DataFrame, test_x: pd.DataFrame,
                    train_y: np.ndarray, train_treatment: np.ndarray,
                    test_y: np.ndarray, test_treatment: np.ndarray,
                    top_fraction: float) -> dict[str, Any]:
    if any(len(np.unique(train_y[train_treatment == arm])) < 2 for arm in (0, 1)):
        raise ValueError("Both outcome classes must occur in each training arm")
    control_model = _make_pipeline(train_x)
    treatment_model = _make_pipeline(train_x)
    control_mask = train_treatment == 0
    treatment_mask = train_treatment == 1
    control_model.fit(train_x.loc[control_mask], train_y[control_mask])
    treatment_model.fit(train_x.loc[treatment_mask], train_y[treatment_mask])
    p0 = control_model.predict_proba(test_x)[:, 1]
    p1 = treatment_model.predict_proba(test_x)[:, 1]
    t_scores = p1 - p0

    s_train = train_x.copy()
    s_train["__assigned_treatment"] = train_treatment
    s_treated = test_x.copy()
    s_control = test_x.copy()
    s_treated["__assigned_treatment"] = 1
    s_control["__assigned_treatment"] = 0
    s_model = _make_pipeline(s_train)
    s_model.fit(s_train, train_y)
    s_scores = s_model.predict_proba(s_treated)[:, 1] - s_model.predict_proba(s_control)[:, 1]

    ranked = {
        "outcome_propensity": p1,
        "s_learner": s_scores,
        "t_learner": t_scores,
    }
    results = {}
    for name, scores in ranked.items():
        results[name] = {
            "qini_area": _qini_area(test_y, test_treatment, scores, 0.5),
            **_policy_value(test_y, test_treatment, scores, 0.5, top_fraction),
        }
    effect = float(test_y[test_treatment == 1].mean() - test_y[test_treatment == 0].mean())
    return {
        "test_control_customers": int((test_treatment == 0).sum()),
        "test_treatment_customers": int((test_treatment == 1).sum()),
        "observed_test_average_treatment_effect": effect,
        "ranked_policies": results,
    }


def evaluate_hillstrom_uplift(data: pd.DataFrame, *, test_size: float = 0.30,
                              random_state: int = 42, top_fraction: float = 0.30) -> dict[str, Any]:
    """Compare conversion propensity with S-/T-learner uplift on held-out users."""
    from sklearn.model_selection import train_test_split

    if not 0 < test_size < 0.5 or not 0 < top_fraction < 1:
        raise ValueError("test_size and top_fraction must be between zero and one")
    missing = {"segment", "conversion"} - set(data.columns)
    if missing:
        raise ValueError(f"Hillstrom data is missing required columns: {sorted(missing)}")
    frame = data.copy()
    frame["segment"] = frame["segment"].map(_normalise_label)
    frame["conversion"] = pd.to_numeric(frame["conversion"], errors="coerce")
    frame = frame.dropna(subset=["segment", "conversion"])
    frame = frame.loc[frame["conversion"].isin([0, 1])].copy()
    if "id" in frame.columns and frame["id"].duplicated().any():
        raise ValueError("Hillstrom customer id must be unique")
    if set(frame["segment"].unique()) != {_CONTROL_LABEL, * _TREATMENT_LABELS.keys()}:
        raise ValueError("Expected the three randomized segments: no email, mens email, womens email")
    excluded = {
        "id", "segment", "conversion", "visit", "spend", "treatment", "customer_id", "customerid"
    }
    feature_columns = [c for c in frame.columns if c.lower() not in excluded]
    if not feature_columns:
        raise ValueError("No pre-treatment customer covariates were found")

    results: dict[str, Any] = {}
    for source_label, short_name in _TREATMENT_LABELS.items():
        contrast = frame.loc[frame["segment"].isin([_CONTROL_LABEL, source_label])].copy()
        contrast["treatment"] = contrast["segment"].eq(source_label).astype(int)
        train_index, test_index = train_test_split(
            contrast.index, test_size=test_size, random_state=random_state,
            stratify=contrast["treatment"],
        )
        train = contrast.loc[train_index]
        test = contrast.loc[test_index]
        results[short_name] = _fit_comparison(
            train[feature_columns], test[feature_columns],
            train["conversion"].to_numpy(dtype=int), train["treatment"].to_numpy(dtype=int),
            test["conversion"].to_numpy(dtype=int), test["treatment"].to_numpy(dtype=int),
            top_fraction,
        )
    return {
        "study": "Hillstrom randomized email marketing experiment",
        "outcome": "conversion",
        "randomization": "each email arm compared separately with the no-email control",
        "test_size": test_size, "top_fraction": top_fraction,
        "campaign_costs_available": False, "roi_reported": False,
        "contrasts": results,
    }
