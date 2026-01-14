import os
from pydantic_settings import BaseSettings

class GovernanceSettings(BaseSettings):
    # GCP Config
    PROJECT_ID: str = os.getenv("GCP_PROJECT", "debtist-dev")
    BQ_DATASET_LOGS: str = "debtist_experiments"
    BQ_TABLE_ASSIGNMENTS: str = "assignments"
    BQ_DATASET_GOLD: str = "debtist_gold"
    
    # Paths (Relative to Monorepo root for Airflow)
    PHASE1_PATH: str = "/opt/airflow/dags/repo/debtist-data-foundation"
    PHASE2_PATH: str = "/opt/airflow/dags/repo/debtist-ml-core"
    
    # Drift Config
    DRIFT_REPORT_BUCKET: str = "debtist-monitoring-reports"
    REFERENCE_DATA_PATH: str = f"{PHASE2_PATH}/mlruns/0/latest/artifacts/training_data.parquet"
    
    # Compliance
    REDIS_HOST: str = "redis-service"
    REDIS_PORT: int = 6379

    class Config:
        env_file = ".env"

settings = GovernanceSettings()