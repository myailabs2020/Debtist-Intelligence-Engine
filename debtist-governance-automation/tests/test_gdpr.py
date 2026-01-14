import pytest
from unittest.mock import MagicMock, patch
from src.compliance.gdpr_handler import GDPRService

@patch("src.compliance.gdpr_handler.redis.Redis")
@patch("src.compliance.gdpr_handler.bigquery.Client")
def test_gdpr_deletion_flow(mock_bq, mock_redis):
    # Setup Mocks
    redis_instance = mock_redis.return_value
    redis_instance.keys.return_value = ["key1", "key2"]
    
    bq_instance = mock_bq.return_value
    
    # Execute
    service = GDPRService()
    success = service.execute_deletion_request("CASE_123")
    
    # Assert Redis Deletion
    redis_instance.keys.assert_called_with("*CASE_123*")
    redis_instance.delete.assert_called_with("key1", "key2")
    
    # Assert BQ Deletion (Gold + Logs)
    assert bq_instance.query.call_count >= 2
    
    assert success is True