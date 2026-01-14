import requests
import os
import logging

import mlflow
from mlflow.tracking import MlflowClient


logger = logging.getLogger("Alerting")

class SlackAlert:
    @staticmethod
    def send_alert(title: str, message: str, severity: str = "INFO"):
        webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        if not webhook_url:
            logger.warning("SLACK_WEBHOOK_URL not set. Skipping alert.")
            return

        color = "#36a64f" # Green
        if severity == "WARNING": color = "#ffcc00"
        if severity == "CRITICAL": color = "#ff0000"

        payload = {
            "attachments": [
                {
                    "title": title,
                    "text": message,
                    "color": color,
                    "footer": "Debtist AI Platform Governance"
                }
            ]
        }
        
        try:
            requests.post(webhook_url, json=payload, timeout=5)
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")




class ModelRegistryGovernor:
    def __init__(self):
        self.client = MlflowClient()

    def promote_to_production(self, run_id: str, metrics: dict):
        """
        Promotes model to 'Production' alias ONLY if checks pass.
        """
        # Gate: Check drift/performance
        if metrics.get('drift_share', 1.0) > 0.2:
            logger.warning(f"Run {run_id} blocked: High Drift.")
            self.client.set_model_version_tag(run_id, "status", "blocked_drift")
            return False

        if metrics.get('auc', 0.0) < 0.75:
            logger.warning(f"Run {run_id} blocked: Low AUC.")
            return False

        # Promotion Logic
        model_name = "Debtist_Propensity_Score"
        # Find the version associated with this run
        versions = self.client.search_model_versions(f"run_id='{run_id}'")
        if not versions:
            return False
            
        version = versions[0].version
        
        logger.info(f"Promoting Model {model_name} v{version} to @Production")
        self.client.set_registered_model_alias(model_name, "Production", version)
        return True