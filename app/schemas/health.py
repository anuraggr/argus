from typing import Dict, Literal
from pydantic import BaseModel, Field


class ComponentStatus(BaseModel):
    status: Literal["healthy", "unhealthy"] = Field(
        ..., description="Health status of individual component"
    )
    details: str = Field(..., description="Component status details or error message")


class HealthResponse(BaseModel):
    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ..., description="Overall status of the Argus service"
    )
    environment: str = Field(..., description="Running environment (e.g. development, production)")
    version: str = Field("1.0.0", description="Application version")
    services: Dict[str, ComponentStatus] = Field(
        ..., description="Breakdown of subsystem connectivity"
    )
