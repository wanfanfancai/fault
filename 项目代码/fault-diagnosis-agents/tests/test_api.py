"""Test cases for API endpoints."""

import pytest
from httpx import AsyncClient
from api.main import app


@pytest.mark.asyncio
async def test_health_check():
    """Test health check endpoint."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data


@pytest.mark.asyncio
async def test_get_devices():
    """Test get devices endpoint."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/devices")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "data" in data
    assert data["count"] > 0


@pytest.mark.asyncio
async def test_get_status():
    """Test get status endpoint."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.get("/status")
    
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert "data" in data
    assert "total_devices" in data["data"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
