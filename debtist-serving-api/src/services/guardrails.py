import pandas as pd
from fastapi import HTTPException
from src.core.logging import logger

class DataGuard:
    @staticmethod
    def validate_features(df: pd.DataFrame):
        """
        Sanity checks inputs. Unlike training validation (which stops pipeline),
        inference validation can either 'Clamp' values or raise Alerts.
        """
        # Rule 1: Amounts must be positive
        if (df['case_details:original_amount'] < 0).any():
            logger.warning("Guardrail Triggered: Negative Amount detected. Clamping to 0.")
            df.loc[df['case_details:original_amount'] < 0, 'case_details:original_amount'] = 0

        # Rule 2: Essential features must not be NaN (if Imputer failed)
        # Check specific critical columns
        critical_cols = ['case_details:country_code']
        if df[critical_cols].isnull().any().any():
            # We can't fix missing country, so we might reject or fallback
            logger.error("Guardrail Failure: Critical feature missing.")
            # Option A: Raise Error
            # raise HTTPException(status_code=400, detail="Invalid Feature Vector")
            
            # Option B: Enterprise approach -> Return 'fallback' flag so we give default score
            return False 

        return True