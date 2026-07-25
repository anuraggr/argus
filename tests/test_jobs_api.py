import pytest
from httpx import AsyncClient
from unittest.mock import patch


@pytest.mark.asyncio
async def test_create_crawl_job(async_client: AsyncClient):
    with patch("app.queue.manager.queue_manager.create_job", return_value="mock-job-123"):
        response = await async_client.post(
            "/api/v1/crawl",
            json={"url": "https://example.com", "depth": 2}
        )
        assert response.status_code == 202
        data = response.json()
        assert data["job_id"] == "mock-job-123"
        assert data["status"] == "queued"


@pytest.mark.asyncio
async def test_get_job_status_found(async_client: AsyncClient):
    mock_status = {
        "job_id": "mock-job-123",
        "status": "running",
        "pages_crawled": 5,
        "depth": 2,
        "errors": []
    }
    with patch("app.queue.manager.queue_manager.get_job_status", return_value=mock_status):
        response = await async_client.get("/api/v1/jobs/mock-job-123")
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "mock-job-123"
        assert data["status"] == "running"
        assert data["pages_crawled"] == 5


@pytest.mark.asyncio
async def test_get_job_status_not_found(async_client: AsyncClient):
    with patch("app.queue.manager.queue_manager.get_job_status", return_value=None):
        response = await async_client.get("/api/v1/jobs/nonexistent-id")
        assert response.status_code == 404
