from datetime import timedelta
from feast import FeatureView, Field
from feast.types import Float32, String, Int64
from .entities import case
from .sources import case_details_source, payments_source

common_tags = {
    "owner": "data-science-team",
    "cost_center": "receivables-ai"
}

# 1. Feature View: Static Case Details
# This maps 1:1 with the Gold Table
case_details_fv = FeatureView(
    name="case_details",
    entities=[case],
    ttl=timedelta(days=365*5), # Features valid for 5 years
    schema=[
        Field(name="country_code", dtype=String),
        Field(name="original_amount", dtype=Float32),
        Field(name="debtor_segment", dtype=String),
        Field(name="initial_dpd", dtype=Int64),
    ],
    online=True,
    source=case_details_source,
    tags={
        **common_tags, 
        "privacy_level": "medium", 
        "contains_pii": "false" 
    }
)

# 2. Feature View: Payment Aggregates (Time Window)
# In a real enterprise setup, we use BatchFeatureView or a SQL query source 
# that aggregates on the fly. Here we define a view that pulls raw payment data.
# Note: For complex window aggregates (sum last 90d), we usually create an 
# intermediate SQL view or use Feast's On-Demand transformations.
#
# Below shows a direct mapping. See SQL definition in warehouse for pre-aggregation approach.
payments_fv = FeatureView(
    name="payment_history",
    entities=[case],
    ttl=timedelta(days=30), 
    schema=[
        Field(name="amount_paid", dtype=Float32),
        Field(name="status", dtype=String),
    ],
    online=True,
    source=payments_source,
)