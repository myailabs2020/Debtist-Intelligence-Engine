from datetime import datetime
from src.models.experiment import ExperimentConfig

class EligibilityEngine:
    @staticmethod
    def check_eligibility(case_context: dict, exp: ExperimentConfig) -> bool:
        if not exp.is_active:
            return False
        # Time Check
        now = datetime.utcnow()
        if exp.start_date and now < exp.start_date:
            return False
        if exp.end_date and now > exp.end_date:
            return False
            
        # 1. Country Check
        if case_context.get("country_code") not in exp.target_countries:
            return False
            
        # 2. Segment Check
        if case_context.get("debtor_segment") not in exp.target_segments:
            return False
            
        if exp.target_countries and case_context.get("country_code") not in exp.target_countries:
            return False
            
        if exp.target_segments and case_context.get("debtor_segment") not in exp.target_segments:
            return False
        
        # 3. Risk Score Check (Phase 2 Model Output)
        risk_decile = case_context.get("risk_decile")
        if exp.min_risk_decile and risk_decile < exp.min_risk_decile:
            return False
        if exp.max_risk_decile and risk_decile > exp.max_risk_decile:
            return False
            
        return True