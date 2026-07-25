from fastapi import APIRouter, Response
from app.core.metrics import get_prometheus_metrics, CONTENT_TYPE_LATEST

router = APIRouter()


@router.get(
    "/metrics",
    summary="Prometheus Metrics Endpoint",
    description="Prometheus metrics endpoint"
)
async def metrics() -> Response:
    metrics_data = get_prometheus_metrics()
    return Response(content=metrics_data, media_type=CONTENT_TYPE_LATEST)
