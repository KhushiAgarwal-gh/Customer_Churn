"""ChurnGuard FastAPI application."""
from __future__ import annotations

import json
import logging
import math
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.csv_utils import dicts_to_csv_stream, parse_and_validate_csv, validate_csv_file_meta
from app.database import SessionLocal, check_db_connection, engine, get_db, init_db
from app.models import Customer, ModelEvaluation, Prediction, UploadHistory
from app.predictor import classify_risk, model_service
from app.schemas import (
    BatchPredictionItem,
    BatchPredictionResponse,
    CustomerListResponse,
    CustomerOut,
    HealthResponse,
    PredictionHistoryItem,
    PredictionHistoryResponse,
    PredictionInput,
    PredictionResult,
    UploadResponse,
)
from app.seed import seed_customers_if_empty, sync_model_evaluations

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("churnguard")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s v%s (%s)", settings.APP_NAME, settings.APP_VERSION, settings.ENVIRONMENT)
    init_db()
    model_service.load()

    db = SessionLocal()
    try:
        if model_service.metadata:
            sync_model_evaluations(db, model_service.metadata)
        if settings.SEED_ON_STARTUP:
            seed_customers_if_empty(db)
    except Exception as exc:
        logger.exception("Startup initialization warning: %s", exc)
    finally:
        db.close()

    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title="ChurnGuard API",
    description=(
        "Production-grade Customer Churn Prediction and Analytics API backed by "
        "Scikit-learn pipelines trained on the IBM Telco Customer Churn dataset."
    ),
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials="*" not in settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. Please try again."},
    )


@app.get("/", tags=["System"])
def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


@app.get("/api/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)):
    db_ok = check_db_connection()
    customer_count = 0
    prediction_count = 0
    if db_ok:
        try:
            customer_count = db.query(func.count(Customer.id)).scalar() or 0
            prediction_count = db.query(func.count(Prediction.id)).scalar() or 0
        except Exception:
            db_ok = False

    overall_status = "healthy" if (db_ok and model_service.is_loaded) else "degraded"
    return HealthResponse(
        status=overall_status,
        app=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        database_connected=db_ok,
        database_dialect=engine.dialect.name,
        model_loaded=model_service.is_loaded,
        best_model_name=model_service.best_model_name,
        customer_count=customer_count,
        prediction_count=prediction_count,
    )


@app.get("/api/dashboard", tags=["Analytics"])
def get_dashboard(db: Session = Depends(get_db)):
    """Compute live KPI metrics and chart aggregations directly from the database."""
    customers = db.query(Customer).all()
    total_customers = len(customers)

    if total_customers == 0:
        return {
            "kpis": {
                "total_customers": 0,
                "churned_customers": 0,
                "retained_customers": 0,
                "unlabeled_customers": 0,
                "churn_rate": 0.0,
                "high_risk_customers": 0,
                "medium_risk_customers": 0,
                "low_risk_customers": 0,
                "avg_monthly_charges": 0.0,
                "avg_tenure": 0.0,
                "monthly_revenue_at_risk": 0.0,
            },
            "charts": {
                "churn_distribution": [],
                "risk_distribution": [],
                "contract_vs_churn": [],
                "tenure_vs_churn": [],
                "payment_method_vs_churn": [],
                "monthly_charges_vs_churn": [],
                "internet_service_vs_churn": [],
                "demographics": {"gender": [], "senior_citizen": [], "partner": [], "dependents": []},
            },
            "recent_predictions_count": db.query(func.count(Prediction.id)).scalar() or 0,
            "best_model_name": model_service.best_model_name,
        }

    churned = 0
    retained = 0
    unlabeled = 0
    high_risk = 0
    medium_risk = 0
    low_risk = 0
    revenue_at_risk = 0.0
    total_monthly = 0.0
    total_tenure = 0

    contract_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    tenure_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    payment_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    charge_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    internet_agg: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    demo_gender: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    demo_senior: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    demo_partner: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})
    demo_dependents: Dict[str, Dict[str, int]] = defaultdict(lambda: {"churned": 0, "retained": 0, "total": 0})

    def _tenure_bucket(t: int) -> str:
        if t <= 12:
            return "0-12 mo"
        if t <= 24:
            return "13-24 mo"
        if t <= 36:
            return "25-36 mo"
        if t <= 48:
            return "37-48 mo"
        if t <= 60:
            return "49-60 mo"
        return "61-72 mo"

    def _charge_bucket(c: float) -> str:
        if c < 30:
            return "$0-29"
        if c < 50:
            return "$30-49"
        if c < 70:
            return "$50-69"
        if c < 90:
            return "$70-89"
        return "$90+"

    for c in customers:
        total_monthly += c.monthly_charges
        total_tenure += c.tenure

        if c.risk_category == "High":
            high_risk += 1
            revenue_at_risk += c.monthly_charges
        elif c.risk_category == "Medium":
            medium_risk += 1
        elif c.risk_category == "Low":
            low_risk += 1

        is_churn = c.churn == "Yes"
        is_retained = c.churn == "No"
        if is_churn:
            churned += 1
        elif is_retained:
            retained += 1
        else:
            unlabeled += 1

        def _bump(bucket_map: Dict[str, Dict[str, int]], key: str):
            bucket_map[key]["total"] += 1
            if is_churn:
                bucket_map[key]["churned"] += 1
            elif is_retained:
                bucket_map[key]["retained"] += 1

        _bump(contract_agg, c.contract)
        _bump(tenure_agg, _tenure_bucket(c.tenure))
        _bump(payment_agg, c.payment_method)
        _bump(charge_agg, _charge_bucket(c.monthly_charges))
        _bump(internet_agg, c.internet_service)
        _bump(demo_gender, c.gender)
        _bump(demo_senior, "Senior Citizen" if c.senior_citizen == 1 else "Non-Senior")
        _bump(demo_partner, "Has Partner" if c.partner == "Yes" else "No Partner")
        _bump(demo_dependents, "Has Dependents" if c.dependents == "Yes" else "No Dependents")

    def _format_series(bucket_map: Dict[str, Dict[str, int]], order: List[str] | None = None):
        keys = order if order else sorted(bucket_map.keys())
        rows = []
        for k in keys:
            if k not in bucket_map:
                continue
            item = bucket_map[k]
            labeled = item["churned"] + item["retained"]
            rate = round((item["churned"] / labeled) * 100, 2) if labeled > 0 else 0.0
            rows.append(
                {
                    "name": k,
                    "churned": item["churned"],
                    "retained": item["retained"],
                    "total": item["total"],
                    "churn_rate": rate,
                }
            )
        return rows

    labeled_total = churned + retained
    churn_rate = round((churned / labeled_total) * 100, 2) if labeled_total > 0 else 0.0

    recent_predictions_count = db.query(func.count(Prediction.id)).scalar() or 0
    recent_uploads_count = db.query(func.count(UploadHistory.id)).scalar() or 0

    return {
        "kpis": {
            "total_customers": total_customers,
            "churned_customers": churned,
            "retained_customers": retained,
            "unlabeled_customers": unlabeled,
            "churn_rate": churn_rate,
            "high_risk_customers": high_risk,
            "medium_risk_customers": medium_risk,
            "low_risk_customers": low_risk,
            "avg_monthly_charges": round(total_monthly / total_customers, 2),
            "avg_tenure": round(total_tenure / total_customers, 1),
            "monthly_revenue_at_risk": round(revenue_at_risk, 2),
        },
        "charts": {
            "churn_distribution": [
                {"name": "Retained", "value": retained, "percentage": round((retained / labeled_total) * 100, 2) if labeled_total else 0},
                {"name": "Churned", "value": churned, "percentage": round((churned / labeled_total) * 100, 2) if labeled_total else 0},
            ],
            "risk_distribution": [
                {"name": "Low Risk", "value": low_risk},
                {"name": "Medium Risk", "value": medium_risk},
                {"name": "High Risk", "value": high_risk},
            ],
            "contract_vs_churn": _format_series(contract_agg, ["Month-to-month", "One year", "Two year"]),
            "tenure_vs_churn": _format_series(
                tenure_agg,
                ["0-12 mo", "13-24 mo", "25-36 mo", "37-48 mo", "49-60 mo", "61-72 mo"],
            ),
            "payment_method_vs_churn": _format_series(payment_agg),
            "monthly_charges_vs_churn": _format_series(
                charge_agg, ["$0-29", "$30-49", "$50-69", "$70-89", "$90+"]
            ),
            "internet_service_vs_churn": _format_series(internet_agg, ["Fiber optic", "DSL", "No"]),
            "demographics": {
                "gender": _format_series(demo_gender, ["Female", "Male"]),
                "senior_citizen": _format_series(demo_senior, ["Non-Senior", "Senior Citizen"]),
                "partner": _format_series(demo_partner, ["Has Partner", "No Partner"]),
                "dependents": _format_series(demo_dependents, ["Has Dependents", "No Dependents"]),
            },
        },
        "recent_predictions_count": recent_predictions_count,
        "recent_uploads_count": recent_uploads_count,
        "best_model_name": model_service.best_model_name,
        "high_risk_threshold": settings.HIGH_RISK_THRESHOLD,
        "medium_risk_threshold": settings.MEDIUM_RISK_THRESHOLD,
    }


@app.get("/api/customers", response_model=CustomerListResponse, tags=["Customers"])
def list_customers(
    search: Optional[str] = Query(default=None, description="Search by customer ID"),
    contract: Optional[str] = Query(default=None),
    churn: Optional[str] = Query(default=None, description="Yes, No, or Unknown"),
    risk_category: Optional[str] = Query(default=None, description="Low, Medium, or High"),
    internet_service: Optional[str] = Query(default=None),
    tenure_min: Optional[int] = Query(default=None, ge=0, le=120),
    tenure_max: Optional[int] = Query(default=None, ge=0, le=120),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Customer)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Customer.customer_id.ilike(term))
    if contract and contract.lower() != "all":
        query = query.filter(Customer.contract == contract)
    if churn and churn.lower() != "all":
        if churn.lower() == "unknown":
            query = query.filter(Customer.churn.is_(None))
        else:
            query = query.filter(Customer.churn == churn)
    if risk_category and risk_category.lower() != "all":
        query = query.filter(Customer.risk_category == risk_category)
    if internet_service and internet_service.lower() != "all":
        query = query.filter(Customer.internet_service == internet_service)
    if tenure_min is not None:
        query = query.filter(Customer.tenure >= tenure_min)
    if tenure_max is not None:
        query = query.filter(Customer.tenure <= tenure_max)

    sort_map = {
        "customer_id": Customer.customer_id,
        "tenure": Customer.tenure,
        "monthly_charges": Customer.monthly_charges,
        "total_charges": Customer.total_charges,
        "churn_probability": Customer.churn_probability,
        "created_at": Customer.created_at,
        "id": Customer.id,
    }
    sort_col = sort_map.get(sort_by, Customer.id)
    if sort_order.lower() == "asc":
        query = query.order_by(sort_col.asc())
    else:
        query = query.order_by(sort_col.desc())

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    items = query.offset(offset).limit(page_size).all()

    return CustomerListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/customers/{customer_id}", response_model=CustomerOut, tags=["Customers"])
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.customer_id == customer_id.strip()).first()
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Customer '{customer_id}' not found.",
        )
    return customer


@app.post("/api/customers/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED, tags=["Customers"])
async def upload_customers_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        validate_csv_file_meta(file.filename, len(content), settings.MAX_UPLOAD_SIZE_MB)
        valid_rows, errors, total_rows = parse_and_validate_csv(
            content,
            require_customer_id=True,
            max_rows=settings.MAX_UPLOAD_ROWS,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if not valid_rows:
        upload = UploadHistory(
            filename=file.filename or "upload.csv",
            upload_type="customers",
            total_rows=total_rows,
            valid_rows=0,
            invalid_rows=total_rows,
            status="failed",
            error_summary=json.dumps(errors[:10]),
        )
        db.add(upload)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "No valid customer rows found in uploaded CSV.",
                "errors": errors[:20],
            },
        )

    # Score valid uploaded records using real trained model
    _, probabilities = model_service.predict_batch_records(valid_rows)

    inserted = 0
    updated = 0
    # Prefetch existing customer IDs for fast upsert
    incoming_ids = [r["customerID"] for r in valid_rows]
    existing_map: Dict[str, Customer] = {}
    for chunk_start in range(0, len(incoming_ids), 500):
        chunk = incoming_ids[chunk_start : chunk_start + 500]
        rows = db.query(Customer).filter(Customer.customer_id.in_(chunk)).all()
        for obj in rows:
            existing_map[obj.customer_id] = obj

    for rec, prob in zip(valid_rows, probabilities):
        p = round(float(prob), 4)
        risk = classify_risk(p)
        cid = rec["customerID"]
        fields = dict(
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
            risk_category=risk,
            source="csv_upload",
        )
        if cid in existing_map:
            obj = existing_map[cid]
            for k, v in fields.items():
                setattr(obj, k, v)
            updated += 1
        else:
            new_obj = Customer(customer_id=cid, **fields)
            db.add(new_obj)
            existing_map[cid] = new_obj
            inserted += 1

    invalid_count = total_rows - len(valid_rows)
    upload = UploadHistory(
        filename=file.filename or "upload.csv",
        upload_type="customers",
        total_rows=total_rows,
        valid_rows=len(valid_rows),
        invalid_rows=invalid_count,
        status="completed_with_errors" if invalid_count > 0 else "completed",
        error_summary=json.dumps(errors[:15]) if errors else None,
    )
    db.add(upload)
    db.commit()
    db.refresh(upload)

    logger.info(
        "CSV customer upload id=%s file=%s inserted=%d updated=%d invalid=%d",
        upload.id,
        upload.filename,
        inserted,
        updated,
        invalid_count,
    )
    return UploadResponse(
        upload_id=upload.id,
        filename=upload.filename,
        total_rows=total_rows,
        inserted=inserted,
        updated=updated,
        invalid_rows=invalid_count,
        status=upload.status,
        errors=errors[:20],
    )


@app.post("/api/predict", response_model=PredictionResult, status_code=status.HTTP_201_CREATED, tags=["Predictions"])
def predict_single_customer(payload: PredictionInput, db: Session = Depends(get_db)):
    data = payload.model_dump()
    if data.get("TotalCharges") is None:
        data["TotalCharges"] = round(float(data["tenure"]) * float(data["MonthlyCharges"]), 2)

    result = model_service.predict_single(data)

    record = Prediction(
        customer_id=data.get("customerID") or None,
        source="single",
        model_name=result["model_name"],
        predicted_churn=result["predicted_churn"],
        churn_probability=result["churn_probability"],
        risk_category=result["risk_category"],
        input_payload=json.dumps(data),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    return PredictionResult(
        id=record.id,
        customer_id=record.customer_id,
        predicted_churn=result["predicted_churn"],
        predicted_label=result["predicted_label"],
        churn_probability=result["churn_probability"],
        risk_category=result["risk_category"],
        model_name=result["model_name"],
        source="single",
        key_factors=result["key_factors"],
        created_at=record.created_at,
    )


@app.post("/api/predict/batch", response_model=BatchPredictionResponse, status_code=status.HTTP_201_CREATED, tags=["Predictions"])
async def predict_batch_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        validate_csv_file_meta(file.filename, len(content), settings.MAX_UPLOAD_SIZE_MB)
        valid_rows, errors, total_rows = parse_and_validate_csv(
            content,
            require_customer_id=False,
            max_rows=settings.MAX_UPLOAD_ROWS,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if not valid_rows:
        upload = UploadHistory(
            filename=file.filename or "batch.csv",
            upload_type="batch_prediction",
            total_rows=total_rows,
            valid_rows=0,
            invalid_rows=total_rows,
            status="failed",
            error_summary=json.dumps(errors[:10]),
        )
        db.add(upload)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "No valid rows found for batch prediction.",
                "errors": errors[:20],
            },
        )

    preds, probas = model_service.predict_batch_records(valid_rows)
    invalid_count = total_rows - len(valid_rows)

    upload = UploadHistory(
        filename=file.filename or "batch.csv",
        upload_type="batch_prediction",
        total_rows=total_rows,
        valid_rows=len(valid_rows),
        invalid_rows=invalid_count,
        status="completed_with_errors" if invalid_count > 0 else "completed",
        error_summary=json.dumps(errors[:15]) if errors else None,
    )
    db.add(upload)
    db.flush()

    high_cnt = 0
    med_cnt = 0
    low_cnt = 0
    churn_cnt = 0
    response_items: List[BatchPredictionItem] = []
    prediction_rows: List[Prediction] = []
    best_name = model_service.best_model_name or "Unknown"

    for i, (rec, pred_int, prob_val) in enumerate(zip(valid_rows, preds, probas), start=1):
        prob = round(float(prob_val), 4)
        pred_churn = "Yes" if int(pred_int) == 1 else "No"
        risk = classify_risk(prob)

        if risk == "High":
            high_cnt += 1
        elif risk == "Medium":
            med_cnt += 1
        else:
            low_cnt += 1
        if pred_churn == "Yes":
            churn_cnt += 1

        prediction_rows.append(
            Prediction(
                customer_id=rec["customerID"],
                source="batch",
                model_name=best_name,
                predicted_churn=pred_churn,
                churn_probability=prob,
                risk_category=risk,
                input_payload=json.dumps(rec),
                upload_id=upload.id,
            )
        )
        response_items.append(
            BatchPredictionItem(
                row_number=i,
                customer_id=rec["customerID"],
                predicted_churn=pred_churn,
                predicted_label="Likely to Churn" if pred_churn == "Yes" else "Likely to Retain",
                churn_probability=prob,
                risk_category=risk,
                contract=rec["Contract"],
                tenure=rec["tenure"],
                monthly_charges=rec["MonthlyCharges"],
                internet_service=rec["InternetService"],
                payment_method=rec["PaymentMethod"],
            )
        )

    db.bulk_save_objects(prediction_rows)
    db.commit()
    db.refresh(upload)

    return BatchPredictionResponse(
        upload_id=upload.id,
        filename=upload.filename,
        model_name=best_name,
        total_rows=total_rows,
        valid_rows=len(valid_rows),
        invalid_rows=invalid_count,
        high_risk_count=high_cnt,
        medium_risk_count=med_cnt,
        low_risk_count=low_cnt,
        predicted_churn_count=churn_cnt,
        errors=errors[:20],
        predictions=response_items,
    )


@app.get("/api/predictions", response_model=PredictionHistoryResponse, tags=["Predictions"])
def list_predictions(
    source: Optional[str] = Query(default=None, description="single or batch"),
    risk_category: Optional[str] = Query(default=None, description="Low, Medium, or High"),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Prediction)
    if source and source.lower() != "all":
        query = query.filter(Prediction.source == source)
    if risk_category and risk_category.lower() != "all":
        query = query.filter(Prediction.risk_category == risk_category)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(Prediction.customer_id.ilike(term))

    total = query.count()
    total_pages = max(1, math.ceil(total / page_size))
    rows = (
        query.order_by(Prediction.created_at.desc(), Prediction.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for r in rows:
        try:
            payload = json.loads(r.input_payload) if r.input_payload else {}
        except json.JSONDecodeError:
            payload = {}
        items.append(
            PredictionHistoryItem(
                id=r.id,
                customer_id=r.customer_id,
                source=r.source,
                model_name=r.model_name,
                predicted_churn=r.predicted_churn,
                churn_probability=r.churn_probability,
                risk_category=r.risk_category,
                upload_id=r.upload_id,
                created_at=r.created_at,
                input_data=payload,
            )
        )

    return PredictionHistoryResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/api/uploads", tags=["Customers"])
def list_uploads(limit: int = Query(default=25, ge=1, le=100), db: Session = Depends(get_db)):
    rows = db.query(UploadHistory).order_by(UploadHistory.created_at.desc(), UploadHistory.id.desc()).limit(limit).all()
    return [
        {
            "id": u.id,
            "filename": u.filename,
            "upload_type": u.upload_type,
            "total_rows": u.total_rows,
            "valid_rows": u.valid_rows,
            "invalid_rows": u.invalid_rows,
            "status": u.status,
            "error_summary": json.loads(u.error_summary) if u.error_summary else [],
            "created_at": u.created_at.isoformat(),
        }
        for u in rows
    ]


@app.get("/api/model/metrics", tags=["Model"])
def get_model_metrics(db: Session = Depends(get_db)):
    best_row = db.query(ModelEvaluation).filter(ModelEvaluation.is_best.is_(True)).first()
    if not best_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No trained model evaluation metrics found.",
        )

    metadata = model_service.metadata or {}
    return {
        "best_model_name": best_row.model_name,
        "selection_criterion": metadata.get("selection_criterion", "roc_auc"),
        "trained_at": best_row.trained_at,
        "dataset_rows": metadata.get("dataset_rows", best_row.train_samples + best_row.test_samples),
        "train_samples": best_row.train_samples,
        "test_samples": best_row.test_samples,
        "engineered_features": metadata.get("engineered_features", []),
        "metrics": {
            "accuracy": best_row.accuracy,
            "precision": best_row.precision,
            "recall": best_row.recall,
            "f1_score": best_row.f1_score,
            "roc_auc": best_row.roc_auc,
            "cv_roc_auc_mean": best_row.cv_roc_auc_mean,
            "cv_roc_auc_std": best_row.cv_roc_auc_std,
        },
        "confusion_matrix": json.loads(best_row.confusion_matrix_json),
        "roc_curve": json.loads(best_row.roc_curve_json),
        "feature_importance": json.loads(best_row.feature_importance_json),
        "eda_summary": model_service.eda_summary,
    }


@app.get("/api/model/comparison", tags=["Model"])
def get_model_comparison(db: Session = Depends(get_db)):
    rows = db.query(ModelEvaluation).order_by(ModelEvaluation.roc_auc.desc()).all()
    if not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No model comparison data available.",
        )
    return {
        "best_model_name": next((r.model_name for r in rows if r.is_best), rows[0].model_name),
        "models": [
            {
                "model_name": r.model_name,
                "is_best": r.is_best,
                "accuracy": r.accuracy,
                "precision": r.precision,
                "recall": r.recall,
                "f1_score": r.f1_score,
                "roc_auc": r.roc_auc,
                "cv_roc_auc_mean": r.cv_roc_auc_mean,
                "cv_roc_auc_std": r.cv_roc_auc_std,
                "confusion_matrix": json.loads(r.confusion_matrix_json),
                "roc_curve": json.loads(r.roc_curve_json),
                "feature_importance": json.loads(r.feature_importance_json),
                "train_samples": r.train_samples,
                "test_samples": r.test_samples,
                "trained_at": r.trained_at,
            }
            for r in rows
        ],
    }


@app.get("/api/model/plots/{plot_name}", tags=["Model"])
def get_model_plot(plot_name: str):
    allowed = {
        "churn_distribution.png",
        "correlation_heatmap.png",
        "model_comparison.png",
        "roc_curves.png",
        "confusion_matrices.png",
        "feature_importance.png",
    }
    if plot_name not in allowed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plot not found.")
    plot_path = Path(settings.plots_dir) / plot_name
    if not plot_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plot artifact not generated yet.")
    return FileResponse(plot_path, media_type="image/png")


@app.get("/api/reports/export", tags=["Reports"])
def export_report(
    report_type: str = Query(default="customers", pattern="^(customers|high_risk|predictions|model_metrics)$"),
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    db: Session = Depends(get_db),
):
    if report_type in ("customers", "high_risk"):
        query = db.query(Customer)
        if report_type == "high_risk":
            query = query.filter(Customer.risk_category == "High").order_by(Customer.churn_probability.desc())
        else:
            query = query.order_by(Customer.id.asc())
        rows = query.all()
        data = [
            {
                "customerID": c.customer_id,
                "gender": c.gender,
                "SeniorCitizen": c.senior_citizen,
                "Partner": c.partner,
                "Dependents": c.dependents,
                "tenure": c.tenure,
                "PhoneService": c.phone_service,
                "MultipleLines": c.multiple_lines,
                "InternetService": c.internet_service,
                "OnlineSecurity": c.online_security,
                "OnlineBackup": c.online_backup,
                "DeviceProtection": c.device_protection,
                "TechSupport": c.tech_support,
                "StreamingTV": c.streaming_tv,
                "StreamingMovies": c.streaming_movies,
                "Contract": c.contract,
                "PaperlessBilling": c.paperless_billing,
                "PaymentMethod": c.payment_method,
                "MonthlyCharges": c.monthly_charges,
                "TotalCharges": c.total_charges if c.total_charges is not None else "",
                "Churn": c.churn or "",
                "ChurnProbability": c.churn_probability if c.churn_probability is not None else "",
                "RiskCategory": c.risk_category or "",
                "Source": c.source,
            }
            for c in rows
        ]
        filename = f"churnguard_{report_type}_report"
    elif report_type == "predictions":
        rows = db.query(Prediction).order_by(Prediction.created_at.desc()).all()
        data = [
            {
                "prediction_id": p.id,
                "customer_id": p.customer_id or "",
                "source": p.source,
                "model_name": p.model_name,
                "predicted_churn": p.predicted_churn,
                "churn_probability": p.churn_probability,
                "risk_category": p.risk_category,
                "upload_id": p.upload_id or "",
                "created_at": p.created_at.isoformat(),
            }
            for p in rows
        ]
        filename = "churnguard_predictions_report"
    else:
        rows = db.query(ModelEvaluation).order_by(ModelEvaluation.roc_auc.desc()).all()
        data = [
            {
                "model_name": m.model_name,
                "is_best": m.is_best,
                "accuracy": m.accuracy,
                "precision": m.precision,
                "recall": m.recall,
                "f1_score": m.f1_score,
                "roc_auc": m.roc_auc,
                "cv_roc_auc_mean": m.cv_roc_auc_mean,
                "cv_roc_auc_std": m.cv_roc_auc_std,
                "train_samples": m.train_samples,
                "test_samples": m.test_samples,
                "trained_at": m.trained_at,
            }
            for m in rows
        ]
        filename = "churnguard_model_metrics_report"

    if format == "json":
        return JSONResponse(
            content={"report_type": report_type, "record_count": len(data), "data": data},
            headers={"Content-Disposition": f'attachment; filename="{filename}.json"'},
        )

    fieldnames = list(data[0].keys()) if data else ["message"]
    stream = dicts_to_csv_stream(data if data else [{"message": "No records found"}], fieldnames)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'},
    )
