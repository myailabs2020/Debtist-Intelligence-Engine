import mlflow
import mlflow.sklearn
import pandas as pd
import sys
import os
import logging
from datetime import datetime

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.config import config
from src.data.loader import DataLoader
from src.training.trainer import CalibratedPropensityModel, EnterpriseTrainer
from src.evaluation.metrics import Evaluator
from src.training.feature_selection import FeatureSelector
from src.evaluation.fairness import FairnessAuditor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("TrainPipeline")

def run_enterprise_pipeline():
    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    mlflow.set_experiment(config.MLFLOW_EXPERIMENT_NAME)
    
    with mlflow.start_run() as run:
        # 1. Load & Validate
        logger.info("Phase: Data Loading")
        df = DataLoader.load_dataset(config.TRAIN_DATA_PATH)
        # OPTIMIZATION: Log Data Hash
        data_hash = DataLoader.get_dataset_hash(df)
        logger.info(f"Dataset Hash: {data_hash}")
        mlflow.set_tag("train_dataset_hash", data_hash)
        
        X_train, X_test, y_train, y_test = DataLoader.split_data(df)

        # 2. OPTIMIZATION: Feature Selection
        selected_feats = FeatureSelector.select_features(X_train, y_train)
        
        # Update X to only have selected features
        X_train = X_train[selected_feats]
        X_test = X_test[selected_feats]

        # Important: Update categorical list dynamically
        current_cats = [c for c in config.CATEGORICAL_FEATURES if c in selected_feats]
        # We need to hack config temporarily or pass it to trainer (Better design: Pass to trainer)
        config.CATEGORICAL_FEATURES = current_cats 
                
        # 2. HPO & Training
        logger.info("Phase: HPO & Training")
        trainer = EnterpriseTrainer()
        trainer.optimize_hyperparameters(X_train, y_train) # New: Run Optuna
        trainer.fit_calibrated(X_train, y_train)
        
        # 3. Evaluation
        logger.info("Phase: Evaluation")
        y_prob = trainer.predict_proba(X_test)[:, 1]
        metrics = Evaluator.calculate_metrics(y_test, y_prob)
        
        logger.info(f"Test AUC: {metrics['roc_auc']:.4f}")
        mlflow.log_metrics(metrics)
        mlflow.log_params(trainer.best_params)

        # 4. Explainability (SHAP)
        logger.info("Phase: Explainability")
        # Take a sample of 500 rows for SHAP (it's slow on large data)
        sample_X = X_test.iloc[:500] 
        shap_path = Explainer.generate_shap_plots(trainer.model, sample_X)
        mlflow.log_artifact(shap_path)

        # Check if we are biased across Countries or Segments
        fairness_report = FairnessAuditor.audit_segments(
            X_test, y_test, y_prob, 
            protected_columns=["country_code", "debtor_segment"]
        )
        mlflow.log_dict(fairness_report, "fairness_audit.json")
        
        # Strict Governance: Optionally fail pipeline if fairness fails
        if "FAILED" in fairness_report.values():
            logger.warning("Fairness Audit Failed. Marking model as 'review_required'.")
            mlflow.set_tag("fairness_status", "review_required")
        else:
            mlflow.set_tag("fairness_status", "compliant")
            

        # 5. Gatekeeper Logic (Governance)
        if metrics[config.CHAMPION_METRIC] < config.MIN_AUC_THRESHOLD:
            logger.error(f"❌ Model failed quality gate. AUC {metrics['roc_auc']:.3f} < {config.MIN_AUC_THRESHOLD}")
            mlflow.set_tag("status", "rejected")
            # Do NOT register the model
            sys.exit(1) # Fail the CI/CD pipeline
        
        # 6. Registration
        logger.info("✅ Model passed quality gate. Registering...")
        mlflow.set_tag("status", "production_candidate")
        
        # Log the full Calibrated Object
        mlflow.sklearn.log_model(
            sk_model=trainer.model,
            artifact_path="model",
            registered_model_name="Debtist_Propensity_Score",
            input_example=X_train.iloc[:1]
        )

if __name__ == "__main__":
    run_enterprise_pipeline()