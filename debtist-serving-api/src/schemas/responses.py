from pydantic import BaseModel, Field
from typing import List

class ReasonCode(BaseModel):
    feature: str
    impact: str
    description: str

class ScoreResponse(BaseModel):
    case_id: str
    probability_pay_90d: float
    risk_decile: int
    model_version: str
    reasons: List[ReasonCode] = []
    
    # Enterprise Metadata
    is_fallback: bool = Field(..., description="True if default values used due to system error")
    execution_time_ms: float