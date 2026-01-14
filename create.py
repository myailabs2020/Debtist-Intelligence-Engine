import os
import sys

def create_scaffolding():
    root_dir = "debtist-governance-automation"
    
    structure = {
        "dags": {
            "retraining_workflow.py": None,  # Airflow DAG
        },
        "src": {
            "__init__.py": None,
            "monitoring": {
                "__init__.py": None,
                "drift_analyzer.py": None,  # Evidently AI Logic
                "alerting.py": None         # Slack/Email Hooks
            },
            "compliance": {
                "__init__.py": None,
                "gdpr_handler.py": None,    # The "Right to be Forgotten"
                "audit_logger.py": None
            },
            "config": {
                "__init__.py": None,
                "settings.py": None
            }
        },
        "infrastructure": {
            "monitoring_resources.tf": None, # GCS buckets for HTML reports
            "iam_policies.tf": None
        },
        "tests": {
            "__init__.py": None,
            "test_gdpr.py": None,
            "test_drift.py": None
        },
        "requirements.txt": None,
        "Dockerfile": None,
        "README.md": None
    }

    def create_structure(base_path, struct):
        for name, content in struct.items():
            path = os.path.join(base_path, name)
            if isinstance(content, dict):
                os.makedirs(path, exist_ok=True)
                create_structure(path, content)
            else:
                with open(path, 'w') as f:
                    pass

    if os.path.exists(root_dir):
        print(f"Directory '{root_dir}' already exists. Skipping.")
        sys.exit(1)

    os.makedirs(root_dir)
    create_structure(root_dir, structure)
    print(f"Successfully generated project structure at ./{root_dir}")

if __name__ == "__main__":
    create_scaffolding()