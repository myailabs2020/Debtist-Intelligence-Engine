from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator # NEW
from src.core.config import settings
from src.api.router import api_router
from src.services.model_loader import ModelService
from fastapi.middleware.gzip import GZipMiddleware

app = FastAPI(title=settings.APP_NAME)

# 1. Instrument Metrics
# Exposes /metrics endpoint for Prometheus scraping
Instrumentator().instrument(app).expose(app)

@app.on_event("startup")
def startup_event():
    ModelService.load_model()

app.include_router(api_router, prefix="/api")
app.add_middleware(GZipMiddleware, minimum_size=500)

@app.get("/health")
def health_check():
    # Enterprise Health Check: Deep check of model status
    return {
        "status": "ok", 
        "model_loaded": ModelService._model is not None,
        "env": settings.ENV
    }