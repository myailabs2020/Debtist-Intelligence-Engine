import sys
import os
from datetime import datetime, timedelta
from feast import FeatureStore
import logging

# Config & Path setup
sys.path.append(os.path.abspath("../../.."))
from debtist-data-foundation.config import settings

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger("Materializer")

REPO_PATH = "debtist-data-foundation/feature_store/feature_repo"

def run_incremental_load():
    """
    Loads data into Redis (Online Store) for low-latency inference.
    Only loads data from the last 24 hours (plus buffer) to keep it fast.
    """
    logger.info("Initializing Incremental Materialization...")
    store = FeatureStore(repo_path=REPO_PATH)

    # Define the time window
    # End date: Now
    # Start date: Now - 25 hours (1 hour overlap for safety)
    now = datetime.utcnow()
    start_date = now - timedelta(hours=25)

    logger.info(f"Materializing features from {start_date} to {now}...")

    try:
        # This command triggers Feast to query BigQuery and write to Redis
        store.materialize(
            start_date=start_date,
            end_date=now
        )
        logger.info("✅ Materialization Complete. Online Store is fresh.")
    except Exception as e:
        logger.error(f"❌ Materialization Failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    run_incremental_load()