import pytest
from unittest.mock import patch, AsyncMock
from httpx import AsyncClient
from app.queue.manager import queue_manager, QUEUE_KEY, HIGH_PRIORITY_QUEUE_KEY, DLQ_KEY


@pytest.mark.asyncio
async def test_metrics_endpoint(async_client: AsyncClient):
    with patch("app.api.middleware.rate_limit.get_redis", side_effect=RuntimeError("No redis")):
        response = await async_client.get("/metrics")
        assert response.status_code == 200
        assert "# HELP argus_http_requests_total" in response.text or "argus_" in response.text


@pytest.mark.asyncio
async def test_dlq_push():
    mock_redis = AsyncMock()
    with patch("app.queue.manager.get_redis", return_value=mock_redis):
        task_payload = {"job_id": "test-123", "url": "https://bad-domain.invalid", "depth": 0, "max_depth": 2}
        await queue_manager.push_to_dlq(task_payload, "DNS Failure")
        assert mock_redis.rpush.called
        args, _ = mock_redis.rpush.call_args
        assert args[0] == DLQ_KEY
        assert "DNS Failure" in args[1]


@pytest.mark.asyncio
async def test_complete_task_marks_completed_at_zero():
    mock_redis = AsyncMock()
    # Simulate pending counter decrementing to 0
    mock_redis.decr.return_value = 0
    mock_redis.hset = AsyncMock()
    with patch("app.queue.manager.get_redis", return_value=mock_redis), \
         patch("app.queue.manager.QueueManager.update_job_status") as mock_update:
        result = await queue_manager.complete_task("job-abc")
        assert result is True
        mock_update.assert_called_once_with("job-abc", "completed")


@pytest.mark.asyncio
async def test_complete_task_does_not_complete_when_pending():
    mock_redis = AsyncMock()
    # Simulate pending counter still at 5
    mock_redis.decr.return_value = 5
    with patch("app.queue.manager.get_redis", return_value=mock_redis), \
         patch("app.queue.manager.QueueManager.update_job_status") as mock_update:
        result = await queue_manager.complete_task("job-abc")
        assert result is False
        mock_update.assert_not_called()


@pytest.mark.asyncio
async def test_enqueue_child_tasks_increments_pending_before_push():
    from unittest.mock import MagicMock

    mock_redis = AsyncMock()
    # redis.pipeline(transaction=False) is a SYNC method returning a pipeline object
    mock_pipe = MagicMock()
    mock_pipe.rpush = MagicMock(return_value=mock_pipe)
    mock_pipe.execute = AsyncMock(return_value=[1, 1, 1])
    mock_redis.pipeline = MagicMock(return_value=mock_pipe)

    with patch("app.queue.manager.get_redis", return_value=mock_redis):
        urls = ["https://a.com", "https://b.com", "https://c.com"]
        count = await queue_manager.enqueue_child_tasks("job-xyz", urls, depth=1, max_depth=2)

        assert count == 3
        mock_redis.incrby.assert_called_once_with("argus:job:job-xyz:pending", 3)
        # Pipeline should have received 3 rpush calls
        assert mock_pipe.rpush.call_count == 3
