"""Pydantic v2 request and response schemas."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str
    database_connected: bool
    database_dialect: str
    model_loaded: bool
    best_model_name: Optional[str] = None
    customer_count: int = 0
    prediction_count: int = 0


class PredictionInput(BaseModel):
    customerID: Optional[str] = Field(default=None, max_length=64)
    gender: Literal["Female", "Male"] = "Female"
    SeniorCitizen: int = Field(default=0, ge=0, le=1)
    Partner: Literal["Yes", "No"] = "No"
    Dependents: Literal["Yes", "No"] = "No"
    tenure: int = Field(ge=0, le=120)
    PhoneService: Literal["Yes", "No"] = "Yes"
    MultipleLines: Literal["Yes", "No", "No phone service"] = "No"
    InternetService: Literal["DSL", "Fiber optic", "No"] = "Fiber optic"
    OnlineSecurity: Literal["Yes", "No", "No internet service"] = "No"
    OnlineBackup: Literal["Yes", "No", "No internet service"] = "No"
    DeviceProtection: Literal["Yes", "No", "No internet service"] = "No"
    TechSupport: Literal["Yes", "No", "No internet service"] = "No"
    StreamingTV: Literal["Yes", "No", "No internet service"] = "No"
    StreamingMovies: Literal["Yes", "No", "No internet service"] = "No"
    Contract: Literal["Month-to-month", "One year", "Two year"] = "Month-to-month"
    PaperlessBilling: Literal["Yes", "No"] = "Yes"
    PaymentMethod: Literal[
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    ] = "Electronic check"
    MonthlyCharges: float = Field(ge=0, le=500)
    TotalCharges: Optional[float] = Field(default=None, ge=0, le=50000)


class PredictionResult(BaseModel):
    id: int
    customer_id: Optional[str] = None
    predicted_churn: str
    predicted_label: str
    churn_probability: float
    risk_category: Literal["Low", "Medium", "High"]
    model_name: str
    source: str
    key_factors: List[str] = Field(default_factory=list)
    created_at: datetime


class BatchPredictionItem(BaseModel):
    row_number: int
    customer_id: str
    predicted_churn: str
    predicted_label: str
    churn_probability: float
    risk_category: str
    contract: str
    tenure: int
    monthly_charges: float
    internet_service: str
    payment_method: str


class BatchPredictionResponse(BaseModel):
    upload_id: int
    filename: str
    model_name: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    predicted_churn_count: int
    errors: List[Dict[str, Any]] = Field(default_factory=list)
    predictions: List[BatchPredictionItem] = Field(default_factory=list)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: str
    gender: str
    senior_citizen: int
    partner: str
    dependents: str
    tenure: int
    phone_service: str
    multiple_lines: str
    internet_service: str
    online_security: str
    online_backup: str
    device_protection: str
    tech_support: str
    streaming_tv: str
    streaming_movies: str
    contract: str
    paperless_billing: str
    payment_method: str
    monthly_charges: float
    total_charges: Optional[float] = None
    churn: Optional[str] = None
    churn_probability: Optional[float] = None
    risk_category: Optional[str] = None
    source: str
    created_at: datetime
    updated_at: datetime


class CustomerListResponse(BaseModel):
    items: List[CustomerOut]
    total: int
    page: int
    page_size: int
    total_pages: int


class UploadResponse(BaseModel):
    upload_id: int
    filename: str
    total_rows: int
    inserted: int
    updated: int
    invalid_rows: int
    status: str
    errors: List[Dict[str, Any]] = Field(default_factory=list)


class PredictionHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: Optional[str] = None
    source: str
    model_name: str
    predicted_churn: str
    churn_probability: float
    risk_category: str
    upload_id: Optional[int] = None
    created_at: datetime
    input_data: Dict[str, Any] = Field(default_factory=dict)


class PredictionHistoryResponse(BaseModel):
    items: List[PredictionHistoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
