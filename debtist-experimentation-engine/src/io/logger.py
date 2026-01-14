import json
import time
import uuid
import threading
import queue
import logging
from datetime import datetime
from prometheus_client import Counter
import signal
import sys


# Optional: Google Cloud Import (Mock safe)
try:
    from google.cloud import bigquery
except ImportError:
    bigquery = None

logger = logging.getLogger("ExperimentLogger")

ASSIGNMENT_COUNTER = Counter(
    'experiment_assignment_total', 
    'Total number of variant assignments',
    ['experiment_id', 'variant', 'is_holdout']
)


class AsyncExperimentLogger:
    def __init__(self, project_id=None, dataset="debtist_experiments", table="assignments"):
        self.queue = queue.Queue(maxsize=10000) # Buffer
        self.project_id = project_id
        self.dataset = dataset
        self.table = table
        self._stop_event = threading.Event()
        
        # Start Background Worker
        self.worker = threading.Thread(target=self._process_queue, daemon=True)
        self.worker.start()
        
        # BigQuery Client (Lazy Init)
        self.bq_client = None
        if project_id and bigquery:
            self.bq_client = bigquery.Client(project=project_id)
        signal.signal(signal.SIGTERM, self._shutdown_hook)
        signal.signal(signal.SIGINT, self._shutdown_hook)

    def log_assignment(self, case_id, decision, context, is_holdout=False):
        """
        Non-blocking log call. Puts item in queue and returns immediately.
        """
        ASSIGNMENT_COUNTER.labels(
            experiment_id=decision.experiment_id or "none",
            variant=decision.variant,
            is_holdout=str(is_holdout).lower()
        ).inc()

        payload = {
            "assignment_id": str(uuid.uuid4()),
            "case_id": case_id,
            "experiment_id": decision.experiment_id or "none",
            "variant": decision.variant,
            "assignment_timestamp": datetime.utcnow().isoformat(),
            "segment_data": json.dumps(context),
            "is_universal_holdout": is_holdout
        }
        
        try:
            self.queue.put_nowait(payload)
        except queue.Full:
            logger.error("Experiment Log Queue FULL. Dropping log to preserve latency.")

    def _process_queue(self):
        """
        Worker thread to batch insert into BigQuery.
        """
        batch = []
        while not self._stop_event.is_set():
            try:
                # Wait for items
                item = self.queue.get(timeout=1.0)
                batch.append(item)
                
                # Flush if batch is big enough
                if len(batch) >= 100:
                    self._flush(batch)
                    batch = []
            except queue.Empty:
                # Flush remaining if idle
                if batch:
                    self._flush(batch)
                    batch = []
                    
    def _flush(self, batch):
        if not self.bq_client:
            # Fallback to Stdout for dev/testing
            print(f"[AsyncLog] Flushed {len(batch)} assignments to stdout")
            return

        table_ref = f"{self.project_id}.{self.dataset}.{self.table}"
        try:
            errors = self.bq_client.insert_rows_json(table_ref, batch)
            if errors:
                logger.error(f"BQ Insert Errors: {errors}")
        except Exception as e:
            logger.error(f"Failed to flush experiment logs: {e}")


    def _shutdown_hook(self, signum, frame):
        logger.warning(f"Received Signal {signum}. Flushing Experiment Logs...")
        self._stop_event.set()
        
        # Process remaining items in queue
        remaining = []
        while not self.queue.empty():
            try:
                remaining.append(self.queue.get_nowait())
            except queue.Empty:
                break
        
        if remaining:
            self._flush(remaining)
        
        logger.info("Log Flush Complete. Exiting.")
        sys.exit(0)