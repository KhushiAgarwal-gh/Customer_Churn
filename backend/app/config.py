from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "ChurnGuard API"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = f"sqlite:///{(BASE_DIR / 'churnguard.db').as_posix()}"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    DATA_PATH: str = str(BASE_DIR / "data" / "WA_Fn-UseC_-Telco-Customer-Churn.csv")
    ARTIFACTS_DIR: str = str(BASE_DIR / "ml_artifacts")

    MAX_UPLOAD_SIZE_MB: int = 10
    MAX_UPLOAD_ROWS: int = 10000
    HIGH_RISK_THRESHOLD: float = 0.65
    MEDIUM_RISK_THRESHOLD: float = 0.35

    SEED_ON_STARTUP: bool = True
    TRAIN_IF_MISSING: bool = True
    LOG_LEVEL: str = "INFO"

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]
        return origins or ["*"]

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url

    @property
    def model_path(self) -> Path:
        return Path(self.ARTIFACTS_DIR) / "best_model.joblib"

    @property
    def metadata_path(self) -> Path:
        return Path(self.ARTIFACTS_DIR) / "model_metadata.json"

    @property
    def eda_path(self) -> Path:
        return Path(self.ARTIFACTS_DIR) / "eda_summary.json"

    @property
    def plots_dir(self) -> Path:
        return Path(self.ARTIFACTS_DIR) / "plots"


@lru_cache
def get_settings() -> Settings:
    return Settings()
