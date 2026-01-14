from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.kubernetes_pod import KubernetesPodOperator
from airflow.utils.dates import days_ago
from kubernetes.client import models as k8s

# Enterprise Config: Define resources to prevent OOM kills
compute_resources = k8s.V1ResourceRequirements(
    requests={"cpu": "1", "memory": "2Gi"},
    limits={"cpu": "2", "memory": "4Gi"}
)

# Common Env Vars
env_vars = [
    k8s.V1EnvVar(name="ENV", value="prod"),
    k8s.V1EnvVar(name="GCP_PROJECT", value="debtist-prod")
]

with DAG(
    'debtist_weekly_retraining',
    schedule_interval='@weekly',
    start_date=days_ago(1),
    tags=['mlops', 'k8s'],
    catchup=False
) as dag:

    # Step 1: Feature Store Materialization (Uses Phase 1 Image)
    materialize_features = KubernetesPodOperator(
        task_id='materialize_feature_store',
        name='materialize-features',
        namespace='airflow',
        image='gcr.io/debtist/data-foundation:latest',
        cmds=["make", "refresh-online-store"],
        resources=compute_resources,
        env_vars=env_vars,
        get_logs=True,
        is_delete_operator_pod=True
    )

    # Step 2: Training Pipeline (Uses Phase 2 Image)
    # Note: Phase 2 image contains CatBoost/Scikit-learn
    train_model = KubernetesPodOperator(
        task_id='train_model',
        name='train-model',
        namespace='airflow',
        image='gcr.io/debtist/ml-training:latest',
        cmds=["python", "pipelines/train_pipeline.py"],
        resources=compute_resources,
        env_vars=env_vars,
        get_logs=True,
        is_delete_operator_pod=True
    )

    # Step 3: Drift Analysis (Uses Phase 5 Image)
    drift_check = KubernetesPodOperator(
        task_id='check_drift',
        name='drift-check',
        namespace='airflow',
        image='gcr.io/debtist/governance:latest',
        cmds=["python", "-c", "from src.monitoring.drift_analyzer import DriftAnalyzer; DriftAnalyzer().run_analysis()"],
        env_vars=env_vars,
        get_logs=True,
        is_delete_operator_pod=True
    )

    # Logic: Only train if data is ready. Run drift check in parallel or after.
    materialize_features >> train_model
    train_model >> drift_check