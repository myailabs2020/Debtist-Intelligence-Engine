import os
from pydantic_settings import BaseSettings
from pydantic import Field

class MLConfig(BaseSettings):
    # Paths
    # Points to the output from Phase 1
    TRAIN_DATA_PATH: str = "../debtist-data-foundation/warehouse/training_dataset_v1.parquet"
    
    # MLflow
    MLFLOW_TRACKING_URI: str = "sqlite:///mlflow.db" 
    MLFLOW_EXPERIMENT_NAME: str = "debtist_propensity_v1"
    ARTIFACT_ROOT: str = "./mlruns" 

    # Model Hyperparams (Defaults)
    CATBOOST_ITERATIONS: int = 500
    CATBOOST_DEPTH: int = 6
    LEARNING_RATE: float = 0.05
    
    # Feature Config
    TARGET_COL: str = "target_paid" 
    CATEGORICAL_FEATURES: list = ["country_code", "debtor_segment", "industry_code"]
    NUMERICAL_FEATURES: list = ["original_amount", "initial_dpd"]

    # HPO Config
    ENABLE_TUNING: bool = True
    OPTUNA_TRIALS: int = 20 # Enterprise: usually 50-100
    
    # Governance
    MIN_AUC_THRESHOLD: float = 0.70 # Model rejected if below this
    CHAMPION_METRIC: str = "roc_auc"

    class Config:
        env_file = ".env"

config = MLConfig()