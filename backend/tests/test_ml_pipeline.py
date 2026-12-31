import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.config import get_settings
from app.features import RAW_FEATURE_COLUMNS, TelcoFeatureEngineer
from app.ml_pipeline import load_raw_dataset


def test_telco_dataset_loaded():
    settings = get_settings()
    df = load_raw_dataset(settings.DATA_PATH)
    assert len(df) == 7043
    assert "Churn" in df.columns
    assert "customerID" in df.columns
    for col in RAW_FEATURE_COLUMNS:
        assert col in df.columns


def test_feature_engineer_handles_blank_total_charges():
    sample = pd.DataFrame(
        [
            {
                "customerID": "0001-TEST",
                "gender": "Female",
                "SeniorCitizen": 0,
                "Partner": "Yes",
                "Dependents": "No",
                "tenure": 0,
                "PhoneService": "Yes",
                "MultipleLines": "No",
                "InternetService": "DSL",
                "OnlineSecurity": "Yes",
                "OnlineBackup": "No",
                "DeviceProtection": "No",
                "TechSupport": "Yes",
                "StreamingTV": "No",
                "StreamingMovies": "No",
                "Contract": "One year",
                "PaperlessBilling": "No",
                "PaymentMethod": "Bank transfer (automatic)",
                "MonthlyCharges": 55.25,
                "TotalCharges": "   ",
                "Churn": "No",
            }
        ]
    )
    transformer = TelcoFeatureEngineer()
    transformed = transformer.fit_transform(sample)
    assert "customerID" not in transformed.columns
    assert "Churn" not in transformed.columns
    assert transformed.loc[0, "TotalCharges"] == 0.0
    assert transformed.loc[0, "has_security_or_support"] == 1
    assert transformed.loc[0, "is_auto_pay"] == 1
    assert transformed.loc[0, "tenure_group"] == "0-12m"


def test_saved_model_artifact_and_metrics():
    settings = get_settings()
    assert Path(settings.model_path).exists(), "best_model.joblib should exist"
    assert Path(settings.metadata_path).exists(), "model_metadata.json should exist"

    pipeline = joblib.load(settings.model_path)
    with open(settings.metadata_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    assert meta["best_model_name"] in {"Logistic Regression", "Decision Tree", "Random Forest"}
    assert len(meta["models"]) == 3

    for m in meta["models"]:
        for key in ("accuracy", "precision", "recall", "f1_score", "roc_auc"):
            assert 0.0 < m[key] <= 1.0
        cm = m["confusion_matrix"]
        assert len(cm) == 2 and len(cm[0]) == 2
        assert sum(sum(r) for r in cm) == meta["test_rows"]

    # Confirm genuine inference probabilities are valid
    high_risk = pd.DataFrame(
        [
            {
                "gender": "Female",
                "SeniorCitizen": 1,
                "Partner": "No",
                "Dependents": "No",
                "tenure": 1,
                "PhoneService": "Yes",
                "MultipleLines": "No",
                "InternetService": "Fiber optic",
                "OnlineSecurity": "No",
                "OnlineBackup": "No",
                "DeviceProtection": "No",
                "TechSupport": "No",
                "StreamingTV": "Yes",
                "StreamingMovies": "Yes",
                "Contract": "Month-to-month",
                "PaperlessBilling": "Yes",
                "PaymentMethod": "Electronic check",
                "MonthlyCharges": 95.5,
                "TotalCharges": 95.5,
            }
        ]
    )
    low_risk = pd.DataFrame(
        [
            {
                "gender": "Male",
                "SeniorCitizen": 0,
                "Partner": "Yes",
                "Dependents": "Yes",
                "tenure": 68,
                "PhoneService": "Yes",
                "MultipleLines": "Yes",
                "InternetService": "DSL",
                "OnlineSecurity": "Yes",
                "OnlineBackup": "Yes",
                "DeviceProtection": "Yes",
                "TechSupport": "Yes",
                "StreamingTV": "No",
                "StreamingMovies": "No",
                "Contract": "Two year",
                "PaperlessBilling": "No",
                "PaymentMethod": "Bank transfer (automatic)",
                "MonthlyCharges": 64.2,
                "TotalCharges": 4365.6,
            }
        ]
    )
    p_high = float(pipeline.predict_proba(high_risk)[0, 1])
    p_low = float(pipeline.predict_proba(low_risk)[0, 1])
    assert np.isfinite(p_high) and np.isfinite(p_low)
    assert p_high > p_low, f"Expected high-risk ({p_high}) > low-risk ({p_low})"
