from fastapi import APIRouter

from app.core.config import get_settings
from app.models.health import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Liveness check used by Docker, the frontend and monitoring."""
    return HealthResponse(status="healthy", service=get_settings().service_name)
