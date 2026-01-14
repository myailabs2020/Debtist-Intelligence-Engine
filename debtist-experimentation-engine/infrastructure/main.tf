variable "project_id" { type = string }
variable "dataset_id" { default = "debtist_experiments" }

provider "google" {
  project = var.project_id
  region  = "europe-west3"
}

resource "google_bigquery_dataset" "experiments" {
  dataset_id    = var.dataset_id
  friendly_name = "Experiment Assignments"
  location      = "EU"
}

resource "google_bigquery_table" "assignments" {
  dataset_id = google_bigquery_dataset.experiments.dataset_id
  table_id   = "assignments"

  # ENTERPRISE: Partition by Day to reduce query costs
  time_partitioning {
    type  = "DAY"
    field = "assignment_timestamp"
  }

  # ENTERPRISE: Cluster by Experiment to speed up "Lift" queries
  clustering = ["experiment_id", "variant"]

  schema = <<EOF
[
  {"name": "assignment_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "case_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "experiment_id", "type": "STRING", "mode": "REQUIRED"},
  {"name": "variant", "type": "STRING", "mode": "REQUIRED"},
  {"name": "assignment_timestamp", "type": "TIMESTAMP", "mode": "REQUIRED"},
  {"name": "segment_data", "type": "JSON", "mode": "NULLABLE"},
  {"name": "is_universal_holdout", "type": "BOOLEAN", "mode": "NULLABLE"}
]
EOF
}