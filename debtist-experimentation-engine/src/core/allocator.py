from src.core.hashing import Hasher

# ENTERPRISE: Constants
UNIVERSAL_HOLDOUT_SALT = "global_holdout_v1"
UNIVERSAL_HOLDOUT_PERCENT = 1.0 # 1% of all traffic

class TrafficAllocator:
    @staticmethod
    def is_universal_holdout(case_id: str) -> bool:
        """
        Checks if this case belongs to the Global Control Group.
        If TRUE, they should NEVER be assigned a Treatment.
        """
        score = Hasher.get_hash_score(case_id, UNIVERSAL_HOLDOUT_SALT)
        # 0-99 (First 100 basis points)
        return score < (UNIVERSAL_HOLDOUT_PERCENT * 100)

    @staticmethod
    def allocate(case_id: str, experiment_config: dict) -> str:
        # 1. Safety Check: Universal Holdout
        if TrafficAllocator.is_universal_holdout(case_id):
            return "control"

        # 2. Experiment Allocation
        salt = experiment_config.get("salt", "default")
        bucket_score = Hasher.get_hash_score(case_id, salt)
        
        current_threshold = 0
        variants = experiment_config.get("variants", {})
        
        # Validation: Ensure sum is close to 100
        total = sum(variants.values())
        if abs(total - 100.0) > 0.01: 
             # Safe Fallback
            return "control"

        for variant_name, percentage in variants.items():
            basis_points = percentage * 100
            if current_threshold <= bucket_score < (current_threshold + basis_points):
                return variant_name
            current_threshold += basis_points
            
        return "control"