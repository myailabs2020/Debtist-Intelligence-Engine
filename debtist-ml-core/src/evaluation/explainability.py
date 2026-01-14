import shap
import matplotlib.pyplot as plt
import pandas as pd
from src.config import config

class Explainer:
    @staticmethod
    def generate_shap_plots(calibrated_wrapper, X_sample, output_dir="."):
        """
        Extracts the base estimator from CalibratedClassifierCV to calculate SHAP.
        """
        # Access the first base estimator from the calibration ensemble
        # (CalibratedClassifierCV trains one base model per fold, we use the first for explanation proxy)
        base_model = calibrated_wrapper.calibrated_classifiers_[0].estimator
        
        # Prepare data (CatBoost handles categoricals internally, but SHAP needs them formatted)
        X_tr = X_sample.copy()
        for col in config.CATEGORICAL_FEATURES:
            X_tr[col] = X_tr[col].astype(str)

        # Create Explainer
        explainer = shap.TreeExplainer(base_model)
        shap_values = explainer.shap_values(X_tr)

        # 1. Summary Plot (Beeswarm)
        plt.figure()
        shap.summary_plot(shap_values, X_tr, show=False)
        plt.tight_layout()
        plt.savefig(f"{output_dir}/shap_summary.png")
        plt.close()
        
        # 2. Feature Importance Bar
        plt.figure()
        shap.summary_plot(shap_values, X_tr, plot_type="bar", show=False)
        plt.tight_layout()
        plt.savefig(f"{output_dir}/shap_importance.png")
        plt.close()
        
        return f"{output_dir}/shap_summary.png"