from fastapi import APIRouter, HTTPException

from app.ai.agent import analyze
from app.models.investigation import InvestigateRequest, InvestigateResponse
from app.services.investigation_service import run_investigation, section_errors

router = APIRouter(tags=["investigation"])


# A plain `def` (not async): kubectl and LLM calls block, so FastAPI runs this in a worker thread
@router.post("/investigate", response_model=InvestigateResponse)
def investigate(request: InvestigateRequest | None = None) -> InvestigateResponse:
    """Collect Kubernetes evidence, then ask the AI agent for a root cause diagnosis."""
    request = request or InvestigateRequest()
    investigation = run_investigation(request.namespace)
    errors = section_errors(investigation)

    # None of the kubectl "get" calls worked: the cluster is probably unreachable
    if all(name in errors for name in ("pods", "events", "deployments", "network")):
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not reach the Kubernetes cluster", "errors": errors},
        )

    diagnosis = model_used = None
    if request.analyze:
        result = analyze(investigation)
        diagnosis, model_used = result.diagnosis, result.model_used
        if result.error:
            errors["ai"] = result.error

    return InvestigateResponse(
        status="partial" if errors else "success",
        errors=errors,
        diagnosis=diagnosis,
        model_used=model_used,
        investigation=investigation,
    )
