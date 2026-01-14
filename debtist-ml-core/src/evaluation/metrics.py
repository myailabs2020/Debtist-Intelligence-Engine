import pandas as pd
import numpy as np
from sklearn.metrics import roc_auc_score, brier_score_loss, precision_recall_curve, auc
import matplotlib.pyplot as plt
import seaborn as sns

class Evaluator:
    @staticmethod
    def calculate_metrics(y_true, y_prob):
        roc = roc_auc_score(y_true, y_prob)
        brier = brier_score_loss(y_true, y_prob)
        
        # PR-AUC (better for imbalanced datasets)
        precision, recall, _ = precision_recall_curve(y_true, y_prob)
        pr_auc = auc(recall, precision)
        
        return {
            "roc_auc": roc,
            "pr_auc": pr_auc,
            "brier_score": brier # Lower is better (calibration metric)
        }

    @staticmethod
    def generate_lift_table(y_true, y_prob, n_bins=10):
        """
        Generates a Decile Analysis table.
        decile 1 = Highest Probability Cases.
        """
        df = pd.DataFrame({'actual': y_true, 'prob': y_prob})
        df['decile'] = pd.qcut(df['prob'], n_bins, labels=False, duplicates='drop')
        
        # Group by decile (reverse order: 9 is top score, 0 is low score)
        lift = df.groupby('decile').agg(
            cases=('actual', 'count'),
            responses=('actual', 'sum'),
            min_prob=('prob', 'min'),
            max_prob=('prob', 'max'),
            avg_prob=('prob', 'mean')
        ).sort_index(ascending=False)
        
        lift['response_rate'] = lift['responses'] / lift['cases']
        overall_rate = df['actual'].mean()
        lift['lift'] = lift['response_rate'] / overall_rate
        
        return lift

    @staticmethod
    def plot_calibration_curve(y_true, y_prob, output_path="calibration_curve.png"):
        from sklearn.calibration import calibration_curve
        prob_true, prob_pred = calibration_curve(y_true, y_prob, n_bins=10)
        
        plt.figure(figsize=(8, 6))
        plt.plot(prob_pred, prob_true, marker='o', label='Model')
        plt.plot([0, 1], [0, 1], linestyle='--', label='Perfectly Calibrated')
        plt.xlabel('Mean Predicted Probability')
        plt.ylabel('Fraction of Positives')
        plt.title('Calibration Plot (Reliability Diagram)')
        plt.legend()
        plt.grid()
        plt.savefig(output_path)
        plt.close()