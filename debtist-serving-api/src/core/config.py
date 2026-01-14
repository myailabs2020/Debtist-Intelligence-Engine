import os
from pydantic_settings import BaseSettings
from typing import Dict, Any

class Settings(BaseSettings):
    APP_NAME: str = "Debtist Scoring API"
    ENV: str = "prod"
    API_V1_STR: str = "/api/v1"
    
    # Security
    API_KEY: str = "debtist-secret-api-key-change-me" # In prod, inject via Secret Manager
    
    MODEL_PATH: str = "../debtist-ml-core/mlruns/0/latest/artifacts/model"
    FEAST_REPO_PATH: str = "../debtist-data-foundation/feature_store/feature_repo"
    
    # Resiliency
    REDIS_TIMEOUT_SEC: float = 0.5  # Fail fast
    CACHE_TTL_SEC: int = 60         # Cache features for 60s
    
    # Degraded Mode Defaults (If Feast fails, use these averages)
    # These should match the training data medians/modes
    DEFAULT_FEATURES: Dict[str, Any] = {
        "case_details:country_code": "DE",
        "case_details:original_amount": 150.0,
        "case_details:debtor_segment": "B2C",
        "case_details:initial_dpd": 45
    }

    class Config:
        env_file = ".env"

settings = Settings()