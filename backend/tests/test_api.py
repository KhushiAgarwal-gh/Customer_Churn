import io

CSV_HEADER = (
    "customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,MultipleLines,"
    "InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,TechSupport,StreamingTV,"
    "StreamingMovies,Contract,PaperlessBilling,PaymentMethod,MonthlyCharges,TotalCharges,Churn"
)


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database_connected"] is True
    assert body["model_loaded"] is True
    assert body["best_model_name"] is not None


def test_customer_upload_listing_and_detail(client):
    csv_data = (
        f"{CSV_HEADER}\n"
        "API-001,Female,1,No,No,2,Yes,No,Fiber optic,No,No,No,No,Yes,Yes,Month-to-month,Yes,Electronic check,94.5,189.0,Yes\n"
        "API-002,Male,0,Yes,Yes,60,Yes,Yes,DSL,Yes,Yes,Yes,Yes,No,No,Two year,No,Bank transfer (automatic),65.0,3900.0,No\n"
    )
    upload_res = client.post(
        "/api/customers/upload",
        files={"file": ("sample_customers.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
    )
    assert upload_res.status_code == 201
    up = upload_res.json()
    assert up["inserted"] == 2
    assert up["invalid_rows"] == 0

    # List with search & filters
    list_res = client.get("/api/customers", params={"search": "API-001", "contract": "Month-to-month"})
    assert list_res.status_code == 200
    listed = list_res.json()
    assert listed["total"] == 1
    assert listed["items"][0]["customer_id"] == "API-001"

    # Detail
    detail_res = client.get("/api/customers/API-002")
    assert detail_res.status_code == 200
    assert detail_res.json()["contract"] == "Two year"

    # Not found
    missing_res = client.get("/api/customers/DOES-NOT-EXIST")
    assert missing_res.status_code == 404


def test_upload_rejects_invalid_file_type(client):
    res = client.post(
        "/api/customers/upload",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
    )
    assert res.status_code == 400


def test_dashboard_uses_database_data(client):
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    body = res.json()
    assert body["kpis"]["total_customers"] >= 2
    assert "contract_vs_churn" in body["charts"]
    assert "payment_method_vs_churn" in body["charts"]
    assert "demographics" in body["charts"]


def test_single_prediction_and_history(client):
    payload = {
        "customerID": "PRED-SINGLE-1",
        "gender": "Female",
        "SeniorCitizen": 1,
        "Partner": "No",
        "Dependents": "No",
        "tenure": 2,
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
        "MonthlyCharges": 98.75,
        "TotalCharges": 197.5,
    }
    res = client.post("/api/predict", json=payload)
    assert res.status_code == 201
    pred = res.json()
    assert pred["predicted_churn"] in ("Yes", "No")
    assert 0.0 <= pred["churn_probability"] <= 1.0
    assert pred["risk_category"] in ("Low", "Medium", "High")
    assert len(pred["key_factors"]) >= 1

    hist_res = client.get("/api/predictions", params={"source": "single", "search": "PRED-SINGLE-1"})
    assert hist_res.status_code == 200
    assert hist_res.json()["total"] >= 1


def test_batch_prediction_endpoint(client):
    csv_data = (
        f"{CSV_HEADER}\n"
        "BATCH-A,Female,0,No,No,1,Yes,No,Fiber optic,No,No,No,No,No,No,Month-to-month,Yes,Electronic check,75.0,75.0,\n"
        "BATCH-B,Male,0,Yes,Yes,70,Yes,Yes,DSL,Yes,Yes,Yes,Yes,Yes,Yes,Two year,No,Credit card (automatic),85.0,5950.0,\n"
    )
    res = client.post(
        "/api/predict/batch",
        files={"file": ("batch_test.csv", io.BytesIO(csv_data.encode("utf-8")), "text/csv")},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["valid_rows"] == 2
    assert body["invalid_rows"] == 0
    assert len(body["predictions"]) == 2
    assert body["predictions"][0]["churn_probability"] > body["predictions"][1]["churn_probability"]


def test_model_metrics_and_comparison_endpoints(client):
    m_res = client.get("/api/model/metrics")
    assert m_res.status_code == 200
    m = m_res.json()
    assert m["best_model_name"] in {"Logistic Regression", "Decision Tree", "Random Forest"}
    assert 0.0 < m["metrics"]["roc_auc"] <= 1.0

    c_res = client.get("/api/model/comparison")
    assert c_res.status_code == 200
    c = c_res.json()
    assert len(c["models"]) == 3


def test_reports_export_csv_and_json(client):
    for report_type in ("customers", "high_risk", "predictions", "model_metrics"):
        csv_res = client.get("/api/reports/export", params={"report_type": report_type, "format": "csv"})
        assert csv_res.status_code == 200
        assert "text/csv" in csv_res.headers["content-type"]

    json_res = client.get("/api/reports/export", params={"report_type": "model_metrics", "format": "json"})
    assert json_res.status_code == 200
    assert json_res.json()["record_count"] == 3
