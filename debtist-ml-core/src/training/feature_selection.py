from catboost import CatBoostClassifier, Pool
import pandas as pd
import logging
from src.config import config

logger = logging.getLogger(__name__)

class FeatureSelector:
    @staticmethod
    def select_features(X, y):
        """
        Trains a quick model to determine feature importance 
        and drops features with 0 importance.
        """
        logger.info("Running Feature Selection...")
        
        # Quick train
        model = CatBoostClassifier(
            iterations=50, 
            depth=4, 
            cat_features=config.CATEGORICAL_FEATURES, 
            verbose=0,
            allow_writing_files=False
        )
        
        # Cast categoricals
        X_copy = X.copy()
        for col in config.CATEGORICAL_FEATURES:
            X_copy[col] = X_copy[col].astype(str)
            
        model.fit(X_copy, y)
        
        # Get Importance
        importance = pd.DataFrame({
            'feature': X.columns,
            'importance': model.get_feature_importance()
        })
        
        # Filter (Keep features with importance > 0.1)
        # In a real enterprise setup, use SHAP based selection or Boruta
        selected = importance[importance['importance'] > 0.0]['feature'].tolist()
        
        dropped = set(X.columns) - set(selected)
        if dropped:
            logger.info(f"Dropped {len(dropped)} useless features: {dropped}")
        else:
            logger.info("No features dropped.")
            
        return selected