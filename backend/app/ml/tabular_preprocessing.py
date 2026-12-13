"""Tabular preprocessing engine (research methodology).

Pipeline (fit on TRAINING data only):
    feature validation -> categorical encoding -> KNN imputation (k=5) -> Yeo-Johnson (skewed columns) -> Z-score
Class balancing:
    SMOTE (k_neighbors=5) is applied ONLY inside model-training folds, via an imbalanced-learn Pipeline so that
    synthetic minority samples are never generated from validation data (no leakage) and never applied to real
    patient prediction records.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import KNNImputer
from sklearn.preprocessing import PowerTransformer, StandardScaler
from scipy.stats import skew


class FeatureValidationError(ValueError):
    pass


@dataclass
class FeatureSpec:
    numeric: list[str]
    categorical: dict[str, list[str]] = field(default_factory=dict)  # column -> allowed categories
    ranges: dict[str, tuple[float, float]] = field(default_factory=dict)  # plausibility limits (not diagnostic)

    @property
    def columns(self) -> list[str]:
        return list(self.numeric) + [f"{c}={v}" for c, vs in self.categorical.items() for v in vs]


def validate_features(df: pd.DataFrame, spec: FeatureSpec) -> pd.DataFrame:
    """Reject unknown categories and physiologically implausible values; missing values (NaN) are allowed (imputed later)."""
    df = df.copy()
    for c in spec.numeric:
        if c not in df:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
        if c in spec.ranges:
            lo, hi = spec.ranges[c]
            bad = df[c].notna() & ((df[c] < lo) | (df[c] > hi))
            if bad.any():
                raise FeatureValidationError(f"{c}: {int(bad.sum())} value(s) outside plausible range [{lo}, {hi}]")
    for c, allowed in spec.categorical.items():
        if c not in df:
            df[c] = np.nan
        bad = df[c].notna() & ~df[c].isin(allowed)
        if bad.any():
            raise FeatureValidationError(f"{c}: unknown categories {sorted(df.loc[bad, c].unique())}")
    return df


class TabularPreprocessor(BaseEstimator, TransformerMixin):
    """Fit/transform preprocessing with KNN(k=5) imputation, Yeo-Johnson for skewed columns, and z-scoring."""

    def __init__(self, spec: FeatureSpec, n_neighbors: int = 5, skew_threshold: float = 0.75):
        self.spec = spec
        self.n_neighbors = n_neighbors
        self.skew_threshold = skew_threshold

    def _encode(self, df: pd.DataFrame) -> pd.DataFrame:
        df = validate_features(df, self.spec)
        out = df[self.spec.numeric].astype(float).copy()
        for c, allowed in self.spec.categorical.items():
            for v in allowed:  # one-hot; unseen/missing -> NaN (to be imputed) rather than silently 0
                out[f"{c}={v}"] = np.where(df[c].isna(), np.nan, (df[c] == v).astype(float))
        return out[self.spec.columns]

    def fit(self, df: pd.DataFrame, y=None):
        X = self._encode(df)
        self.imputer_ = KNNImputer(n_neighbors=self.n_neighbors).fit(X)
        Xi = pd.DataFrame(self.imputer_.transform(X), columns=X.columns)
        sk = Xi[self.spec.numeric].apply(lambda s: abs(skew(s)) if s.nunique() > 1 else 0.0)
        self.skewed_cols_ = [c for c in self.spec.numeric if sk[c] > self.skew_threshold]
        self.power_ = PowerTransformer(method="yeo-johnson", standardize=False).fit(Xi[self.skewed_cols_]) if self.skewed_cols_ else None
        Xp = self._power(Xi)
        self.scaler_ = StandardScaler().fit(Xp)
        return self

    def _power(self, Xi: pd.DataFrame) -> pd.DataFrame:
        Xp = Xi.copy()
        if self.power_ is not None:
            Xp[self.skewed_cols_] = self.power_.transform(Xi[self.skewed_cols_])
        return Xp

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        X = self._encode(df)
        Xi = pd.DataFrame(self.imputer_.transform(X), columns=X.columns)
        return self.scaler_.transform(self._power(Xi))

    def get_feature_names_out(self) -> list[str]:
        return self.spec.columns


def dataset_version(df: pd.DataFrame, spec: FeatureSpec) -> str:
    """Content-addressed dataset version: changes whenever the data or the feature specification changes."""
    h = hashlib.sha256()
    h.update(json.dumps({"n": spec.numeric, "c": spec.categorical}, sort_keys=True).encode())
    h.update(pd.util.hash_pandas_object(df.reset_index(drop=True), index=False).values.tobytes())
    return "ds-" + h.hexdigest()[:12]


def balanced_cv_scores(X: np.ndarray, y: np.ndarray, estimator, n_splits: int = 5, seed: int = 0) -> np.ndarray:
    """Cross-validated accuracy where SMOTE(k=5) is fitted INSIDE each training fold only (training-time use)."""
    from imblearn.over_sampling import SMOTE
    from imblearn.pipeline import Pipeline
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    pipe = Pipeline([("smote", SMOTE(k_neighbors=5, random_state=seed)), ("clf", estimator)])
    return cross_val_score(pipe, X, y, cv=StratifiedKFold(n_splits, shuffle=True, random_state=seed), scoring="accuracy")
