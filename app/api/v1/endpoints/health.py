from fastapi import APIRouter, status, Response
from app.schemas.health import HealthResponse, ComponentStatus
from app.db.session import check_db_health
from app.queue.redis import check_redis_health
from app.core.config import settings

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Health & Readiness Probe",
    description="Health check for all backing services"
)
async def health_check(response: Response) -> HealthResponse:
    db_ok = await check_db_health()
    redis_ok = await check_redis_health()

    db_status = ComponentStatus(
        status="healthy" if db_ok else "unhealthy",
        details="Connected to PostgreSQL" if db_ok else "Failed to execute database ping"
    )

    redis_status = ComponentStatus(
        status="healthy" if redis_ok else "unhealthy",
        details="Connected to Redis" if redis_ok else "Failed to execute Redis ping"
    )

    all_healthy = db_ok and redis_ok
    partially_healthy = db_ok or redis_ok

    if all_healthy:
        overall_status = "healthy"
    elif partially_healthy:
        overall_status = "degraded"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        overall_status = "unhealthy"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status=overall_status,
        environment=settings.APP_ENV,
        version="1.0.0",
        services={
            "postgres": db_status,
            "redis": redis_status,
        }
    )
