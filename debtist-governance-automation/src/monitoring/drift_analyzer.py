import pandas as pd
import json
from google.cloud import storage, bigquery
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, TargetDriftPreset
from evidently.test_suite import TestSuite
from evidently.tests import TestShareOfMissingValues, TestNumberOfColumnsWithMissingValues
from datetime import datetime
from src.config.settings import settings
import logging
from src.monitoring.alerting import SlackAlert


logger = logging.getLogger("DriftMonitor")

class DriftAnalyzer:
    def __init__(self):
        self.bq_client = bigquery.Client(project=settings.PROJECT_ID)
        self.gcs_client = storage.Client(project=settings.PROJECT_ID)

    def load_reference_data(self) -> pd.DataFrame:
        """Loads the dataset used for the last training run."""
        # In Prod, this should load from DVC or MLflow Artifacts
        # For simplicity, we assume a fixed path or latest artifact
        logger.info(f"Loading reference data from {settings.REFERENCE_DATA_PATH}")
        return pd.read_parquet(settings.REFERENCE_DATA_PATH)

   

    def load_production_data(self, days=7) -> pd.DataFrame:
        """
        OPTIMIZATION: Use Sampling.
        Instead of scanning TBs of data, we scan a 10% sample (or fixed size).
        This reduces BQ costs by ~90% while maintaining statistical validity for drift.
        """
        logger.info("Loading production data (Sampled for Cost Optimization)...")
        
        query = f"""
            SELECT 
                a.prediction_score,
                JSON_VALUE(a.segment_data, '$.country') as country_code,
                JSON_VALUE(a.segment_data, '$.risk_decile') as initial_dpd
            FROM `{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.{settings.BQ_TABLE_ASSIGNMENTS}` a
            TABLESAMPLE SYSTEM (10 PERCENT) -- Enterprise Optimization
            WHERE a.assignment_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL {days} DAY)
            -- Optional: Limit to max 50k rows to cap memory usage in the container
            LIMIT 50000
        """
        return self.bq_client.query(query).to_dataframe()


    def _save_metrics_to_bq(self, report_dict: dict):
        """
        Saves key drift metrics to BigQuery for longitudinal dashboarding.
        """
        table_ref = f"{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.model_drift_history"
        
        # Extract global drift score
        metrics = report_dict["metrics"][0]["result"]
        dataset_drift = metrics["drift_share"]
        
        row = {
            "analysis_timestamp": datetime.utcnow().isoformat(),
            "model_version": "v1.0", # Fetch dynamically in prod
            "dataset_drift_share": dataset_drift,
            "drift_detected": metrics["dataset_drift"],
            "drifted_features_count": metrics["number_of_drifted_columns"],
            # Store full JSON detail for deep debugging if needed
            "detailed_metrics_json": json.dumps(metrics["drift_by_columns"])
        }
        
        # Auto-create table if not exists (Schema evolution handling)
        # In strictly managed env, use Terraform. Here we use schema-on-write logic or predefined.
        try:
            self.bq_client.insert_rows_json(table_ref, [row])
            logger.info("Drift metrics saved to BigQuery history.")
        except Exception as e:
            logger.error(f"Failed to save drift history: {e}")

    def run_analysis(self):
        ref_df = self.load_reference_data()
        curr_df = self.load_production_data()
        
        if curr_df.empty:
            logger.warning("No production data found for drift analysis.")
            return

        # 1. Define Report Structure
        data_drift_report = Report(metrics=[
            DataDriftPreset(),
            # TargetDriftPreset() # Enable if we have realized targets (latency lag exists)
        ])

        # 2. Run Calculation
        # Map columns to match reference schema
        # (Preprocessing would happen here to align schemas)
        logger.info("Running Evidently Drift Report...")
        data_drift_report.run(reference_data=ref_df, current_data=curr_df)
        
        # 3. Save Report to GCS
        report_html = data_drift_report.get_html()
        bucket = self.gcs_client.bucket(settings.DRIFT_REPORT_BUCKET)
        blob = bucket.blob("latest_drift_report.html")
        blob.upload_from_string(report_html, content_type="text/html")

        report_dict = data_drift_report.as_dict()
        self._save_metrics_to_bq(report_dict)
        
        # 4. Check for Alerting
        report_dict = data_drift_report.as_dict()
        drift_share = report_dict["metrics"][0]["result"]["drift_share"]
        
        if drift_share > 0.3: # If > 30% features drifted
            self._trigger_alert(drift_share)

    def _trigger_alert(self, score):
        msg = f"Data Drift detected in production. Drift Share: {score:.2%}. Check GCS Report."
        SlackAlert.send_alert("🚨 Model Drift Alert", msg, severity="CRITICAL")