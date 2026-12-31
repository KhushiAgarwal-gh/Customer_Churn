"""Idempotent database seeding from the authentic IBM Telco dataset and ML metadata."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Customer, ModelEvaluation
from app.predictor import classify_risk, model_service

logger = logging.getLogger(__name__)


def sync_model_evaluations(db: Session, metadata: Dict[str, Any]) -> None:
    """Upsert real model evaluation metrics into the database."""
    best_name = metadata["best_model_name"]
    trained_at = metadata["trained_at"]

    for item in metadata["models"]:
        existing = (
            db.query(ModelEvaluation)
            .filter(ModelEvaluation.model_name == item["model_name"])
            .first()
        )
        values = dict(
            is_best=(item["model_name"] == best_name),
            accuracy=float(item["accuracy"]),
            precision=float(item["precision"]),
            recall=float(item["recall"]),
            f1_score=float(item["f1_score"]),
            roc_auc=float(item["roc_auc"]),
            cv_roc_auc_mean=float(item["cv_roc_auc_mean"]),
            cv_roc_auc_std=float(item["cv_roc_auc_std"]),
            confusion_matrix_json=json.dumps(item["confusion_matrix"]),
            roc_curve_json=json.dumps(item["roc_curve"]),
            feature_importance_json=json.dumps(item["feature_importance"]),
            train_samples=int(item["train_samples"]),
            test_samples=int(item["test_samples"]),
            trained_at=trained_at,
        )
        if existing:
            for k, v in values.items():
                setattr(existing, k, v)
        else:
            db.add(ModelEvaluation(model_name=item["model_name"], **values))
    db.commit()
    logger.info("Synced %d model evaluation records to database.", len(metadata["models"]))


def seed_customers_if_empty(db: Session, csv_path: str | Path | None = None) -> int:
    """Seed authentic IBM Telco customers only when the customers table is empty."""
    existing_count = db.query(func.count(Customer.id)).scalar() or 0
    if existing_count > 0:
        logger.info("Customers table already has %d records; skipping seed.", existing_count)
        return 0

    settings = get_settings()
    path = Path(csv_path or settings.DATA_PATH)
    if not path.exists():
        logger.warning("Dataset CSV not found at %s; cannot seed customers.", path)
        return 0

    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    records: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        tenure = int(float(row["tenure"])) if str(row["tenure"]).strip() else 0
        mc = float(row["MonthlyCharges"]) if str(row["MonthlyCharges"]).strip() else 0.0
        tc_raw = str(row["TotalCharges"]).strip()
        tc = float(tc_raw) if tc_raw else (0.0 if tenure == 0 else None)

        records.append(
            {
                "customerID": str(row["customerID"]).strip(),
                "gender": str(row["gender"]).strip(),
                "SeniorCitizen": int(float(row["SeniorCitizen"])),
                "Partner": str(row["Partner"]).strip(),
                "Dependents": str(row["Dependents"]).strip(),
                "tenure": tenure,
                "PhoneService": str(row["PhoneService"]).strip(),
                "MultipleLines": str(row["MultipleLines"]).strip(),
                "InternetService": str(row["InternetService"]).strip(),
                "OnlineSecurity": str(row["OnlineSecurity"]).strip(),
                "OnlineBackup": str(row["OnlineBackup"]).strip(),
                "DeviceProtection": str(row["DeviceProtection"]).strip(),
                "TechSupport": str(row["TechSupport"]).strip(),
                "StreamingTV": str(row["StreamingTV"]).strip(),
                "StreamingMovies": str(row["StreamingMovies"]).strip(),
                "Contract": str(row["Contract"]).strip(),
                "PaperlessBilling": str(row["PaperlessBilling"]).strip(),
                "PaymentMethod": str(row["PaymentMethod"]).strip(),
                "MonthlyCharges": round(mc, 2),
                "TotalCharges": round(tc, 2) if tc is not None else None,
                "Churn": str(row["Churn"]).strip() or None,
            }
        )

    # Score all seeded customers using the genuine saved ML model
    _, probabilities = model_service.predict_batch_records(records)

    customer_objs = []
    for rec, prob in zip(records, probabilities):
        p = round(float(prob), 4)
        customer_objs.append(
            Customer(
                customer_id=rec["customerID"],
                gender=rec["gender"],
                senior_citizen=rec["SeniorCitizen"],
                partner=rec["Partner"],
                dependents=rec["Dependents"],
                tenure=rec["tenure"],
                phone_service=rec["PhoneService"],
                multiple_lines=rec["MultipleLines"],
                internet_service=rec["InternetService"],
                online_security=rec["OnlineSecurity"],
                online_backup=rec["OnlineBackup"],
                device_protection=rec["DeviceProtection"],
                tech_support=rec["TechSupport"],
                streaming_tv=rec["StreamingTV"],
                streaming_movies=rec["StreamingMovies"],
                contract=rec["Contract"],
                paperless_billing=rec["PaperlessBilling"],
                payment_method=rec["PaymentMethod"],
                monthly_charges=rec["MonthlyCharges"],
                total_charges=rec["TotalCharges"],
                churn=rec["Churn"],
                churn_probability=p,
                risk_category=classify_risk(p),
                source="telco_seed",
            )
        )

    # Deduplicate customer_id defensively before bulk insert
    seen = set()
    unique_objs = []
    for obj in customer_objs:
        if obj.customer_id not in seen:
            seen.add(obj.customer_id)
            unique_objs.append(obj)

    db.bulk_save_objects(unique_objs)
    db.commit()
    logger.info("Seeded %d authentic IBM Telco customer records with ML risk scores.", len(unique_objs))
    return len(unique_objs)
