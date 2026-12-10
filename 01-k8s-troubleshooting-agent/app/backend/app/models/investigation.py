"""Request/response models for POST /investigate."""

from typing import Any, Literal

from pydantic import BaseModel, Field


class InvestigateRequest(BaseModel):
    # Kubernetes namespace names are DNS labels: lowercase letters, digits and "-"
    namespace: str | None = Field(
        default=None,
        max_length=63,
        pattern=r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$",
        description="Namespace to investigate. Leave empty for all namespaces.",
        examples=["demo"],
    )


class Investigation(BaseModel):
    namespace: str | None
    pods: dict[str, Any]
    logs: dict[str, Any]
    events: dict[str, Any]
    deployments: dict[str, Any]
    network: dict[str, Any]


class InvestigateResponse(BaseModel):
    # "partial" = some sections could not be collected (see errors)
    status: Literal["success", "partial"]
    errors: dict[str, str] = {}
    investigation: Investigation
