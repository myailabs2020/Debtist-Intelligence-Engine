from feast import BigQuerySource
from debtist-data-foundation.config import settings

# OPTIMIZATION: Use a Subquery to limit scan size and pre-filter bad data
# We filter out payments with negative amounts (data errors) and 
# limit the history to relevant windows if applicable.

cases_query = f"""
    SELECT * FROM `{settings.PROJECT_ID}.{settings.DATASET_GOLD}.cases`
    WHERE created_timestamp >= TIMESTAMP('2020-01-01') -- Archival Policy
"""

payments_query = f"""
    SELECT * FROM `{settings.PROJECT_ID}.{settings.DATASET_GOLD}.payments`
    WHERE amount_paid > 0  -- Data Quality Filter
"""

case_details_source = BigQuerySource(
    name="gold_cases_source",
    query=cases_query,  # Changed from 'table' to 'query'
    timestamp_field="event_timestamp",
    created_timestamp_column="created_timestamp",
)

payments_source = BigQuerySource(
    name="gold_payments_source",
    query=payments_query, # Changed from 'table' to 'query'
    timestamp_field="event_timestamp",
)