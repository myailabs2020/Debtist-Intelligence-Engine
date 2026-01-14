import pandas as pd
import numpy as np
import logging
from src.config import config

logger = logging.getLogger(__name__)

class FairnessAuditor:
    @staticmethod
    def audit_segments(X_test, y_test, y_prob, protected_columns):
        """
        Calculates metrics per segment to check for bias.
        Focus: Calibration Error per segment. 
        If model over-estimates risk for 'Segment A' but under-estimates for 'Segment B',
        that is a fairness issue.
        """
        logger.info("Running Fairness Audit...")
        
        df = X_test.copy()
        df['target'] = y_test.values
        df['prob'] = y_prob
        df['pred_class'] = (y_prob > 0.5).astype(int)
        
        report = {}
        
        for col in protected_columns:
            if col not in df.columns:
                continue
                
            # Group by segment (e.g., Country: DE vs FR)
            # Calculate Mean Prediction vs Mean Actual (Calibration Gap)
            group_stats = df.groupby(col).agg(
                n=('target', 'count'),
                avg_pred=('prob', 'mean'),
                avg_actual=('target', 'mean')
            )
            
            group_stats['calibration_bias'] = group_stats['avg_pred'] - group_stats['avg_actual']
            
            # Check for specific segments having > 5% bias
            suspicious = group_stats[group_stats['calibration_bias'].abs() > 0.05]
            
            if not suspicious.empty:
                logger.warning(f"⚠️ Fairness Warning in {col}:\n{suspicious[['calibration_bias']]}")
                report[col] = "FAILED"
            else:
                report[col] = "PASSED"
                
        return report