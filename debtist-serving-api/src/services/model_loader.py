import os
import joblib
import mlflow.sklearn
import numpy as np
import pandas as pd
import onnxruntime as ort
from typing import Tuple, List, Union, Optional, Dict

from fastapi import BackgroundTasks
from starlette.concurrency import run_in_threadpool

from src.core.config import settings
from src.core.logging import logger

class ModelService:
    """
    Singleton service to manage Model Loading, Inference (ONNX/Pickle), 
    and Shadow Mode operations.
    """
    # Champion Model (The one serving traffic)
    _champion_session: Optional[ort.InferenceSession] = None
    _champion_sklearn = None
    _version: str = "unloaded"
    _is_onnx: bool = False

    # Challenger Model (The one running in Shadow Mode)
    _challenger_session: Optional[ort.InferenceSession] = None
    _challenger_version: str = "none"

    @classmethod
    def load_model(cls):
        """
        Loads the Champion model (prioritizing ONNX) and optionally a Challenger model.
        Should be called on app startup.
        """
        logger.info("Initializing Model Service...")

        # --- 1. Load Champion Model ---
        champion_path = settings.MODEL_PATH
        onnx_path = os.path.join(champion_path, "model.onnx")
        pkl_path = os.path.join(champion_path, "model.pkl")

        # Try ONNX first (Hardware Accelerated)
        if os.path.exists(onnx_path):
            try:
                logger.info(f"Loading Champion (ONNX) from {onnx_path}...")
                cls._champion_session = ort.InferenceSession(onnx_path)
                cls._version = "v1.0-ONNX"
                cls._is_onnx = True
                logger.info("✅ Champion Model (ONNX) loaded.")
            except Exception as e:
                logger.error(f"Failed to load ONNX model: {e}. Falling back to Pickle.")

        # Fallback to Pickle / MLflow
        if not cls._is_onnx:
            try:
                if os.path.exists(pkl_path):
                    logger.info(f"Loading Champion (Pickle) from {pkl_path}...")
                    cls._champion_sklearn = joblib.load(pkl_path)
                else:
                    logger.info(f"Loading Champion (MLflow) from {champion_path}...")
                    cls._champion_sklearn = mlflow.sklearn.load_model(champion_path)
                
                cls._version = "v1.0-SKLEARN"
                cls._is_onnx = False
                logger.info("✅ Champion Model (Sklearn/CatBoost) loaded.")
            except Exception as e:
                logger.critical(f"FATAL: Could not load any Champion model. {e}")
                raise RuntimeError("Model loading failed")

        # --- 2. Load Challenger Model (Shadow Mode) ---
        # Look for a specific challenger file or environment config
        challenger_path = os.path.join(champion_path, "challenger.onnx")
        if os.path.exists(challenger_path):
            try:
                logger.info(f"Loading Challenger (Shadow) from {challenger_path}...")
                cls._challenger_session = ort.InferenceSession(challenger_path)
                cls._challenger_version = "v1.1-BETA"
                logger.info("✅ Challenger Model loaded for Shadow Mode.")
            except Exception as e:
                logger.warning(f"Failed to load Challenger model: {e}")

    @classmethod
    async def predict_async(
        cls, 
        features: pd.DataFrame, 
        background_tasks: Optional[BackgroundTasks] = None
    ) -> Union[Tuple[float, int], List[Dict]]:
        """
        Asynchronous wrapper for inference.
        1. Runs Champion prediction in a threadpool (non-blocking).
        2. Schedules Challenger prediction in background (fire-and-forget).
        3. Handles both Single and Batch inputs.
        """
        if not cls._is_onnx and cls._champion_sklearn is None:
            # Lazy load if startup event failed
            cls.load_model()

        # 1. Run Champion Inference (Critical Path)
        # We offload the CPU-bound prediction to a separate thread
        probs = await run_in_threadpool(cls._predict_champion_implementation, features)

        # 2. Shadow Inference (Fire-and-Forget)
        if cls._challenger_session and background_tasks:
            # We pass the raw features and the champion result to the background task
            background_tasks.add_task(
                cls._log_shadow_prediction, 
                features.copy(), # Copy to avoid race conditions if features are mutable
                probs
            )

        # 3. Format Output
        # If single prediction
        if len(probs) == 1:
            prob = float(probs[0])
            decile = cls._calculate_decile(prob)
            return prob, decile
        
        # If batch prediction, caller handles array
        return probs

    @classmethod
    def _predict_champion_implementation(cls, features: pd.DataFrame) -> np.ndarray:
        """
        Low-level implementation of prediction logic (ONNX vs Sklearn).
        """
        if cls._is_onnx:
            # ONNX Runtime Inference
            input_name = cls._champion_session.get_inputs()[0].name
            label_name = cls._champion_session.get_outputs()[1].name # Index 1 usually = probabilities
            
            # Ensure Float32 (ONNX requirement)
            # Categoricals must have been encoded or model must handle them. 
            # Assuming Phase 2 pipeline produced numeric/encoded vectors ready for ONNX.
            data = features.astype(np.float32).to_numpy()
            
            # Run Inference
            pred_onx = cls._champion_session.run([label_name], {input_name: data})[0]
            
            # ONNX output format varies (list of maps vs array). 
            # Assuming standard Sklearn-ONNX export which returns list of maps or array of probabilities.
            # Handle array of shape (N, 2)
            if isinstance(pred_onx, list):
                return np.array([p[1] for p in pred_onx])
            elif isinstance(pred_onx, np.ndarray):
                return pred_onx[:, 1]
            else:
                raise ValueError("Unknown ONNX output format")

        else:
            # Standard Sklearn/CatBoost Inference
            return cls._champion_sklearn.predict_proba(features)[:, 1]

    @classmethod
    def _log_shadow_prediction(cls, features: pd.DataFrame, champion_probs: np.ndarray):
        """
        Background task: Runs challenger model and logs divergence.
        Does NOT impact API latency.
        """
        try:
            # Prepare data for ONNX
            input_name = cls._challenger_session.get_inputs()[0].name
            label_name = cls._challenger_session.get_outputs()[1].name
            data = features.astype(np.float32).to_numpy()
            
            # Run Challenger
            pred_onx = cls._challenger_session.run([label_name], {input_name: data})[0]
            
            # Normalize output
            if isinstance(pred_onx, list):
                challenger_probs = np.array([p[1] for p in pred_onx])
            else:
                challenger_probs = pred_onx[:, 1]

            # Calculate metrics
            divergence = np.abs(champion_probs - challenger_probs)
            
            # Structured Logging (JSON format via structlog config)
            # Log first item stats as representative sample if batch
            logger.info(
                "shadow_inference_log",
                model_v_champ=cls._version,
                model_v_chall=cls._challenger_version,
                batch_size=len(features),
                avg_champion_score=float(np.mean(champion_probs)),
                avg_challenger_score=float(np.mean(challenger_probs)),
                avg_divergence=float(np.mean(divergence)),
                sample_case_context=features.iloc[0].to_dict() if not features.empty else {}
            )

        except Exception as e:
            # Shadow mode failures should be silent to the user but logged for Ops
            logger.error(f"Shadow Mode Inference Failed: {e}")

    @classmethod
    def _calculate_decile(cls, prob: float) -> int:
        """
        Maps probability to Risk Decile (1-10).
        1 = High Probability of Payment (Good)
        10 = Low Probability of Payment (Bad)
        """
        # Inverted logic: High Prob -> Low Risk Decile (1)
        return max(1, min(10, int((1.0 - prob) * 10) + 1))

    @classmethod
    def explain(cls, features: pd.DataFrame) -> List[Dict[str, str]]:
        """
        Generates lightweight reason codes.
        Note: Deep SHAP analysis is too slow for real-time API (~100ms budget).
        We use heuristic rules or global feature importance cached from training.
        """
        reasons = []
        row = features.iloc[0]

        # Example Heuristics (Replace with actual business logic or cached SHAP rules)
        if "case_details:initial_dpd" in row and row["case_details:initial_dpd"] > 180:
            reasons.append({
                "feature": "initial_dpd",
                "impact": "negative",
                "description": "Debt is very old (> 180 days)"
            })
        
        if "case_details:original_amount" in row and row["case_details:original_amount"] < 50:
            reasons.append({
                "feature": "original_amount",
                "impact": "negative",
                "description": "Small amount, low priority"
            })

        # If no specific negative reasons, assume positive engagement
        if not reasons:
            reasons.append({
                "feature": "general",
                "impact": "neutral",
                "description": "Standard risk profile"
            })

        return reasons