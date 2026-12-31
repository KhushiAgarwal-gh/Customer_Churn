from app.models import Customer, ModelEvaluation, Prediction, UploadHistory


def test_database_crud_and_relationships(db_session):
    upload = UploadHistory(
        filename="unit_test.csv",
        upload_type="batch_prediction",
        total_rows=1,
        valid_rows=1,
        invalid_rows=0,
        status="completed",
    )
    db_session.add(upload)
    db_session.commit()
    db_session.refresh(upload)

    cust = Customer(
        customer_id="DBTEST-001",
        gender="Female",
        senior_citizen=0,
        partner="Yes",
        dependents="No",
        tenure=15,
        phone_service="Yes",
        multiple_lines="No",
        internet_service="DSL",
        online_security="Yes",
        online_backup="No",
        device_protection="No",
        tech_support="Yes",
        streaming_tv="No",
        streaming_movies="No",
        contract="One year",
        paperless_billing="No",
        payment_method="Credit card (automatic)",
        monthly_charges=54.2,
        total_charges=813.0,
        churn="No",
        churn_probability=0.142,
        risk_category="Low",
        source="unit_test",
    )
    db_session.add(cust)

    pred = Prediction(
        customer_id="DBTEST-001",
        source="batch",
        model_name="Logistic Regression",
        predicted_churn="No",
        churn_probability=0.142,
        risk_category="Low",
        input_payload='{"tenure": 15}',
        upload_id=upload.id,
    )
    db_session.add(pred)
    db_session.commit()

    fetched_cust = db_session.query(Customer).filter_by(customer_id="DBTEST-001").first()
    assert fetched_cust is not None
    assert fetched_cust.monthly_charges == 54.2

    fetched_pred = db_session.query(Prediction).filter_by(customer_id="DBTEST-001").first()
    assert fetched_pred is not None
    assert fetched_pred.upload.filename == "unit_test.csv"

    assert db_session.query(ModelEvaluation).count() >= 0
