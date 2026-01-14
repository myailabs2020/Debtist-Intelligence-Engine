from pydantic import BaseModel, Field, model_validator
from typing import Dict, List, Optional, Set
from datetime import datetime

class ExperimentConfig(BaseModel):
    id: str
    name: str
    salt: str
    layer_id: str = "default" # New: For Mutual Exclusion
    is_active: bool
    
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    
    target_countries: List[str] = Field(default_factory=list)
    target_segments: List[str] = Field(default_factory=list)
    min_risk_decile: Optional[int] = None
    max_risk_decile: Optional[int] = None
    
    variants: Dict[str, float]
    # Maps Variant Name -> List of Case IDs to force
    force_inclusion: Dict[str, Set[str]] = Field(default_factory=dict)
    
    # List of Case IDs to force into Control/Exclude completely
    force_exclusion: Set[str] = Field(default_factory=set)

    # OPTIMIZATION: Shadow Mode (Dry Run)
    # If True, we calculate assignment and Log it, but return "control" to the app.
    is_shadow_mode: bool = False
    randomization_unit: str = "case_id"
    target_countries: Set[str] = Field(default_factory=set) 
    target_segments: Set[str] = Field(default_factory=set)

    @model_validator(mode='after')
    def validate_allocation(self):
        # 1. Check Sum of Variants (Must be 100.0 +/- 0.01)
        total = sum(self.variants.values())
        if abs(total - 100.0) > 0.01:
            raise ValueError(f"Experiment {self.id}: Variants must sum to 100%, got {total}%")
        
        # 2. Check Logic ranges
        if self.min_risk_decile and self.max_risk_decile:
            if self.min_risk_decile > self.max_risk_decile:
                raise ValueError(f"Experiment {self.id}: min_risk > max_risk")
                
        return self
    
class ExperimentDecision(BaseModel):
    experiment_id: Optional[str] = None
    variant: str = "control" # Default action
    is_participating: bool = False