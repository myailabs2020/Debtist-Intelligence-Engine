from datetime import datetime
import redis
from google.cloud import bigquery
from src.config.settings import settings
import logging
from src.compliance.audit_logger import ComplianceAuditLogger
logger = logging.getLogger("GDPRHandler")

class GDPRService:
    def __init__(self):
        self.bq_client = bigquery.Client(project=settings.PROJECT_ID)
        self.redis_client = redis.Redis(
            host=settings.REDIS_HOST, 
            port=settings.REDIS_PORT, 
            decode_responses=True
        )
        self.audit_logger = ComplianceAuditLogger()
        
    def queue_deletion_request(self, case_id: str):
        """
        API calls this: Fast insert into queue table.
        """
        table_ref = f"{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.gdpr_queue"
        row = {
            "case_id": case_id,
            "status": "PENDING",
            "request_timestamp": datetime.utcnow().isoformat()
        }
        self.bq_client.insert_rows_json(table_ref, [row])

    def process_deletion_queue(self, batch_size=100):
        """
        Worker calls this: Processes pending deletions in batches.
        """
        # Fetch pending
        query = f"""
            SELECT case_id FROM `{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.gdpr_queue`
            WHERE status = 'PENDING'
            LIMIT {batch_size}
        """
        pending = self.bq_client.query(query).to_dataframe()
        
        if pending.empty:
            logger.info("No pending GDPR requests.")
            return

        logger.info(f"Processing batch of {len(pending)} GDPR requests...")
        
        for case_id in pending['case_id']:
            # Call the synchronous logic defined in previous step
            success = self.execute_deletion_request(case_id)
            
            # Update Queue Status
            new_status = "COMPLETED" if success else "ERROR"
            update_q = f"""
                UPDATE `{settings.PROJECT_ID}.{settings.BQ_DATASET_LOGS}.gdpr_queue`
                SET status = '{new_status}', processed_at = CURRENT_TIMESTAMP()
                WHERE case_id = '{case_id}'
            """
            self.bq_client.query(update_q).result()