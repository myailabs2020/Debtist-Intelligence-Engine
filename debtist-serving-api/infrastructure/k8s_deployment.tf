resource "kubernetes_deployment" "serving_api" {
  metadata {
    name = "debtist-serving-api"
    labels = {
      app = "debtist-scoring"
    }
  }

  spec {
    replicas = 3 # High Availability

    selector {
      match_labels = {
        app = "debtist-scoring"
      }
    }

    template {
      metadata {
        labels = {
          app = "debtist-scoring"
        }
      }

      spec {
        container {
          image = "gcr.io/debtist-project/serving-api:latest"
          name  = "api-container"

          resources {
            limits = {
              cpu    = "1000m"
              memory = "1Gi"
            }
            requests = {
              cpu    = "500m"
              memory = "512Mi"
            }
          }

          port {
            container_port = 8000
          }

       liveness_probe {
            http_get {
              path = "/health"
              port = 8000
            }
            initial_delay_seconds = 15
            period_seconds        = 10
            failure_threshold     = 3
          }

          # ENTERPRISE: Readiness Probes
          # Removes from LoadBalancer if model isn't loaded yet
          readiness_probe {
            http_get {
              path = "/health"
              port = 8000
            }
            initial_delay_seconds = 5
            period_seconds        = 5
          }

          env {
            name = "API_KEY"
            value_from {
              secret_key_ref {
                name = "debtist-api-secrets"
                key  = "api_key"
              }
            }
          }
          
          # Default fallback config passed as JSON string if needed
          env {
            name = "ENV"
            value = "prod"
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "serving_svc" {
  metadata {
    name = "debtist-serving-svc"
  }
  spec {
    selector = {
      app = "debtist-scoring"
    }
    port {
      port        = 80
      target_port = 8000
    }
    type = "ClusterIP" # Internal only, accessed by Gateway
  }
}