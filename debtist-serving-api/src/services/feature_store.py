from feast import FeatureStore
from src.core.config import settings
from src.core.logging import logger
import pandas as pd
import time
from cachetools import TTLCache, cached
from tenacity import retry, stop_after_attempt, wait_fixed

# 1. In-Memory Cache (Hold 1000 items for 60s)
# Reduces Redis load for frequent access to same cases
feature_cache = TTLCache(maxsize=1000, ttl=settings.CACHE_TTL_SEC)

class FeatureService:
    def __init__(self):
        try:
            self.store = FeatureStore(repo_path=settings.FEAST_REPO_PATH)
            self.feature_refs = list(settings.DEFAULT_FEATURES.keys())
        except Exception as e:
            logger.critical(f"Failed to load Feature Store config: {e}")
            raise

    # 2. Retry Logic (Try 2 times, then fail to fallback)
    @retry(stop=stop_after_attempt(2), wait=wait_fixed(0.1), reraise=True)
    def _fetch_from_redis(self, case_id: str):
        return self.store.get_online_features(
            features=self.feature_refs,
            entity_rows=[{"case_id": case_id}]
        ).to_dict()

    @cached(cache=feature_cache)
    def get_online_features(self, case_id: str) -> (pd.DataFrame, bool):
        """
        Returns: (Features DataFrame, is_fallback Boolean)
        """
        start = time.time()
        
        try:
            # Attempt Live Fetch
            feature_dict = self._fetch_from_redis(case_id)
            
            # Convert dictionary of lists to DF (Feast standard output format)
            # Feast returns {col: [val]}, we grab index 0
            cleaned_dict = {k: v[0] for k, v in feature_dict.items()}
            
            # Fill Nones with Defaults
            for k, v in cleaned_dict.items():
                if v is None:
                    cleaned_dict[k] = settings.DEFAULT_FEATURES[k]
            
            df = pd.DataFrame([cleaned_dict])
            return df, False

        except Exception as e:
            # 3. Circuit Breaker / Fallback Strategy
            logger.error(f"⚠️ Feature Store Outage for {case_id}: {e}. Using Defaults.")
            df = pd.DataFrame([settings.DEFAULT_FEATURES])
            return df, True
        
    # Add batch fetch method
    @retry(stop=stop_after_attempt(2), wait=wait_fixed(0.1), reraise=True)
    def get_online_features_batch(self, case_ids: list) -> (pd.DataFrame, list):
        """
        Returns: (Features DF, List of fallback_flags)
        """
        try:
            # Feast supports batch retrieval naturally
            feature_dict = self.store.get_online_features(
                features=self.feature_refs,
                entity_rows=[{"case_id": cid} for cid in case_ids]
            ).to_dict()
            
            df = pd.DataFrame(feature_dict)
            
            # Handle defaults for missing data
            df.fillna(value=settings.DEFAULT_FEATURES, inplace=True)
            
            # In batch, we assume successful connection means no fallback
            # Real implementation might check per-row validity
            return df, [False] * len(df)
            
        except Exception as e:
            logger.error(f"Batch Feature Store Outage: {e}")
            # Fallback: Return DataFrame of defaults
            defaults = [settings.DEFAULT_FEATURES] * len(case_ids)
            return pd.DataFrame(defaults), [True] * len(case_ids)