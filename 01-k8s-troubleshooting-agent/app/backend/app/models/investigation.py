"""Request/response models for POST /investigate."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.models.diagnosis import Diagnosis


# Kubernetes namespace names are DNS labels: lowercase letters, digits and "-"
NAMESPACE_PATTERN = r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$"


class InvestigateRequest(BaseModel):
    namespace: str | None = Field(
        default=None,
        max_length=63,
        pattern=NAMESPACE_PATTERN,
        description="Namespace to investigate. Leave empty for all namespaces.",
        examples=["demo"],
    )
    # False = only collect evidence (prompt 02 behaviour), skip the LLM call
    analyze: bool = Field(default=True, description="Run AI root cause analysis on the evidence.")


class Investigation(BaseModel):
    namespace: str | None
    pods: dict[str, Any]
    logs: dict[str, Any]
    events: dict[str, Any]
    deployments: dict[str, Any]
    network: dict[str, Any]


class InvestigateResponse(BaseModel):
    # "partial" = some sections could not be collected, or the AI analysis
    # failed (see errors; the AI error is under errors["ai"])
    status: Literal["success", "partial"]
    errors: dict[str, str] = {}
    # AI result (None if analysis was skipped or failed)
    diagnosis: Diagnosis | None = None
    model_used: str | None = None
    # True when no unhealthy resources were found, so the AI call was skipped
    ai_skipped: bool = False
    # kubeconfig context that was investigated
    cluster: str | None = None
    investigation: Investigation
