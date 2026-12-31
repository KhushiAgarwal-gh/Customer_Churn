"""Reusable feature definitions and sklearn transformer for ChurnGuard.

Kept in its own importable module so joblib artifacts deserialize reliably
regardless of the entrypoint.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


RAW_FEATURE_COLUMNS = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]

SERVICE_COLUMNS = [
    "PhoneService",
    "MultipleLines",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
]

NUMERIC_FEATURES = [
    "SeniorCitizen",
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
    "avg_monthly_spend",
    "num_services",
    "has_security_or_support",
    "is_auto_pay",
    "charge_per_service",
    "total_to_expected_ratio",
]

CATEGORICAL_FEATURES = [
    "gender",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "tenure_group",
]


def _bin_tenure(tenure_series: pd.Series) -> pd.Series:
    values = pd.to_numeric(tenure_series, errors="coerce").fillna(0)
    bins = [-1, 12, 24, 48, 60, 10000]
    labels = ["0-12m", "13-24m", "25-48m", "49-60m", "60m+"]
    return pd.cut(values, bins=bins, labels=labels).astype(str)


class TelcoFeatureEngineer(BaseEstimator, TransformerMixin):
    """Stateless cleaning and domain feature engineering for Telco Churn data."""

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy() if isinstance(X, pd.DataFrame) else pd.DataFrame(X)

        # Strip whitespace from object columns
        for col in df.select_dtypes(include=["object"]).columns:
            df[col] = df[col].astype(str).str.strip()

        # Drop identifier / target if accidentally passed
        for drop_col in ("customerID", "customer_id", "Churn", "churn"):
            if drop_col in df.columns:
                df = df.drop(columns=[drop_col])

        # Coerce numeric fields safely (handles blank strings in TotalCharges)
        df["tenure"] = pd.to_numeric(df.get("tenure"), errors="coerce").fillna(0.0).clip(lower=0.0)
        df["SeniorCitizen"] = pd.to_numeric(df.get("SeniorCitizen"), errors="coerce").fillna(0).astype(int)
        df["MonthlyCharges"] = pd.to_numeric(df.get("MonthlyCharges"), errors="coerce")
        df["TotalCharges"] = pd.to_numeric(df.get("TotalCharges"), errors="coerce")

        # For new customers (tenure == 0) TotalCharges is blank in IBM dataset -> 0
        zero_tenure_mask = df["tenure"] == 0
        df.loc[zero_tenure_mask & df["TotalCharges"].isna(), "TotalCharges"] = 0.0

        # Domain engineered features
        denom_tenure = np.maximum(df["tenure"].values, 1.0)
        df["avg_monthly_spend"] = np.where(
            df["TotalCharges"].notna(),
            df["TotalCharges"].fillna(0.0) / denom_tenure,
            df["MonthlyCharges"].fillna(0.0),
        )

        df["tenure_group"] = _bin_tenure(df["tenure"])

        service_count = np.zeros(len(df), dtype=float)
        for col in SERVICE_COLUMNS:
            if col in df.columns:
                service_count += (df[col].astype(str).str.strip().str.lower() == "yes").astype(float).values
        df["num_services"] = service_count

        online_sec = df["OnlineSecurity"].astype(str).str.lower() == "yes" if "OnlineSecurity" in df.columns else False
        tech_sup = df["TechSupport"].astype(str).str.lower() == "yes" if "TechSupport" in df.columns else False
        df["has_security_or_support"] = (online_sec | tech_sup).astype(int)

        if "PaymentMethod" in df.columns:
            df["is_auto_pay"] = (
                df["PaymentMethod"].astype(str).str.lower().str.contains("automatic", na=False)
            ).astype(int)
        else:
            df["is_auto_pay"] = 0

        df["charge_per_service"] = df["MonthlyCharges"].fillna(0.0) / (df["num_services"] + 1.0)

        expected_total = df["MonthlyCharges"].fillna(0.0) * denom_tenure
        df["total_to_expected_ratio"] = np.where(
            (expected_total > 0) & df["TotalCharges"].notna(),
            df["TotalCharges"].fillna(0.0) / np.maximum(expected_total, 1e-6),
            1.0,
        )
        # Clip extreme ratios for stability
        df["total_to_expected_ratio"] = np.clip(df["total_to_expected_ratio"], 0.0, 5.0)

        # Ensure all expected columns exist
        for col in CATEGORICAL_FEATURES:
            if col not in df.columns:
                df[col] = "Unknown"
        for col in NUMERIC_FEATURES:
            if col not in df.columns:
                df[col] = np.nan

        return df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
