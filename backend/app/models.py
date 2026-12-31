"""SQLAlchemy ORM models for ChurnGuard."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(64), unique=True, index=True, nullable=False)

    gender = Column(String(20), nullable=False)
    senior_citizen = Column(Integer, nullable=False, default=0)
    partner = Column(String(10), nullable=False)
    dependents = Column(String(10), nullable=False)
    tenure = Column(Integer, nullable=False, index=True)

    phone_service = Column(String(25), nullable=False)
    multiple_lines = Column(String(30), nullable=False)
    internet_service = Column(String(30), nullable=False, index=True)
    online_security = Column(String(30), nullable=False)
    online_backup = Column(String(30), nullable=False)
    device_protection = Column(String(30), nullable=False)
    tech_support = Column(String(30), nullable=False)
    streaming_tv = Column(String(30), nullable=False)
    streaming_movies = Column(String(30), nullable=False)

    contract = Column(String(30), nullable=False, index=True)
    paperless_billing = Column(String(10), nullable=False)
    payment_method = Column(String(50), nullable=False, index=True)
    monthly_charges = Column(Float, nullable=False)
    total_charges = Column(Float, nullable=True)

    # Actual historical label when known ("Yes" / "No" / None for new unlabeled uploads)
    churn = Column(String(10), nullable=True, index=True)

    # Real model-scored risk fields (computed by saved ML pipeline)
    churn_probability = Column(Float, nullable=True)
    risk_category = Column(String(15), nullable=True, index=True)

    source = Column(String(30), nullable=False, default="seed")
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)


class UploadHistory(Base):
    __tablename__ = "upload_history"

    id = Column(Integer, primary_key=True, index=True)
    filename = Column(String(255), nullable=False)
    upload_type = Column(String(40), nullable=False, index=True)  # "customers" | "batch_prediction"
    total_rows = Column(Integer, nullable=False, default=0)
    valid_rows = Column(Integer, nullable=False, default=0)
    invalid_rows = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="completed")
    error_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    predictions = relationship("Prediction", back_populates="upload")


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(String(64), nullable=True, index=True)
    source = Column(String(20), nullable=False, index=True)  # "single" | "batch"
    model_name = Column(String(64), nullable=False)

    predicted_churn = Column(String(10), nullable=False, index=True)  # "Yes" | "No"
    churn_probability = Column(Float, nullable=False)
    risk_category = Column(String(15), nullable=False, index=True)  # "Low" | "Medium" | "High"

    input_payload = Column(Text, nullable=False)  # JSON string of input features
    upload_id = Column(Integer, ForeignKey("upload_history.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)

    upload = relationship("UploadHistory", back_populates="predictions")


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(64), nullable=False, unique=True, index=True)
    is_best = Column(Boolean, nullable=False, default=False)

    accuracy = Column(Float, nullable=False)
    precision = Column(Float, nullable=False)
    recall = Column(Float, nullable=False)
    f1_score = Column(Float, nullable=False)
    roc_auc = Column(Float, nullable=False)
    cv_roc_auc_mean = Column(Float, nullable=False)
    cv_roc_auc_std = Column(Float, nullable=False)

    confusion_matrix_json = Column(Text, nullable=False)
    roc_curve_json = Column(Text, nullable=False)
    feature_importance_json = Column(Text, nullable=False)

    train_samples = Column(Integer, nullable=False)
    test_samples = Column(Integer, nullable=False)
    trained_at = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
