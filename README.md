# ChurnGuard — Customer Churn Prediction & Analytics Platform

ChurnGuard is a production-ready, full-stack Customer Churn Prediction and Retention Analytics Platform powered by **React (Vite + Tailwind CSS + Recharts)**, **FastAPI + SQLAlchemy**, **PostgreSQL / SQLite**, and a leak-free **Scikit-learn ML Pipeline** trained on the authentic **IBM Telco Customer Churn dataset (7,043 records)**.

---

## Key Features

- **Real Analytics Dashboard (`Overview` & `Customer Analytics`)** — Live KPIs (Total, Churned, Retained, Churn Rate, High-Risk Customers, Monthly Revenue at Risk) and interactive Recharts visualizations computed directly from database records.
- **Customer Management** — Searchable, filterable, paginated customer directory with contract, tenure, churn status, and ML risk-tier filters, customer detail modal, what-if prediction shortcut, and validated CSV ingestion.
- **Single & Batch Churn Prediction** — Real-time probability scoring, risk classification (`Low`, `Medium`, `High`), grounded risk drivers, drag-and-drop CSV batch scoring with column/row validation, and downloadable CSV output.
- **Model Performance Diagnostics** — Actual held-out evaluation metrics across **Logistic Regression**, **Decision Tree**, and **Random Forest**, including grouped comparison chart, overlaid ROC curves, switchable confusion matrices, feature importances, and generated Matplotlib/Seaborn analysis plots.
- **Prediction History & Upload Audit** — Persistent database storage for single predictions, batch runs, model evaluations, and CSV upload logs.
- **Reports & Exports** — Live CSV/JSON downloads with CSV formula-injection protection.

---

## Actual ML Evaluation Results

Trained on the IBM Telco Customer Churn dataset (`7,043` rows · stratified `80/20` split: `5,634` train / `1,409` test · 5-fold stratified cross-validation · zero data leakage via Scikit-learn `Pipeline` + `ColumnTransformer`).

| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC | 5-Fold CV AUC |
|---|---:|---:|---:|---:|---:|---:|
| **Logistic Regression** *(Selected)* | **80.06%** | **65.66%** | **52.14%** | **58.12%** | **0.8430** | **0.8456 ± 0.0120** |
| Random Forest | 79.63% | 65.05% | 50.27% | 56.71% | 0.8422 | 0.8461 ± 0.0092 |
| Decision Tree | 79.84% | 65.31% | 51.34% | 57.49% | 0.8269 | 0.8223 ± 0.0051 |

**Dataset Highlights:**
- `7,043` total customer records (`5,174` retained, `1,869` churned — `26.54%` churn rate)
- `11` blank `TotalCharges` strings cleaned (where `tenure == 0`) inside the pipeline
- `0` duplicate rows or duplicate customer IDs
- Highest churn segments: Month-to-month contracts (`42.71%`), Electronic check payments (`45.29%`), Fiber optic internet (`41.89%`)

---

## Project Structure

```
Customer_Churn/
├── backend/
│   ├── app/
│   │   ├── config.py          # Pydantic settings & env vars
│   │   ├── database.py        # SQLAlchemy engine & safe schema init
│   │   ├── models.py          # Customer, Prediction, ModelEvaluation, UploadHistory
│   │   ├── schemas.py         # Pydantic v2 validation schemas
│   │   ├── features.py        # Reusable leak-free TelcoFeatureEngineer transformer
│   │   ├── ml_pipeline.py     # Training, EDA, evaluation, plots & joblib export
│   │   ├── predictor.py       # Thread-safe model loader & inference service
│   │   ├── csv_utils.py       # Strict CSV validation & safe export utilities
│   │   ├── seed.py            # Idempotent DB seeding & ML scoring
│   │   └── main.py            # FastAPI app & REST endpoints
│   ├── data/                  # Authentic IBM Telco Customer Churn CSV
│   ├── ml_artifacts/          # Saved joblib model, metadata JSON, EDA JSON & plots
│   ├── tests/                 # ML, CSV, DB, and API pytest suite
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── api/client.js      # Axios client & API methods
│   │   ├── components/        # Layout, Toast, StatCard, Modal, RiskBadge, CsvDropzone
│   │   └── pages/             # All 8 connected SaaS pages
│   ├── vercel.json
│   └── .env.example
├── render.yaml
└── .gitignore
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health, DB connectivity, and ML model status |
| `GET` | `/api/dashboard` | Live KPI metrics & chart aggregations |
| `GET` | `/api/customers` | Paginated, searchable, filterable customers |
| `GET` | `/api/customers/{customer_id}` | Single customer details |
| `POST` | `/api/customers/upload` | Validated CSV import + automatic ML risk scoring |
| `POST` | `/api/predict` | Single customer churn prediction (persisted) |
| `POST` | `/api/predict/batch` | Batch CSV validation & prediction (persisted) |
| `GET` | `/api/predictions` | Paginated prediction history |
| `GET` | `/api/uploads` | CSV upload audit history |
| `GET` | `/api/model/metrics` | Best model evaluation metrics, CM, ROC & EDA |
| `GET` | `/api/model/comparison` | All trained models comparison data |
| `GET` | `/api/model/plots/{plot_name}` | Generated Matplotlib/Seaborn PNG plots |
| `GET` | `/api/reports/export` | Export `customers`, `high_risk`, `predictions`, or `model_metrics` (`csv`/`json`) |

Swagger Docs: `/docs` · ReDoc: `/redoc`

---

## Local Development

### 1. Backend
```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
python -m app.ml_pipeline        # Trains & saves best_model.joblib + plots
uvicorn app.main:app --reload    # Runs at http://127.0.0.1:8000
```

Run tests:
```bash
pytest -v
```

### 2. Frontend
```bash
cd frontend
npm install
npm run dev                      # Runs at http://localhost:5173
```

Vite automatically proxies `/api` requests to `http://127.0.0.1:8000`.

---

## Production Deployment

### Backend + PostgreSQL on Render
1. Push this repository to GitHub.
2. In Render, click **New → Blueprint** and select this repository (`render.yaml` provisions both the Docker FastAPI web service and Render PostgreSQL database).
3. Set `CORS_ORIGINS` to your deployed Vercel frontend URL (e.g. `https://churnguard.vercel.app`).
4. Verify `https://<your-render-url>/api/health` and `https://<your-render-url>/docs`.

*(Alternative: Use a free Neon PostgreSQL connection string as `DATABASE_URL`.)*

### Frontend on Vercel
1. Import the repository into Vercel and set **Root Directory** to `frontend`.
2. Add environment variable:
   - `VITE_API_BASE_URL=https://<your-render-url>` (no trailing slash)
3. Deploy — `frontend/vercel.json` handles SPA client-side routing automatically.

---

## Security Practices
- Environment-based secrets (`.env.example` included, `.env` gitignored)
- No database credentials exposed to the frontend
- File extension, size (`10 MB`), row count (`10,000`), and schema/type validation on all CSV uploads
- CSV formula-injection neutralization on exported CSV files
- Non-root Docker runtime user
