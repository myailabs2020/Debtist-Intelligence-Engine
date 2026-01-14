import sys
import os
sys.path.append(os.path.abspath("../../..")) # Allow import of config
from debtist-data-foundation.config import settings

template = f"""
project: debtist_ai_platform
registry: gs://{settings.BUCKET_REGISTRY}/registry.db
provider: gcp
offline_store:
    type: bigquery
    dataset: {settings.DATASET_FEAST}
online_store:
    type: redis
    connection_string: "{settings.REDIS_HOST}:{settings.REDIS_PORT}"
entity_key_serialization_version: 2
"""

with open("feature_store.yaml", "w") as f:
    f.write(template)
print("Generated feature_store.yaml from environment settings.")