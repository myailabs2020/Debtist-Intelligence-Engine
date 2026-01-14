import optuna
from catboost import CatBoostClassifier, Pool
from sklearn.calibration import CalibratedClassifierCV
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.model_selection import StratifiedKFold, cross_val_score
import logging
from src.config import config
from optuna.integration import CatBoostPruningCallback
import torch


logger = logging.getLogger(__name__)

class EnterpriseTrainer(BaseEstimator, ClassifierMixin):
    def __init__(self):
        self.device_config = {
            "task_type": "GPU" if torch.cuda.is_available() else "CPU",
            "devices": "0" if torch.cuda.is_available() else None
        }
        logger.info(f"Training hardware: {self.device_config['task_type']}")
        self.best_params = {
            "iterations": config.CATBOOST_ITERATIONS,
            "depth": config.CATBOOST_DEPTH,
            "learning_rate": config.LEARNING_RATE
        }
        self.model = None

    def _objective(self, trial, X, y):
        # Define search space
        param = {
            "iterations": trial.suggest_int("iterations", 100, 1000), 
            "depth": trial.suggest_int("depth", 4, 10),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.3),
            "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1, 10),
            "loss_function": "Logloss",
            "cat_features": config.CATEGORICAL_FEATURES,
            "verbose": 0,
            "bootstrap_type": "Bernoulli", 
            "subsample": trial.suggest_float("subsample", 0.5, 1.0),
             **self.device_config,
             "border_count": 128,
        }
        
        cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=42)
        scores = []
        
        # Fast CV for HPO
        for idx, (train_idx, val_idx) in enumerate(cv.split(X, y)):
            X_tr, X_val = X.iloc[train_idx], X.iloc[val_idx]
            y_tr, y_val = y.iloc[train_idx], y.iloc[val_idx]
            
            pruning_callback = CatBoostPruningCallback(trial, "Logloss")

            clf = CatBoostClassifier(**param)
            clf.fit(X_tr, y_tr, eval_set=[(X_val, y_val)], early_stopping_rounds=20, callbacks=[pruning_callback] )
            preds = clf.predict_proba(X_val)[:, 1]
            
            # Use AUC as optimization target
            from sklearn.metrics import roc_auc_score
            scores.append(roc_auc_score(y_val, preds))
            
        return sum(scores) / len(scores)

    def optimize_hyperparameters(self, X, y):
        if not config.ENABLE_TUNING:
            logger.info("HPO Disabled. Using default params.")
            return

        logger.info(f"Starting Optuna Optimization ({config.OPTUNA_TRIALS} trials)...")
        study = optuna.create_study(direction="maximize")
        study.optimize(lambda trial: self._objective(trial, X, y), n_trials=config.OPTUNA_TRIALS)
        
        logger.info(f"Best Params found: {study.best_params}")
        self.best_params.update(study.best_params)

    def fit_calibrated(self, X, y):
        """
        OPTIMIZATION: Split-Calibration Strategy.
        Instead of CV=3 (Training 3 models), we split:
        - 80% for Base Model Learning
        - 20% for Isotonic Calibration Mapping
        Result: 1 Model Artifact (Faster Inference).
        """
        from sklearn.model_selection import train_test_split
        
        # 1. Internal Split
        X_base, X_calib, y_base, y_calib = train_test_split(
            X, y, test_size=0.20, stratify=y, random_state=42
        )
        
        logger.info(f"Training Base Model on {len(X_base)} rows...")
        
        # 2. Train Single Base Model
        base_estimator = CatBoostClassifier(
            **self.best_params,
            **self.device_config, 
            cat_features=config.CATEGORICAL_FEATURES,
            verbose=0,
            allow_writing_files=False,
            border_count=128
        )
        
        # Explicit casting for CatBoost safety
        X_base_c = X_base.copy()
        X_calib_c = X_calib.copy()
        for col in config.CATEGORICAL_FEATURES:
            X_base_c[col] = X_base_c[col].astype(str)
            X_calib_c[col] = X_calib_c[col].astype(str)
            
        base_estimator.fit(X_base_c, y_base)
        
        # 3. Fit Calibrator using 'prefit' mode
        # This wrapper does NOT retrain the base model. It only learns the probability map.
        logger.info(f"Calibrating on {len(X_calib)} rows...")
        self.model = CalibratedClassifierCV(
            estimator=base_estimator,
            method='isotonic',
            cv="prefit" # Crucial Optimization flag
        )
        
        self.model.fit(X_calib_c, y_calib)
        
        return self

    def predict_proba(self, X):
        X_copy = X.copy()
        for col in config.CATEGORICAL_FEATURES:
            X_copy[col] = X_copy[col].astype(str)
        return self.model.predict_proba(X_copy)