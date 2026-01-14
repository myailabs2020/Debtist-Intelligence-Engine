import pandas as pd
from datetime import timedelta, datetime
from feast import FeatureStore
import sys
import os
import logging
import numpy as np

# Add project root to path
sys.path.append(os.path.abspath("../../.."))
from debtist-data-foundation.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TimeMachine")

class DataGuard:
    """Enterprise Data Quality Guardrails"""
    
    @staticmethod
    def validate(df: pd.DataFrame):
        logger.info("Running Data Quality Guardrails...")
        
        # Rule 1: No negative target variables (impossible in reality)
        if (df['amount_paid'] < 0).any():
            raise ValueError("DQ ERROR: Found negative payment amounts!")
            
        # Rule 2: Completeness Check
        # Ensure we didn't drop too many rows during the join
        if df.empty:
            raise ValueError("DQ ERROR: Dataset is empty after Time-Travel join!")
            
        # Rule 3: Cardinality Check (e.g., Country Code)
        # If 'country_code' is suddenly all NULL, something is wrong upstream
        if 'country_code' in df.columns:
            null_rate = df['country_code'].isnull().mean()
            if null_rate > 0.1: # Max 10% missing allowed
                raise ValueError(f"DQ ERROR: Country Code missing rate {null_rate:.2%} exceeds threshold!")
        
        logger.info("✅ Data Quality Checks Passed.")

# Path to Feature Repo
REPO_PATH = "debtist-data-foundation/feature_store/feature_repo"

def run_enterprise_snapshot():
    logger.info("Initializing Feast Feature Store (GCP Mode)...")
    store = FeatureStore(repo_path=REPO_PATH)

    # 1. Define Cohort (The Spine)
    # In enterprise, this query is usually complex (e.g., "Closed cases from last year")
    # We query BQ directly to get the spine.
    from google.cloud import bigquery
    bq_client = bigquery.Client(project=settings.PROJECT_ID)
    
    sql_cohort = f"""
        SELECT case_id, created_timestamp 
        FROM `{settings.PROJECT_ID}.{settings.DATASET_GOLD}.cases`
        WHERE created_timestamp < TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 90 DAY)
        LIMIT 1000
    """
    
    logger.info("Fetching cohort spine from BigQuery...")
    spine_df = bq_client.query(sql_cohort).to_dataframe()
    
    # 2. Set "Observation Point" -> 30 Days after creation
    spine_df['event_timestamp'] = spine_df['created_timestamp'] + timedelta(days=30)
    
    # 3. Request Features
    logger.info(f"Generating Point-in-Time Features for {len(spine_df)} entities...")
    
    # Feast generates the SQL to join efficiently in BigQuery
    training_arrow = store.get_historical_features(
        entity_df=spine_df[['case_id', 'event_timestamp']],
        features=[
            "case_details:country_code",
            "case_details:original_amount",
            "case_details:debtor_segment",
            "payment_history:amount_paid", 
        ]
    ).to_arrow()

    # Convert to Pandas with Memory Optimization
    training_df = training_arrow.to_pandas()

    # 4. Post-Processing & Downcasting (Memory Optimization)
    logger.info("Optimizing memory usage (Downcasting types)...")
    
    # Float64 -> Float32 (50% memory savings)
    fcols = training_df.select_dtypes('float').columns
    training_df[fcols] = training_df[fcols].astype(np.float32)
    
    # Int64 -> Int32
    icols = training_df.select_dtypes('integer').columns
    training_df[icols] = training_df[icols].astype(np.int32)
    
    # Object -> Category (Huge savings for Country/Segment)
    cat_cols = ['country_code', 'debtor_segment']
    for col in cat_cols:
        if col in training_df.columns:
            training_df[col] = training_df[col].astype('category')

    # Handle Nulls after type conversion
    if 'amount_paid' in training_df.columns:
        training_df['amount_paid'] = training_df['amount_paid'].fillna(0.0)

    try:
        DataGuard.validate(training_df)
    except ValueError as e:
        logger.error(str(e))
        # In production, we might send a Slack alert here
        sys.exit(1) # Stop the pipeline. Do not save bad data.

    avg_payment = training_df['amount_paid'].mean()
    logger.info(f"Dataset generated. Avg 30d Payment: {avg_payment:.2f}")

    # 6. Save to GCS or BigQuery for Training
    # (Here saving locally for Phase 2 handover, but in Prod we save to GCS)
    output_path = "debtist-data-foundation/warehouse/training_dataset_v1.parquet"
    training_df.to_parquet(output_path)
    logger.info(f"Training dataset saved to {output_path}")

if __name__ == "__main__":
    run_enterprise_snapshot()