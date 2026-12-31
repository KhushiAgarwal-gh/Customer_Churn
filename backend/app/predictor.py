"""Thread-safe ML artifact loader and real inference service."""
from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd

from app.config import get_settings
from app.features import RAW_FEATURE_COLUMNS

logger = logging.getLogger(__name__)


def classify_risk(probability: float) -> str:
    settings = get_settings()
    if probability >= settings.HIGH_RISK_THRESHOLD:
        return "High"
    if probability >= settings.MEDIUM_RISK_THRESHOLD:
        return "Medium"
    return "Low"


def derive_key_factors(record: Dict[str, Any], probability: float) -> List[str]:
    """Produce concise, data-grounded contextual drivers for a prediction."""
    factors: List[str] = []
    contract = str(record.get("Contract", ""))
    tenure = float(record.get("tenure", 0) or 0)
    monthly = float(record.get("MonthlyCharges", 0) or 0)
    internet = str(record.get("InternetService", ""))
    payment = str(record.get("PaymentMethod", ""))
    online_sec = str(record.get("OnlineSecurity", ""))
    tech_sup = str(record.get("TechSupport", ""))

    if contract == "Month-to-month":
        factors.append("Month-to-month contract increases churn flexibility")
    elif contract == "Two year":
        factors.append("Two-year contract strongly supports retention")

    if tenure <= 12:
        factors.append(f"Short tenure ({int(tenure)} mo) is in the highest-risk lifecycle window")
    elif tenure >= 48:
        factors.append(f"Long tenure ({int(tenure)} mo) signals established customer loyalty")

    if internet == "Fiber optic":
        factors.append("Fiber optic segment carries higher churn sensitivity")
    if online_sec == "No" and tech_sup == "No" and internet != "No":
        factors.append("No Online Security or Tech Support add-ons")
    if payment == "Electronic check":
        factors.append("Electronic check payment correlates with higher churn")
    elif "automatic" in payment.lower():
        factors.append("Automatic billing lowers involuntary churn risk")

    if monthly >= 80:
        factors.append(f"Elevated monthly charges (${monthly:.2f}/mo)")

    if not factors:
        if probability >= 0.5:
            factors.append("Combined account attributes skew toward churn risk")
        else:
            factors.append("Combined account attributes indicate stable retention profile")
    return factors[:4]


class ModelService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pipeline = None
        self._metadata: Dict[str, Any] | None = None
        self._eda: Dict[str, Any] | None = None

    @property
    def is_loaded(self) -> bool:
        return self._pipeline is not None and self._metadata is not None

    @property
    def best_model_name(self) -> str | None:
        return self._metadata.get("best_model_name") if self._metadata else None

    @property
    def metadata(self) -> Dict[str, Any] | None:
        return self._metadata

    @property
    def eda_summary(self) -> Dict[str, Any] | None:
        return self._eda

    def load(self, force_reload: bool = False) -> None:
        with self._lock:
            if self.is_loaded and not force_reload:
                return
            settings = get_settings()
            model_path = Path(settings.model_path)
            meta_path = Path(settings.metadata_path)
            eda_path = Path(settings.eda_path)

            if not model_path.exists() or not meta_path.exists():
                if settings.TRAIN_IF_MISSING:
                    logger.info("ML artifacts not found. Running training pipeline...")
                    from app.ml_pipeline import train_and_evaluate

                    train_and_evaluate()
                else:
                    raise FileNotFoundError(
                        f"Missing ML artifacts at {model_path}. Run python -m app.ml_pipeline first."
                    )

            self._pipeline = joblib.load(model_path)
            with open(meta_path, "r", encoding="utf-8") as f:
                self._metadata = json.load(f)
            if eda_path.exists():
                with open(eda_path, "r", encoding="utf-8") as f:
                    self._eda = json.load(f)

            logger.info("Loaded model '%s' from %s", self.best_model_name, model_path)

    def predict_batch_records(
        self, records: List[Dict[str, Any]]
    ) -> Tuple[np.ndarray, np.ndarray]:
        if not self.is_loaded:
            self.load()
        if not records:
            return np.array([]), np.array([])

        df = pd.DataFrame(records)
        for col in RAW_FEATURE_COLUMNS:
            if col not in df.columns:
                df[col] = np.nan
        df = df[RAW_FEATURE_COLUMNS]

        probabilities = self._pipeline.predict_proba(df)[:, 1]
        predictions = (probabilities >= 0.5).astype(int)
        return predictions, probabilities

    def predict_single(self, record: Dict[str, Any]) -> Dict[str, Any]:
        preds, probas = self.predict_batch_records([record])
        pred_int = int(preds[0])
        prob = round(float(probas[0]), 4)
        risk = classify_risk(prob)
        return {
            "predicted_churn": "Yes" if pred_int == 1 else "No",
            "predicted_label": "Likely to Churn" if pred_int == 1 else "Likely to Retain",
            "churn_probability": prob,
            "risk_category": risk,
            "model_name": self.best_model_name or "Unknown",
            "key_factors": derive_key_factors(record, prob),
        }


model_service = ModelService()
