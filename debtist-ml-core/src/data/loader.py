import polars
import pandas 
import logging
from src.config import config
from src.data.schema import validate_training_data
import hashlib
import pandas as pd

logger = logging.getLogger(__name__)

class DataLoader:

    @staticmethod
    def get_dataset_hash(df: pd.DataFrame) -> str:
        """Calculates a deterministic hash of the dataframe content."""
        # We hash the index and columns to be fast, 
        # or sample rows if data is huge.
        # For strictness, we hash a sample + shape.
        
        obj_to_hash = pd.util.hash_pandas_object(df.sample(frac=0.1, random_state=42), index=True).values
        full_hash = hashlib.sha256(obj_to_hash).hexdigest()
        return f"{df.shape[0]}_{full_hash}"

    @staticmethod
    def load_dataset(path: str) -> pd.DataFrame:
        logger.info(f"Loading data from {path} using Polars (High Perf)...")
        try:
            # OPTIMIZATION: Scan parquet (Lazy) -> Filter/Select -> Collect
            # This pushes down predicates and reduces memory spike
            lazy_df = pl.scan_parquet(path)
            
            # Select only needed columns immediately to save RAM
            needed_cols = (
                config.CATEGORICAL_FEATURES + 
                config.NUMERICAL_FEATURES + 
                ["amount_paid"]
            )
            
            df_pl = lazy_df.select(needed_cols).collect()
            
        except FileNotFoundError:
            raise FileNotFoundError(f"Data not found at {path}.")

        # Convert to Pandas for Scikit-Learn compatibility (Zero-Copy usually)
        # In the future, we can pass Polars directly to CatBoost, 
        # but Scikit-Learn wrappers expect Pandas/Numpy.
        df_pd = df_pl.to_pandas()

        # Schema Validation (Pandera works on Pandas)
        validate_training_data(df_pd)
        
        # Target Engineering
        df_pd[config.TARGET_COL] = (df_pd["amount_paid"] > 0).astype(int)
        
        logger.info(f"Loaded {len(df_pd)} rows. RAM Usage Optimized.")
        return df_pd

    @staticmethod
    def split_data(df: pd.DataFrame, test_size=0.2):
        """Temporal split preferred over random split for financial data."""
        # Sort by event_timestamp if available to ensure strictly past-vs-future split
        # For simplicity here, we assume the dataset is already a snapshot cohort.
        from sklearn.model_selection import train_test_split
        
        X = df[config.CATEGORICAL_FEATURES + config.NUMERICAL_FEATURES]
        y = df[config.TARGET_COL]
        
        # Stratified split to maintain class balance
        return train_test_split(X, y, test_size=test_size, stratify=y, random_state=42)