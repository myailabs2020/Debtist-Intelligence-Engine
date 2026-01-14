variable "project_id" { type = string }
variable "region" { default = "europe-west3" }

provider "google" {
  project = var.project_id
  region  = var.region
}

# 1. MLflow Artifact Root
# This is where model binaries are stored
resource "google_storage_bucket" "ml_artifacts" {
  name          = "debtist-ml-artifacts-${var.project_id}"
  location      = var.region
  force_destroy = false
  versioning {
    enabled = true
  }
}

output "artifact_bucket_url" {
  value = google_storage_bucket.ml_artifacts.url
}