"""Strict CSV validation, parsing, and safe export helpers."""
from __future__ import annotations

import csv
import io
import math
from typing import Any, Dict, Iterable, List, Tuple

import pandas as pd

from app.features import RAW_FEATURE_COLUMNS

ALLOWED_EXTENSIONS = {".csv"}
ALLOWED_CONTENT_TYPES = {
    "text/csv",
    "application/csv",
    "application/vnd.ms-excel",
    "text/plain",
    "application/octet-stream",
}

REQUIRED_FEATURE_COLUMNS = [col for col in RAW_FEATURE_COLUMNS if col != "TotalCharges"]
OPTIONAL_COLUMNS = ["customerID", "TotalCharges", "Churn"]

VALID_CATEGORIES = {
    "gender": {"Female", "Male"},
    "Partner": {"Yes", "No"},
    "Dependents": {"Yes", "No"},
    "PhoneService": {"Yes", "No"},
    "MultipleLines": {"Yes", "No", "No phone service"},
    "InternetService": {"DSL", "Fiber optic", "No"},
    "OnlineSecurity": {"Yes", "No", "No internet service"},
    "OnlineBackup": {"Yes", "No", "No internet service"},
    "DeviceProtection": {"Yes", "No", "No internet service"},
    "TechSupport": {"Yes", "No", "No internet service"},
    "StreamingTV": {"Yes", "No", "No internet service"},
    "StreamingMovies": {"Yes", "No", "No internet service"},
    "Contract": {"Month-to-month", "One year", "Two year"},
    "PaperlessBilling": {"Yes", "No"},
    "PaymentMethod": {
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)",
    },
}

# Case-insensitive alias lookup -> canonical column name
_COLUMN_ALIASES = {col.lower(): col for col in (RAW_FEATURE_COLUMNS + OPTIONAL_COLUMNS)}
_COLUMN_ALIASES.update(
    {
        "customer_id": "customerID",
        "senior_citizen": "SeniorCitizen",
        "phone_service": "PhoneService",
        "multiple_lines": "MultipleLines",
        "internet_service": "InternetService",
        "online_security": "OnlineSecurity",
        "online_backup": "OnlineBackup",
        "device_protection": "DeviceProtection",
        "tech_support": "TechSupport",
        "streaming_tv": "StreamingTV",
        "streaming_movies": "StreamingMovies",
        "paperless_billing": "PaperlessBilling",
        "payment_method": "PaymentMethod",
        "monthly_charges": "MonthlyCharges",
        "total_charges": "TotalCharges",
    }
)


def validate_csv_file_meta(filename: str | None, size_bytes: int, max_size_mb: int) -> None:
    if not filename:
        raise ValueError("Uploaded file must have a valid filename.")
    lower = filename.lower()
    if not any(lower.endswith(ext) for ext in ALLOWED_EXTENSIONS):
        raise ValueError("Invalid file type. Only .csv files are accepted.")
    if size_bytes == 0:
        raise ValueError("Uploaded CSV file is empty.")
    max_bytes = max_size_mb * 1024 * 1024
    if size_bytes > max_bytes:
        raise ValueError(f"File exceeds maximum allowed size of {max_size_mb} MB.")


def parse_and_validate_csv(
    content: bytes,
    require_customer_id: bool = False,
    max_rows: int = 10000,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], int]:
    """Parse CSV bytes and validate schema + row values.

    Returns:
        (valid_rows, errors, total_rows)
    """
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = content.decode("latin-1")
        except Exception as exc:
            raise ValueError("Unable to decode CSV file. Please upload a UTF-8 encoded CSV.") from exc

    if not text.strip():
        raise ValueError("Uploaded CSV file contains no data.")

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Malformed CSV structure: {exc}") from exc

    if df.empty:
        raise ValueError("Uploaded CSV file has a header but no data rows.")

    if len(df) > max_rows:
        raise ValueError(f"CSV has {len(df)} rows, exceeding the maximum allowed {max_rows} rows.")

    # Normalize column headers using canonical aliases
    rename_map = {}
    for col in df.columns:
        key = str(col).strip().lower()
        if key in _COLUMN_ALIASES:
            rename_map[col] = _COLUMN_ALIASES[key]
    df = df.rename(columns=rename_map)

    required_cols = list(REQUIRED_FEATURE_COLUMNS)
    if require_customer_id:
        required_cols = ["customerID"] + required_cols

    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing_cols)}. "
            f"Expected IBM Telco Customer Churn schema."
        )

    valid_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []

    for idx, raw_row in df.iterrows():
        row_num = int(idx) + 2  # 1-indexed header + row
        row_errors: List[str] = []

        cid = str(raw_row.get("customerID", "")).strip()
        if require_customer_id and not cid:
            row_errors.append("customerID is blank")
        elif not cid:
            cid = f"BATCH-{int(idx) + 1:05d}"

        # SeniorCitizen
        sc_raw = str(raw_row.get("SeniorCitizen", "")).strip()
        try:
            sc_val = int(float(sc_raw))
            if sc_val not in (0, 1):
                raise ValueError()
        except ValueError:
            row_errors.append(f"SeniorCitizen must be 0 or 1 (got '{sc_raw}')")
            sc_val = 0

        # tenure
        tenure_raw = str(raw_row.get("tenure", "")).strip()
        try:
            tenure_val = int(float(tenure_raw))
            if tenure_val < 0 or tenure_val > 120:
                raise ValueError()
        except ValueError:
            row_errors.append(f"tenure must be an integer between 0 and 120 (got '{tenure_raw}')")
            tenure_val = 0

        # MonthlyCharges
        mc_raw = str(raw_row.get("MonthlyCharges", "")).strip()
        try:
            mc_val = float(mc_raw)
            if math.isnan(mc_val) or math.isinf(mc_val) or mc_val < 0:
                raise ValueError()
        except ValueError:
            row_errors.append(f"MonthlyCharges must be a non-negative number (got '{mc_raw}')")
            mc_val = 0.0

        # TotalCharges (optional/nullable when blank for tenure==0)
        tc_raw = str(raw_row.get("TotalCharges", "")).strip() if "TotalCharges" in df.columns else ""
        tc_val: float | None
        if tc_raw == "":
            tc_val = 0.0 if tenure_val == 0 else None
        else:
            try:
                parsed_tc = float(tc_raw)
                if math.isnan(parsed_tc) or math.isinf(parsed_tc) or parsed_tc < 0:
                    raise ValueError()
                tc_val = parsed_tc
            except ValueError:
                row_errors.append(f"TotalCharges must be blank or a non-negative number (got '{tc_raw}')")
                tc_val = None

        # Categoricals (case-insensitive normalization to canonical label)
        normalized_cats: Dict[str, str] = {}
        for col, allowed in VALID_CATEGORIES.items():
            val = str(raw_row.get(col, "")).strip()
            lookup = {a.lower(): a for a in allowed}
            if val.lower() in lookup:
                normalized_cats[col] = lookup[val.lower()]
            else:
                row_errors.append(f"{col} has invalid value '{val}'")

        # Optional Churn label
        churn_val: str | None = None
        if "Churn" in df.columns:
            ch_raw = str(raw_row.get("Churn", "")).strip()
            if ch_raw == "":
                churn_val = None
            elif ch_raw.lower() in ("yes", "1", "true"):
                churn_val = "Yes"
            elif ch_raw.lower() in ("no", "0", "false"):
                churn_val = "No"
            else:
                row_errors.append(f"Churn must be Yes, No, or blank (got '{ch_raw}')")

        if row_errors:
            if len(errors) < 50:
                errors.append({"row": row_num, "customer_id": cid, "errors": row_errors})
            continue

        clean_record: Dict[str, Any] = {
            "customerID": cid,
            "SeniorCitizen": sc_val,
            "tenure": tenure_val,
            "MonthlyCharges": round(mc_val, 2),
            "TotalCharges": round(tc_val, 2) if tc_val is not None else None,
            "Churn": churn_val,
            **normalized_cats,
        }
        valid_rows.append(clean_record)

    return valid_rows, errors, int(len(df))


def sanitize_csv_cell(value: Any) -> Any:
    """Prevent CSV formula injection in downloaded exports."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def dicts_to_csv_stream(rows: Iterable[Dict[str, Any]], fieldnames: List[str]) -> io.StringIO:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        safe_row = {k: sanitize_csv_cell(row.get(k, "")) for k in fieldnames}
        writer.writerow(safe_row)
    buffer.seek(0)
    return buffer
