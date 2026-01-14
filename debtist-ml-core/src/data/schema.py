import pandera as pa
from pandera.typing import Series
from src.config import config

# Define strict schema for Input Data
TrainingSchema = pa.DataFrameSchema({
    "amount_paid": pa.Column(float, nullable=True, coerce=True), # Raw target source
    # Categoricals
    "country_code": pa.Column(str, checks=pa.Check.isin(["DE", "FR", "NL", "BE", "AT"])),
    "debtor_segment": pa.Column(str, checks=pa.Check.isin(["B2B", "B2C"])),
    # Numerics
    "original_amount": pa.Column(float, checks=pa.Check.ge(0)), # Must be positive
    "initial_dpd": pa.Column(int, checks=pa.Check.ge(0)),
    
    # Optional: Check for drift using hypothesis testing (advanced usage)
    # "feature_x": pa.Column(float, checks=pa.Check.in_range(0, 100))
}, coerce=True)

def validate_training_data(df):
    try:
        return TrainingSchema.validate(df)
    except pa.errors.SchemaError as e:
        raise ValueError(f"Data Validation Failed: {e}")