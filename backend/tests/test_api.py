import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, AsyncMock, patch
from app.main import app
from app.domain.features_structs import SymbolFeatureBundle, TrendFeatures, VolRegimeFeatures, MacroFeatures
from app.utils.enums import StrategyType, Direction, SymbolType


@pytest.fixture
def client():
    """Test client for API testing"""
    with TestClient(app) as test_client:
        yield test_client


def test_get_settings(client):
    """Test getting settings"""
    response = client.get("/api/v1/settings")
    
    # The response might be empty if we have no settings in our test DB
    assert response.status_code in [200, 404]  # Allow for empty settings


def test_get_symbols(client):
    """Test getting symbols"""
    response = client.get("/api/v1/symbols")
    
    # Should return 200 regardless of whether symbols exist
    assert response.status_code == 200
    data = response.json()
    assert "symbols" in data


def test_get_positions_open(client):
    """Test getting open positions"""
    response = client.get("/api/v1/positions/open")
    
    assert response.status_code == 200
    data = response.json()
    assert "positions" in data


def test_get_logs_recent(client):
    """Test getting recent logs"""
    response = client.get("/api/v1/logs/recent")
    
    assert response.status_code == 200
    data = response.json()
    assert "logs" in data


def test_get_control_status(client):
    """Test getting control status"""
    response = client.get("/api/v1/control/status")
    
    assert response.status_code == 200
    data = response.json()
    assert "scan_enabled" in data
    assert "panic_mode" in data
    assert "market_open" in data


# Mock the advisor service for testing advisor endpoints
@patch('app.api.v1.endpoints.advisor.deps.get_advisor_service')
def test_get_advisor_trades(mock_get_service, client):
    """Test getting advisor trades"""
    mock_service = Mock()
    mock_service.get_current_trades = AsyncMock(return_value={
        "scan": None,
        "trades": [],
        "data_freshness": None,
        "data_timestamp": None
    })
    mock_get_service.return_value = mock_service

    response = client.get("/api/v1/advisor/trades")

    assert response.status_code == 200
    data = response.json()
    assert "scan" in data
    assert "trades" in data
    assert data["scan"] is None
    assert data["trades"] == []
