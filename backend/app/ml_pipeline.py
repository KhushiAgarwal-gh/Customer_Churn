"""Genuine ML training, EDA, evaluation, and artifact generation pipeline for ChurnGuard."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from app.config import get_settings
from app.features import (
    CATEGORICAL_FEATURES,
    NUMERIC_FEATURES,
    RAW_FEATURE_COLUMNS,
    TelcoFeatureEngineer,
)

logger = logging.getLogger(__name__)


def load_raw_dataset(csv_path: str | Path) -> pd.DataFrame:
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found at {path}")
    df = pd.read_csv(path)
    return df


def inspect_and_eda(df: pd.DataFrame, plots_dir: Path) -> Dict[str, Any]:
    """Perform genuine exploratory data analysis and save plots."""
    plots_dir.mkdir(parents=True, exist_ok=True)
    work = df.copy()
    raw_missing = {k: int(v) for k, v in work.isna().sum().items()}
    blank_total_charges = int(
        (work["TotalCharges"].astype(str).str.strip() == "").sum()
        if "TotalCharges" in work.columns
        else 0
    )
    duplicate_rows = int(work.duplicated().sum())
    duplicate_ids = int(work["customerID"].duplicated().sum()) if "customerID" in work.columns else 0

    work["TotalCharges_num"] = pd.to_numeric(work["TotalCharges"], errors="coerce")
    churn_binary = (work["Churn"].astype(str).str.strip().str.lower() == "yes").astype(int)

    summary = {
        "total_rows": int(len(work)),
        "total_columns": int(len(df.columns)),
        "raw_missing_values": raw_missing,
        "blank_total_charges_strings": blank_total_charges,
        "duplicate_rows": duplicate_rows,
        "duplicate_customer_ids": duplicate_ids,
        "churn_counts": {
            "Churned": int(churn_binary.sum()),
            "Retained": int((1 - churn_binary).sum()),
        },
        "churn_rate_pct": round(float(churn_binary.mean() * 100.0), 2),
        "numeric_summary": {
            col: {
                "mean": round(float(work[src].mean()), 2),
                "median": round(float(work[src].median()), 2),
                "std": round(float(work[src].std()), 2),
                "min": round(float(work[src].min()), 2),
                "max": round(float(work[src].max()), 2),
            }
            for col, src in [
                ("tenure", "tenure"),
                ("MonthlyCharges", "MonthlyCharges"),
                ("TotalCharges", "TotalCharges_num"),
            ]
        },
        "churn_by_contract": {},
        "churn_by_internet": {},
        "churn_by_payment": {},
    }

    for key, col in [
        ("churn_by_contract", "Contract"),
        ("churn_by_internet", "InternetService"),
        ("churn_by_payment", "PaymentMethod"),
    ]:
        grouped = work.assign(_churn=churn_binary).groupby(col)["_churn"].agg(["count", "sum", "mean"])
        summary[key] = {
            str(idx): {
                "total": int(row["count"]),
                "churned": int(row["sum"]),
                "churn_rate_pct": round(float(row["mean"] * 100.0), 2),
            }
            for idx, row in grouped.iterrows()
        }

    # Plot 1: Churn distribution
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(figsize=(6, 4))
    counts = work["Churn"].value_counts()
    colors = ["#0f766e", "#e11d48"]
    bars = ax.bar(counts.index, counts.values, color=colors, width=0.55)
    ax.set_title("Customer Churn Distribution", fontsize=12, fontweight="bold")
    ax.set_ylabel("Number of Customers")
    for bar in bars:
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 80,
            f"{int(bar.get_height()):,}",
            ha="center",
            fontsize=10,
            fontweight="bold",
        )
    plt.tight_layout()
    fig.savefig(plots_dir / "churn_distribution.png", dpi=130)
    plt.close(fig)

    # Plot 2: Numeric correlation heatmap
    corr_df = pd.DataFrame({
        "SeniorCitizen": pd.to_numeric(work["SeniorCitizen"], errors="coerce"),
        "tenure": pd.to_numeric(work["tenure"], errors="coerce"),
        "MonthlyCharges": pd.to_numeric(work["MonthlyCharges"], errors="coerce"),
        "TotalCharges": work["TotalCharges_num"],
        "Churn": churn_binary,
    }).dropna()
    fig, ax = plt.subplots(figsize=(6.5, 5))
    sns.heatmap(corr_df.corr(), annot=True, fmt=".2f", cmap="coolwarm", center=0, ax=ax)
    ax.set_title("Numeric Feature Correlation Heatmap", fontsize=12, fontweight="bold")
    plt.tight_layout()
    fig.savefig(plots_dir / "correlation_heatmap.png", dpi=130)
    plt.close(fig)

    return summary


def build_preprocessor() -> ColumnTransformer:
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, NUMERIC_FEATURES),
            ("cat", categorical_pipeline, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def _downsample_roc(fpr: np.ndarray, tpr: np.ndarray, max_points: int = 60) -> List[Dict[str, float]]:
    if len(fpr) <= max_points:
        indices = np.arange(len(fpr))
    else:
        indices = np.unique(np.linspace(0, len(fpr) - 1, max_points).astype(int))
    return [
        {"fpr": round(float(fpr[i]), 4), "tpr": round(float(tpr[i]), 4)}
        for i in indices
    ]


def _extract_feature_importance(pipeline: Pipeline, top_n: int = 15) -> List[Dict[str, Any]]:
    preprocess: ColumnTransformer = pipeline.named_steps["preprocess"]
    model = pipeline.named_steps["model"]

    feature_names: List[str] = list(NUMERIC_FEATURES)
    cat_encoder: OneHotEncoder = preprocess.named_transformers_["cat"].named_steps["onehot"]
    feature_names.extend(cat_encoder.get_feature_names_out(CATEGORICAL_FEATURES).tolist())

    if hasattr(model, "feature_importances_"):
        raw_scores = np.asarray(model.feature_importances_, dtype=float)
        importance_type = "gini_importance"
    elif hasattr(model, "coef_"):
        raw_scores = np.abs(np.asarray(model.coef_, dtype=float).ravel())
        importance_type = "abs_coefficient"
    else:
        return []

    total = raw_scores.sum()
    normalized = raw_scores / total if total > 0 else raw_scores

    items = []
    for name, raw_val, norm_val in zip(feature_names, raw_scores, normalized):
        clean_name = (
            name.replace("num__", "")
            .replace("cat__", "")
            .replace("_", " ")
            .strip()
        )
        items.append(
            {
                "feature": name,
                "label": clean_name,
                "importance": round(float(norm_val), 5),
                "raw_score": round(float(raw_val), 5),
                "type": importance_type,
            }
        )

    items.sort(key=lambda x: x["importance"], reverse=True)
    return items[:top_n]


def _save_evaluation_plots(results: List[Dict[str, Any]], best_result: Dict[str, Any], plots_dir: Path) -> None:
    plots_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # Model comparison bar chart
    names = [r["model_name"] for r in results]
    metrics = ["accuracy", "precision", "recall", "f1_score", "roc_auc"]
    metric_labels = ["Accuracy", "Precision", "Recall", "F1-Score", "ROC-AUC"]
    x = np.arange(len(metrics))
    width = 0.25

    fig, ax = plt.subplots(figsize=(9, 4.8))
    palette = ["#4f46e5", "#0f766e", "#f59e0b"]
    for idx, r in enumerate(results):
        vals = [r[m] for m in metrics]
        ax.bar(x + (idx - 1) * width, vals, width, label=r["model_name"], color=palette[idx % len(palette)])
    ax.set_xticks(x)
    ax.set_xticklabels(metric_labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Model Performance Comparison (Test Set)", fontsize=12, fontweight="bold")
    ax.legend()
    plt.tight_layout()
    fig.savefig(plots_dir / "model_comparison.png", dpi=130)
    plt.close(fig)

    # ROC curves
    fig, ax = plt.subplots(figsize=(6.5, 5))
    for idx, r in enumerate(results):
        curve = r["roc_curve"]
        ax.plot(
            [p["fpr"] for p in curve],
            [p["tpr"] for p in curve],
            label=f"{r['model_name']} (AUC = {r['roc_auc']:.4f})",
            color=palette[idx % len(palette)],
            linewidth=2,
        )
    ax.plot([0, 1], [0, 1], "k--", linewidth=1, label="Random Baseline")
    ax.set_xlabel("False Positive Rate")
    ax.set_ylabel("True Positive Rate")
    ax.set_title("ROC Curves Comparison", fontsize=12, fontweight="bold")
    ax.legend(loc="lower right")
    plt.tight_layout()
    fig.savefig(plots_dir / "roc_curves.png", dpi=130)
    plt.close(fig)

    # Confusion matrices
    fig, axes = plt.subplots(1, len(results), figsize=(4.5 * len(results), 3.8))
    if len(results) == 1:
        axes = [axes]
    for ax, r in zip(axes, results):
        cm = np.array(r["confusion_matrix"])
        sns.heatmap(
            cm,
            annot=True,
            fmt="d",
            cmap="Blues",
            cbar=False,
            xticklabels=["Retained", "Churned"],
            yticklabels=["Retained", "Churned"],
            ax=ax,
        )
        ax.set_title(r["model_name"], fontsize=11, fontweight="bold")
        ax.set_xlabel("Predicted")
        ax.set_ylabel("Actual")
    plt.tight_layout()
    fig.savefig(plots_dir / "confusion_matrices.png", dpi=130)
    plt.close(fig)

    # Feature importance for best model
    fi = best_result.get("feature_importance", [])[:12]
    if fi:
        fig, ax = plt.subplots(figsize=(8, 5))
        labels = [item["label"] for item in reversed(fi)]
        vals = [item["importance"] for item in reversed(fi)]
        ax.barh(labels, vals, color="#4f46e5")
        ax.set_xlabel("Normalized Importance")
        ax.set_title(f"Top Feature Importances — {best_result['model_name']}", fontsize=12, fontweight="bold")
        plt.tight_layout()
        fig.savefig(plots_dir / "feature_importance.png", dpi=130)
        plt.close(fig)


def train_and_evaluate(
    csv_path: str | Path | None = None,
    artifacts_dir: str | Path | None = None,
) -> Dict[str, Any]:
    settings = get_settings()
    csv_file = Path(csv_path or settings.DATA_PATH)
    out_dir = Path(artifacts_dir or settings.ARTIFACTS_DIR)
    plots_dir = out_dir / "plots"
    out_dir.mkdir(parents=True, exist_ok=True)
    plots_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Loading dataset from %s", csv_file)
    raw_df = load_raw_dataset(csv_file)

    # Exploratory Data Analysis
    eda_summary = inspect_and_eda(raw_df, plots_dir)
    with open(out_dir / "eda_summary.json", "w", encoding="utf-8") as f:
        json.dump(eda_summary, f, indent=2)

    # Prepare features & target (keep TotalCharges raw so pipeline handles coercion + imputation with zero leakage)
    clean_df = raw_df.dropna(subset=["Churn"]).copy()
    clean_df["Churn"] = clean_df["Churn"].astype(str).str.strip()
    clean_df = clean_df[clean_df["Churn"].isin(["Yes", "No"])].copy()

    X = clean_df[RAW_FEATURE_COLUMNS].copy()
    y = (clean_df["Churn"] == "Yes").astype(int).values

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    candidate_models: List[Tuple[str, Any]] = [
        (
            "Logistic Regression",
            LogisticRegression(max_iter=1000, C=1.0, random_state=42),
        ),
        (
            "Decision Tree",
            DecisionTreeClassifier(max_depth=6, min_samples_leaf=20, random_state=42),
        ),
        (
            "Random Forest",
            RandomForestClassifier(
                n_estimators=250,
                max_depth=10,
                min_samples_leaf=5,
                random_state=42,
                n_jobs=-1,
            ),
        ),
    ]

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results: List[Dict[str, Any]] = []
    trained_pipelines: Dict[str, Pipeline] = {}

    for model_name, estimator in candidate_models:
        logger.info("Training pipeline: %s", model_name)
        pipeline = Pipeline(
            steps=[
                ("features", TelcoFeatureEngineer()),
                ("preprocess", build_preprocessor()),
                ("model", estimator),
            ]
        )

        cv_scores = cross_val_score(pipeline, X_train, y_train, cv=cv, scoring="roc_auc", n_jobs=1)

        pipeline.fit(X_train, y_train)
        y_pred = pipeline.predict(X_test)
        y_proba = pipeline.predict_proba(X_test)[:, 1]

        acc = float(accuracy_score(y_test, y_pred))
        prec = float(precision_score(y_test, y_pred, zero_division=0))
        rec = float(recall_score(y_test, y_pred, zero_division=0))
        f1 = float(f1_score(y_test, y_pred, zero_division=0))
        auc = float(roc_auc_score(y_test, y_proba))
        cm = confusion_matrix(y_test, y_pred).tolist()
        fpr, tpr, _ = roc_curve(y_test, y_proba)

        feature_importance = _extract_feature_importance(pipeline, top_n=15)

        entry = {
            "model_name": model_name,
            "accuracy": round(acc, 4),
            "precision": round(prec, 4),
            "recall": round(rec, 4),
            "f1_score": round(f1, 4),
            "roc_auc": round(auc, 4),
            "cv_roc_auc_mean": round(float(cv_scores.mean()), 4),
            "cv_roc_auc_std": round(float(cv_scores.std()), 4),
            "confusion_matrix": cm,
            "roc_curve": _downsample_roc(fpr, tpr, max_points=60),
            "feature_importance": feature_importance,
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
        }
        results.append(entry)
        trained_pipelines[model_name] = pipeline
        logger.info(
            "%s -> Acc: %.4f | Prec: %.4f | Rec: %.4f | F1: %.4f | ROC-AUC: %.4f",
            model_name,
            acc,
            prec,
            rec,
            f1,
            auc,
        )

    # Select best model by ROC-AUC, tie-break by F1-score
    best_result = max(results, key=lambda r: (r["roc_auc"], r["f1_score"]))
    best_name = best_result["model_name"]
    best_pipeline = trained_pipelines[best_name]

    model_file = out_dir / "best_model.joblib"
    joblib.dump(best_pipeline, model_file)

    _save_evaluation_plots(results, best_result, plots_dir)

    metadata = {
        "best_model_name": best_name,
        "selection_criterion": "roc_auc (tie-breaker: f1_score)",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(len(clean_df)),
        "train_rows": int(len(X_train)),
        "test_rows": int(len(X_test)),
        "positive_rate_train": round(float(y_train.mean()), 4),
        "positive_rate_test": round(float(y_test.mean()), 4),
        "raw_features": RAW_FEATURE_COLUMNS,
        "engineered_features": [
            "avg_monthly_spend",
            "tenure_group",
            "num_services",
            "has_security_or_support",
            "is_auto_pay",
            "charge_per_service",
            "total_to_expected_ratio",
        ],
        "models": results,
    }

    metadata_file = out_dir / "model_metadata.json"
    with open(metadata_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    logger.info("Saved best model (%s) to %s", best_name, model_file)
    return metadata


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    result = train_and_evaluate()
    print(f"\nBest Model: {result['best_model_name']}")
    for m in result["models"]:
        print(
            f"  {m['model_name']:20s} | Acc={m['accuracy']:.4f} | Prec={m['precision']:.4f} "
            f"| Rec={m['recall']:.4f} | F1={m['f1_score']:.4f} | AUC={m['roc_auc']:.4f} "
            f"| CV-AUC={m['cv_roc_auc_mean']:.4f}±{m['cv_roc_auc_std']:.4f}"
        )
