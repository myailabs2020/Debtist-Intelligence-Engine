from pydantic import BaseModel, Field

class ScoreRequest(BaseModel):
    case_id: str = Field(..., description="Unique Case Identifier (e.g., CASE_12345)", min_length=3)
    
    class Config:
        json_schema_extra = {
            "example": {
                "case_id": "CASE_00123"
            }
        }

class BatchScoreRequest(BaseModel):
    case_ids: List[str] = Field(..., max_length=100, description="Max 100 cases per batch")