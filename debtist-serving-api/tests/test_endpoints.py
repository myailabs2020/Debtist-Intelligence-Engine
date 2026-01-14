import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch
import pandas as pd
from src.main import app
from src.services.feature_store import FeatureService
from src.services.model_loader import ModelService

client = TestClient(app)

# Mock Data
mock_features = pd.DataFrame({
    "case_details:country_code": ["DE"],
    "case_details:original_amount": [500.0],
    "case_details:debtor_segment": ["B2C"],
    "case_details:initial_dpd": [30]
})

@pytest.fixture
def mock_dependencies():
    with patch.object(FeatureService, 'get_online_features', return_value=mock_features):
        with patch.object(ModelService, 'predict', return_value=(0.85, 2)):
            with patch.object(ModelService, 'explain', return_value=[]):
                yield

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_score_endpoint_success(mock_dependencies):
    payload = {"case_id": "CASE_TEST_001"}
    response = client.post("/api/v1/score", json=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert data["case_id"] == "CASE_TEST_001"
    assert data["probability_pay_90d"] == 0.85
    assert data["risk_decile"] == 2
    assert "execution_time_ms" in data

def test_score_endpoint_validation_error():
    # Sending empty case_id
    payload = {"case_id": ""} # too short
    response = client.post("/api/v1/score", json=payload)
    assert response.status_code == 422