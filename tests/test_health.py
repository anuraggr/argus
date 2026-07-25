import pytest
from httpx import AsyncClient
from unittest.mock import patch


@pytest.mark.asyncio
async def test_health_endpoint_success(async_client: AsyncClient):
    with patch("app.api.v1.endpoints.health.check_db_health", return_value=True), \
         patch("app.api.v1.endpoints.health.check_redis_health", return_value=True):
        
        response = await async_client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["services"]["postgres"]["status"] == "healthy"
        assert data["services"]["redis"]["status"] == "healthy"


@pytest.mark.asyncio
async def test_health_endpoint_degraded(async_client: AsyncClient):
    with patch("app.api.v1.endpoints.health.check_db_health", return_value=True), \
         patch("app.api.v1.endpoints.health.check_redis_health", return_value=False):
        
        response = await async_client.get("/api/v1/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["services"]["postgres"]["status"] == "healthy"
        assert data["services"]["redis"]["status"] == "unhealthy"
