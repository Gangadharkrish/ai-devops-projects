from fastapi import APIRouter, HTTPException

from app.models.investigation import InvestigateRequest, InvestigateResponse
from app.services.investigation_service import run_investigation, section_errors

router = APIRouter(tags=["investigation"])


# A plain `def` (not async): kubectl calls block, so FastAPI runs this in a worker thread
@router.post("/investigate", response_model=InvestigateResponse)
def investigate(request: InvestigateRequest | None = None) -> InvestigateResponse:
    """Collect Kubernetes troubleshooting evidence (no AI analysis yet)."""
    namespace = request.namespace if request else None
    investigation = run_investigation(namespace)
    errors = section_errors(investigation)

    # None of the kubectl "get" calls worked: the cluster is probably unreachable
    if all(name in errors for name in ("pods", "events", "deployments", "network")):
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not reach the Kubernetes cluster", "errors": errors},
        )

    return InvestigateResponse(
        status="partial" if errors else "success",
        errors=errors,
        investigation=investigation,
    )
