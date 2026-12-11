from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.api.deps import current_user
from app.core.config import get_settings
from app.models.investigation import NAMESPACE_PATTERN, InvestigateRequest, InvestigateResponse
from app.services import history_service
from app.services.diagnosis_service import cluster_unreachable, diagnose
from app.services.investigation_service import run_investigation, section_errors
from app.services.stream_service import investigation_events

router = APIRouter(tags=["investigation"], dependencies=[Depends(current_user)])

# A cluster label: kubectl context names (letters, digits, - _ . : @)
CLUSTER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._:@-]*$"


# A plain `def` (not async): kubectl and LLM calls block, so FastAPI runs this in a worker thread
@router.post("/investigate", response_model=InvestigateResponse)
def investigate(request: InvestigateRequest | None = None) -> InvestigateResponse:
    """Collect Kubernetes evidence, then ask the AI agent for a root cause diagnosis."""
    request = request or InvestigateRequest()
    cluster = get_settings().cluster_name
    investigation = run_investigation(request.namespace)
    errors = section_errors(investigation)

    if cluster_unreachable(errors):
        history_service.save_failure(cluster, request.namespace, "Could not reach the Kubernetes cluster")
        raise HTTPException(
            status_code=503,
            detail={"message": "Could not reach the Kubernetes cluster", "errors": errors},
        )

    response = diagnose(investigation, errors, run_ai=request.analyze)
    history_service.save_result(response, cluster)
    return response


@router.get("/investigate/stream")
async def investigate_stream(
    namespace: str | None = Query(default=None, max_length=63, pattern=NAMESPACE_PATTERN),
    cluster: str | None = Query(
        default=None,
        max_length=100,
        pattern=CLUSTER_PATTERN,
        description="Cluster label saved in history (defaults to CLUSTER_NAME). Does not switch kubectl context.",
    ),
) -> StreamingResponse:
    """Run an investigation and stream progress as Server-Sent Events."""
    return StreamingResponse(
        investigation_events(namespace, cluster or get_settings().cluster_name),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
