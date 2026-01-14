from pydantic_settings import BaseSettings
from pydantic import Field
import os

class Settings(BaseSettings):
    # Environment
    ENV: str = Field("dev", description="dev, staging, or prod")
    PROJECT_ID: str = Field(..., description="GCP Project ID")
    REGION: str = "europe-west3"

    # Infrastructure
    DATASET_GOLD: str = "debtist_gold"
    DATASET_FEAST: str = "debtist_feast_metadata"
    BUCKET_REGISTRY: str = Field(..., description="GCS Bucket for Feast Registry")
    
    # Feature Store
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

# Singleton instance
settings = Settings()