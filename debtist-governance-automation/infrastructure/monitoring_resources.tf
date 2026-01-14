variable "project_id" { type = string }

provider "google" {
  project = var.project_id
  region  = "europe-west3"
}

# Bucket for Drift Reports (HTML)
resource "google_storage_bucket" "drift_reports" {
  name          = "debtist-monitoring-reports"
  location      = "EU"
  force_destroy = false
  
  # Reports deleted after 90 days to save cost
  lifecycle_rule {
    condition {
      age = 90
    }
    action {
      type = "Delete"
    }
  }
}

# Service Account for Airflow
resource "google_service_account" "airflow_sa" {
  account_id   = "debtist-airflow-sa"
  display_name = "Airflow Orchestration Service Account"
}



# ENTERPRISE: GDPR Audit Log Table
resource "google_bigquery_table" "compliance_audit" {
  dataset_id = "debtist_experiments" # Store in logs dataset
  table_id   = "compliance_audit"

  time_partitioning {
    type  = "DAY"
    field = "event_timestamp"
  }

  schema = <<EOF
[
  {"name": "event_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "event_timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
  {"name": "case_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "action", "type": "STRING", "mode": "REQUIRED"},
  {"name": "status", "type": "STRING", "mode": "REQUIRED"},
  {"name": "systems_affected", "type": "JSON", "mode": "NULLABLE"},
  {"name": "error_details", "type": "STRING", "mode": "NULLABLE"}
]
EOF
}