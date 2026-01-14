import uuid
import json
from datetime import datetime
from google.cloud import bigquery
from src.config.settings import settings
import logging

logger = logging.getLogger("AuditLogger")

class ComplianceAuditLogger:
    def __init__(self):
        self.bq_client = bigquery.Client(project=settings.PROJECT_ID)
        self.table_ref = f"{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.compliance_audit"

    def log_event(self, case_id: str, action: str, status: str, systems: dict, error: str = None):
        """
        Writes immutable audit log to BigQuery.
        """
        row = {
            "event_id": str(uuid.uuid4()),
            "event_timestamp": datetime.utcnow().isoformat(),
            "case_id": case_id,
            "action": action, # e.g. "GDPR_DELETE"
            "status": status, # "SUCCESS", "PARTIAL_FAILURE"
            "systems_affected": json.dumps(systems),
            "error_details": error
        }
        
        try:
            errors = self.bq_client.insert_rows_json(self.table_ref, [row])
            if errors:
                logger.error(f"Failed to write Audit Log: {errors}")
        except Exception as e:
            # Critical failure: If we can't audit, we have a compliance risk
            logger.critical(f"FATAL: Audit Log Failure: {e}")