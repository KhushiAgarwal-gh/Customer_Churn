import pytest

from app.csv_utils import parse_and_validate_csv, sanitize_csv_cell, validate_csv_file_meta

VALID_HEADER = (
    "customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,"
    "InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,"
    "StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges,Churn"
)


def test_validate_csv_file_meta_rejects_bad_extensions_and_empty():
    with pytest.raises(ValueError, match="Only .csv"):
        validate_csv_file_meta("report.xlsx", 100, 10)
    with pytest.raises(ValueError, match="empty"):
        validate_csv_file_meta("data.csv", 0, 10)
    with pytest.raises(ValueError, match="maximum allowed size"):
        validate_csv_file_meta("big.csv", 11 * 1024 * 1024, 10)


def test_parse_valid_csv_with_blank_total_charges():
    content = (
        f"{VALID_HEADER}\n"
        "CUST-001,Female,0,Yes,No,0,Yes,No,DSL,Yes,No,No,Yes,No,No,One year,No,Mailed check,45.5,,No\n"
    ).encode("utf-8")
    valid, errors, total = parse_and_validate_csv(content, require_customer_id=True)
    assert total == 1
    assert len(valid) == 1
    assert len(errors) == 0
    assert valid[0]["TotalCharges"] == 0.0
    assert valid[0]["customerID"] == "CUST-001"


def test_parse_csv_missing_required_columns():
    content = b"customerID,gender,tenure\nCUST-001,Male,10\n"
    with pytest.raises(ValueError, match="Missing required column"):
        parse_and_validate_csv(content, require_customer_id=True)


def test_parse_csv_captures_invalid_row_values():
    content = (
        f"{VALID_HEADER}\n"
        "CUST-BAD,Female,5,Yes,No,200,Yes,No,Satellite,No,No,No,No,No,No,Month-to-month,Yes,Cash,-10,abc,Maybe\n"
        "CUST-OK,Male,0,No,No,12,Yes,No,Fiber optic,No,No,No,No,Yes,No,Month-to-month,Yes,Electronic check,79.9,958.8,Yes\n"
    ).encode("utf-8")
    valid, errors, total = parse_and_validate_csv(content, require_customer_id=True)
    assert total == 2
    assert len(valid) == 1
    assert len(errors) == 1
    assert errors[0]["customer_id"] == "CUST-BAD"
    assert len(errors[0]["errors"]) >= 4


def test_sanitize_csv_cell_prevents_formula_injection():
    assert sanitize_csv_cell("=SUM(A1:A2)") == "'=SUM(A1:A2)"
    assert sanitize_csv_cell("+12345") == "'+12345"
    assert sanitize_csv_cell("Normal text") == "Normal text"
