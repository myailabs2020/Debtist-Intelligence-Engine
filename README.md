# Debtist AI Platform (Enterprise Edition)

**Receivables Management Intelligence & Workflow Optimization**

The Debtist AI Platform is a modular, event-driven machine learning system designed to optimize debt collection recovery rates while minimizing operational costs (specifically physical letters).

It provides **Real-time Expected Value Scoring** (Propensity to Pay) and a **Causal Experimentation Engine** to scientifically determine the optimal communication strategy for every case.

---

##  System Architecture

The platform follows a **Lakehouse Architecture**, strictly decoupling Data Engineering (Offline) from Inference (Online) via a Feature Store to prevent data leakage.

```mermaid
graph TD
    %% Ecosystem
    subgraph "Phase 1: Data Foundation"
        BQ[(BigQuery\nGold Layer)]
        Feast[Feast Feature Store]
        TimeMachine[Time-Travel\nSnapshot Engine]
    end

    subgraph "Phase 2: ML Core"
        Optuna[Optuna\nHPO Tuning]
        CatBoost[CatBoost\nCalibrated Model]
        MLflow[MLflow Registry]
    end

    subgraph "Phase 3: Serving Layer"
        Redis[(Redis\nOnline Store)]
        API[FastAPI\nInference Service]
        ONNX[ONNX Runtime]
    end

    subgraph "Phase 4: Experimentation"
        ExpEngine[Experiment Engine\nMurmurHash3]
        Holdout[Universal Holdout]
        HotReload[Hot-Reload Config]
    end

    subgraph "Phase 5: Governance"
        Airflow[Airflow\nOrchestration]
        Evidently[Evidently AI\nDrift Monitor]
        GDPR[GDPR Purge Service]
    end

    %% Flows
    BQ -->|Point-in-Time Join| TimeMachine
    TimeMachine -->|Parquet| Optuna
    Optuna --> CatBoost
    CatBoost -->|Artifact| MLflow
    MLflow -->|ONNX| API
    
    Feast -->|Materialize| Redis
    Redis -->|Features < 10ms| API
    
    API -->|Score & Variant| ExpEngine
    ExpEngine -->|Treatment| DebtistCore
```

---

##  Repository Structure

The platform is organized as a Monorepo with strict module boundaries.

```text
debtist-ai-platform/
├── debtist-data-foundation/      # Phase 1: Feature Store & Time Travel
│   ├── feature_store/            # Feast definitions
│   ├── warehouse/                # BigQuery Schemas & Seeds
│   └── infrastructure/           # Terraform for Data Layer
│
├── debtist-ml-core/              # Phase 2: Training & Calibration
│   ├── src/training/             # CatBoost + Optuna Logic
│   ├── src/evaluation/           # Fairness & Lift Analysis
│   └── pipelines/                # Train/Register Scripts
│
├── debtist-serving-api/          # Phase 3: High-Performance API
│   ├── src/api/                  # FastAPI Endpoints
│   ├── src/services/             # ONNX Loader & Circuit Breakers
│   └── Dockerfile                # Distroless Image Config
│
├── debtist-experimentation-engine/ # Phase 4: Workflow Optimization
│   ├── config/                   # Active Experiments (YAML)
│   ├── src/core/                 # Hashing & Allocation Logic
│   └── src/io/                   # Async Non-blocking Logger
│
└── debtist-governance-automation/  # Phase 5: CI/CD & Compliance
    ├── dags/                     # Airflow DAGs
    ├── src/monitoring/           # Drift Detection & Alerting
    └── src/compliance/           # GDPR Deletion Logic
```

---

##  Key Enterprise Features

### 1. Zero Data Leakage (Time Travel)
We use **Point-in-Time Joins** to generate training data. The model never sees future payments during training, ensuring offline metrics match online performance.

### 2. Resilience & Fallbacks
*   **Circuit Breakers:** If the Feature Store (Redis) goes down, the API degrades gracefully to default values using a "Safe Mode" flag (`is_fallback=True`).
*   **Shadow Mode:** New models run in the background (Challenger) alongside the live model (Champion) to verify performance without risk.

### 3. Latency Optimized
*   **ONNX Runtime:** Models are compiled to ONNX for 3x faster inference than native Python.
*   **Batch API:** Supports scoring 100 cases in a single request with `uvloop` concurrency.
*   **Polars:** Used in data pipelines for memory-efficient I/O.

### 4. Regulatory Compliance
*   **GDPR:** Automated "Right to be Forgotten" pipeline that surgically removes PII from BigQuery, Redis, and Logs with an immutable audit trail.
*   **Fairness:** Every model run is audited for bias across countries and segments before registration.

---

##  Getting Started

### Prerequisites
*   Python 3.9+
*   Docker & Docker Compose
*   Terraform (Optional for Infra)
*   Google Cloud Credentials (or mocked via `.env`)

### Step 1: Data Foundation (The Mock)
Initialize the local Feature Store and generate synthetic data to simulate 2 years of history.

```bash
cd debtist-data-foundation
# Generate mock SQL seeds
make seed-data 
# Apply Feature Store definitions
make apply-registry
# Run Time-Travel to create training set
make create-dataset-optimized
```

### Step 2: Training the Core Model
Train a Calibrated CatBoost model with Hyperparameter Optimization.

```bash
cd ../debtist-ml-core
# Install deps
pip install -r requirements.txt
# Run Pipeline (HPO -> Train -> Calibrate -> Register)
python pipelines/train_pipeline.py
```
*Check `mlruns/` folder for the output artifacts.*

### Step 3: Serving the API
Launch the API locally. It will auto-load the model generated in Step 2.

```bash
cd ../debtist-serving-api
# Run with hot reload
uvicorn src.main:app --reload --port 8000
```
*Visit `http://localhost:8000/docs` to test the scoring endpoint.*

### Step 4: Experimentation Engine
Verify traffic allocation logic.

```bash
cd ../debtist-experimentation-engine
# Run tests to prove 5% allocation is deterministic
pytest tests/test_allocation.py
```

---

##  Configuration

Environment variables are managed via `.env` files in each module.

| Variable | Description | Default |
| :--- | :--- | :--- |
| `ENV` | Environment Context | `dev` |
| `GCP_PROJECT` | Google Cloud Project ID | `debtist-local` |
| `API_KEY` | Serving Layer Auth | `secret-key` |
| `SLACK_WEBHOOK_URL` | Alerting | `None` |

---

##  Governance & Automation

### Automated Retraining
The **Airflow DAG** (`debtist-governance-automation/dags/retraining_workflow.py`) runs weekly:
1.  Materializes fresh data to Redis.
2.  Generates a new snapshot.
3.  Retrains the model.
4.  Promotes to Prod **only if** AUC > 0.75 and Drift < 0.2.

### Drift Monitoring
We use **Evidently AI** to compare the training distribution vs. live inference logs.
*   **Reference:** Training Dataset (Phase 2 output).
*   **Current:** BigQuery Logs (Phase 3 output).
*   **Alert:** Triggers Slack alert if statistical drift is detected.

---

##  Contributing

1.  **Strict Modularization:** Do not import `debtist-serving-api` code into `debtist-ml-core`. Communicate via Artifacts (Models) or Schemas.
2.  **Schema Contracts:** If you change the input features, update `src/data/schema.py` (Pandera) and `src/schemas/requests.py` (Pydantic).
3.  **Tests:** Run `pytest` within the specific module before pushing.

