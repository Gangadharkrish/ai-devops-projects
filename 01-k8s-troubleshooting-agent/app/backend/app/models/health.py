"""Response models (the shape of JSON the API returns)."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
