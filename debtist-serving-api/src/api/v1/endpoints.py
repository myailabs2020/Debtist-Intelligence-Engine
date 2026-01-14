from fastapi import APIRouter, HTTPException, Depends, Request
from src.schemas.requests import ScoreRequest
from src.schemas.responses import ScoreResponse
from src.services.feature_store import FeatureService
from src.services.model_loader import ModelService
from src.core.security import get_api_key
import time
from src.schemas.requests import BatchScoreRequest
from typing import List
from src.services.guardrails import DataGuard

router = APIRouter()

def get_feature_store():
    return FeatureService()

@router.post("/score", response_model=ScoreResponse)
async def score_case(
    request: ScoreRequest, 
    features_service: FeatureService = Depends(get_feature_store),
    api_key: str = Depends(get_api_key) # 1. Security Enforced
):
    start_time = time.time()
    
    # 2. Resilient Fetch (Never crashes)
    features_df, is_fallback = features_service.get_online_features(request.case_id)
    is_valid = DataGuard.validate_features(features_df)
    if not is_valid:
        # Force fallback logic if data is corrupted
        is_fallback = True
        
    # 3. Inference
    try:
        prob, decile = ModelService.predict(features_df)
        # Don't generate reasons if we are in fallback mode (they would be fake)
        reasons = [] if is_fallback else ModelService.explain(features_df)
    except Exception as e:
        # Ultimate safety net: Return a neutral score instead of 500
        # (Debtist app prefers a neutral score over an API Error)
        return ScoreResponse(
            case_id=request.case_id,
            probability_pay_90d=0.5,
            risk_decile=5,
            model_version="emergency_fallback",
            is_fallback=True,
            execution_time_ms=(time.time() - start_time) * 1000
        )

    total_time = (time.time() - start_time) * 1000

    return ScoreResponse(
        case_id=request.case_id,
        probability_pay_90d=round(prob, 4),
        risk_decile=decile,
        model_version=ModelService._version,
        reasons=reasons,
        is_fallback=is_fallback,
        execution_time_ms=round(total_time, 2)
    )

@router.post("/score/batch", response_model=List[ScoreResponse])
async def score_cases_batch(
    request: BatchScoreRequest,
    features_service: FeatureService = Depends(get_feature_store),
    api_key: str = Depends(get_api_key)
):
    start_time = time.time()
    
    # 1. Batch Fetch (1 Network Call)
    features_df, fallback_flags = features_service.get_online_features_batch(request.case_ids)
    
    # 2. Batch Inference (Vectorized operation in C++ backend of CatBoost)
    # This is MUCH faster than looping predict() in Python
    probs = ModelService._model.predict_proba(features_df)[:, 1]
    
    response_list = []
    total_time = (time.time() - start_time) * 1000
    
    for i, case_id in enumerate(request.case_ids):
        prob = probs[i]
        decile = max(1, min(10, int((1.0 - prob) * 10) + 1))
        
        response_list.append(ScoreResponse(
            case_id=case_id,
            probability_pay_90d=round(prob, 4),
            risk_decile=decile,
            model_version=ModelService._version,
            is_fallback=fallback_flags[i],
            execution_time_ms=round(total_time / len(request.case_ids), 2) # Amortized time
        ))
        
    return response_list