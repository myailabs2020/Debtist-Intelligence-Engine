import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from google.cloud import bigquery
import logging
import sys
import os

# Import Config
sys.path.append(os.path.abspath("../../.."))
from debtist-data-foundation.config import settings

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def push_to_bigquery(df: pd.DataFrame, table_name: str):
    """Efficiently pushes Pandas DF to BigQuery"""
    client = bigquery.Client(project=settings.PROJECT_ID)
    table_id = f"{settings.PROJECT_ID}.{settings.DATASET_GOLD}.{table_name}"
    
    job_config = bigquery.LoadJobConfig(
        write_disposition="WRITE_TRUNCATE", # Reset data for seeding
    )
    
    logger.info(f"Uploading {len(df)} rows to {table_id}...")
    job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
    job.result() # Wait for completion
    logger.info(f"Success: Loaded {table_id}")

def generate_and_load():
    logger.info("Starting Enterprise Data Seeder...")
    
    # --- Logic from previous step (Shortened for brevity) ---
    n_cases = 5000 # Increased scale
    case_ids = [f"CASE_{i:05d}" for i in range(n_cases)]
    base_date = datetime.now() - timedelta(days=730)
    created_dates = [base_date + timedelta(days=np.random.randint(0, 700)) for _ in range(n_cases)]
    
    cases_df = pd.DataFrame({
        "case_id": case_ids,
        "created_timestamp": created_dates,
        "event_timestamp": created_dates, 
        "country_code": np.random.choice(["DE", "FR", "NL"], n_cases),
        "original_amount": np.round(np.random.uniform(50, 5000, n_cases), 2),
        "debtor_segment": np.random.choice(["B2B", "B2C"], n_cases, p=[0.3, 0.7]),
        "industry_code": np.random.choice(["TECH", "RETAIL", "LOGISTICS"], n_cases),
        "initial_dpd": np.random.randint(30, 365, n_cases)
    })
    
    # Ensure timestamps are compliant for BQ
    cases_df['created_timestamp'] = cases_df['created_timestamp'].astype('datetime64[ns]')
    cases_df['event_timestamp'] = cases_df['event_timestamp'].astype('datetime64[ns]')

    # Generate Payments
    payment_rows = []
    for idx, row in cases_df.iterrows():
        if np.random.random() < 0.4:
            pay_date = row["created_timestamp"] + timedelta(days=np.random.randint(10, 50))
            payment_rows.append({
                "payment_id": f"PAY_{idx}_{np.random.randint(1000,9999)}",
                "case_id": row["case_id"],
                "event_timestamp": pay_date,
                "amount_paid": np.round(row["original_amount"] * np.random.uniform(0.1, 0.5), 2),
                "status": "COMPLETED"
            })
    payments_df = pd.DataFrame(payment_rows)
    payments_df['event_timestamp'] = payments_df['event_timestamp'].astype('datetime64[ns]')

    # --- PUSH TO CLOUD ---
    push_to_bigquery(cases_df, "cases")
    push_to_bigquery(payments_df, "payments")

if __name__ == "__main__":
    generate_and_load()