variable "project_id" { type = string }
variable "region" { default = "europe-west3" }

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. Feature Store Artifact Bucket (Versioning Enabled)
resource "google_storage_bucket" "feast_registry" {
  name          = "debtist-feast-registry-${var.project_id}"
  location      = var.region
  force_destroy = false
  versioning {
    enabled = true
  }
  lifecycle_rule {
    condition {
      age = 7
    }
    action {
      type = "Delete"
    }
  }
}

# 2. Gold Layer (Partitioned for Time-Travel Efficiency)
resource "google_bigquery_dataset" "gold_layer" {
  dataset_id    = "debtist_gold"
  friendly_name = "Gold Modeling Layer"
  location      = var.region
}

# Cases Table - Partitioned by Creation Date
resource "google_bigquery_table" "cases" {
  dataset_id = google_bigquery_dataset.gold_layer.dataset_id
  table_id   = "cases"
  
  time_partitioning {
    type  = "DAY"
    field = "event_timestamp"
  }
  
  clustering = ["country_code", "debtor_segment"]

  schema = <<EOF
[
  {"name": "case_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "created_timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
  {"name": "event_timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
  {"name": "country_code", "type": "STRING", "mode": "NULLABLE"},
  {"name": "original_amount", "type": "FLOAT", "mode": "NULLABLE"},
  {"name": "debtor_segment", "type": "STRING", "mode": "NULLABLE"},
  {"name": "industry_code", "type": "STRING", "mode": "NULLABLE"},
  {"name": "initial_dpd", "type": "INTEGER", "mode": "NULLABLE"}
]
EOF
}

# Payments Table - Partitioned by Payment Date
resource "google_bigquery_table" "payments" {
  dataset_id = google_bigquery_dataset.gold_layer.dataset_id
  table_id   = "payments"

  time_partitioning {
    type  = "DAY"
    field = "event_timestamp"
  }
  clustering = ["case_id"] 
  schema = <<EOF
[
  {"name": "payment_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "case_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "event_timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
  {"name": "amount_paid", "type": "FLOAT", "mode": "NULLABLE"},
  {"name": "status", "type": "STRING", "mode": "NULLABLE"}
]
EOF
}